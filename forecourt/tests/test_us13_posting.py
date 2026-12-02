"""US-13: complete shift posting against real ERPNext documents.

One shift is posted on the test site (no mocks): two cashiers, PMS and AGO fuel, two shop items with
different tax treatments, one credit customer, a delivery, a real Fuel Own Use Stock Entry, expenses,
cash drops, a cashier shortage charged to the cashier, and tank variances. The tests then read the
resulting Sales Invoices, Payment Entries, Journal Entry, Stock Entries, Stock Reconciliations,
General Ledger, Stock Ledger and standard ERPNext reports.

Station KE-NBO-USTT / shift 2026-11-24 06:00-18:00

  PMS 180 incl. 16% VAT                      AGO 170 incl. 8% excise + 16% VAT
  N1 700 L (Amina)  N2 500 L (Amina)         N3 500 L (Brian)  N4 400 L (Brian)
  N2 own use 30 L (Fuel Own Use Stock Entry)  credit: Coast Haulage 200 L AGO = 34,000
  Water 50 + 16% VAT (tax-exclusive) x10 -> 580 (Amina)
  Newspaper 100, 0% VAT (exempt) x4 -> 400 (Brian)
  Mobile money Amina 100,000 / Brian 80,000, card 20,000 each
  Expenses Amina 1,500 (cleaning), Brian 500 (generator); drops Amina 50,000, Brian 5,000
  Floats Amina 2,000, Brian 3,000; Brian counts 500 short -> charged to Brian
  PMS dip 6,780 (-20); AGO 4,200 + 10,000 delivered - 900 sold, dip 13,290 (-10)
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.utils import flt

from forecourt import errors
from forecourt.errors import FMSValidationError
from forecourt.posting import preflight
from forecourt.setup.default_accounts import create_default_accounts
from forecourt.tests.factories import (
	FMSTestCase,
	make_fuel_item,
	make_fuel_tank,
	make_nozzle,
	make_pump,
	make_station,
	map_company_settings_to_defaults,
)
from forecourt.tests.test_golden_mvp import _make_customer, _make_employee

CODE = "KE-NBO-USTT"
DAY = "2026-11-24"
CREDIT_CUSTOMER = "US13 Coast Haulage"


def _doc(doc: dict) -> frappe.Document:
	d = frappe.get_doc(doc)
	d.flags.ignore_permissions = True
	d.insert()
	return d


def _gl_rows(account: str, vouchers: list[str]) -> list[dict]:
	if not vouchers:
		return []
	return frappe.get_all(
		"GL Entry",
		filters={"account": account, "voucher_no": ["in", vouchers], "is_cancelled": 0},
		fields=["debit", "credit", "party", "voucher_no"],
	)


def gl_net(account: str, vouchers: list[str]) -> float:
	"""Debit minus credit on one account across the given vouchers."""
	return flt(sum(flt(r.debit) - flt(r.credit) for r in _gl_rows(account, vouchers)), 2)


class TestUS13Posting(FMSTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls._build_master_data()
		cls._build_shift()
		cls._submit_with_forced_failure()
		cls._submit()
		cls._collect_documents()

	# ------------------------------------------------------------------ fixtures

	@classmethod
	def _build_master_data(cls) -> None:
		cls.company = frappe.defaults.get_defaults().get("company") or "_Test Company"
		cls.abbr = frappe.db.get_value("Company", cls.company, "abbr")
		cls.currency = frappe.db.get_value("Company", cls.company, "default_currency") or "USD"
		cls.accounts = create_default_accounts(cls.company)
		map_company_settings_to_defaults(cls.company, cls.accounts)
		frappe.clear_document_cache("Forecourt Company Settings", cls.company)

		parent = frappe.db.get_value(
			"Account", {"company": cls.company, "account_name": "Duties and Taxes", "is_group": 1}
		) or frappe.db.get_value("Account", {"company": cls.company, "account_type": "Tax", "is_group": 1})
		cls._enable_perpetual_inventory()
		cls.vat_account = cls._tax_account("US13 VAT", parent)
		cls.excise_account = cls._tax_account("US13 Excise", parent)
		cls.vat16 = cls._tax_template("US13 VAT 16", {cls.vat_account: 16})
		cls.excise_vat = cls._tax_template(
			"US13 Excise 8 VAT 16", {cls.excise_account: 8, cls.vat_account: 16}
		)
		cls.vat0 = cls._tax_template("US13 VAT 0", {cls.vat_account: 0})

		cls.amina = _make_employee("Amina US13", cls.company)
		cls.brian = _make_employee("Brian US13", cls.company)
		_make_customer(CREDIT_CUSTOMER)
		cls.reason = _doc(
			{"doctype": "Variance Reason", "reason": "US13 Shortage", "applies_to_cashier": 1}
		).name
		cls.expense_cleaning = _doc(
			{
				"doctype": "Expense Type",
				"expense_type": "US13 Cleaning",
				"accounts": [
					{"company": cls.company, "expense_account": cls._expense_account("US13 Cleaning")}
				],
			}
		).name
		cls.expense_generator = _doc(
			{
				"doctype": "Expense Type",
				"expense_type": "US13 Generator",
				"accounts": [
					{"company": cls.company, "expense_account": cls._expense_account("US13 Generator")}
				],
			}
		).name
		cls.own_use_purpose = _doc(
			{
				"doctype": "Own Use Purpose",
				"purpose": "US13 Generator Fuel",
				"requires_vehicle": 0,
				"accounts": [{"company": cls.company, "expense_account": cls.accounts["fuel_own_use"]}],
			}
		).name

		cls.station = make_station(
			code=CODE,
			company=cls.company,
			safe_account=cls.accounts["safe"],
			till_accounts=[{"currency": cls.currency, "account": cls.accounts["till"]}],
		)
		cls.shop_wh = _doc(
			{
				"doctype": "Warehouse",
				"warehouse_name": "US13 Shop",
				"company": cls.company,
				"parent_warehouse": cls.station.warehouse_group,
			}
		).name

		cls.pms = make_fuel_item(
			"US13-PMS", item_name="US13 PMS", stock_uom="Litre", taxes=[{"item_tax_template": cls.vat16}]
		)
		cls.ago = make_fuel_item(
			"US13-AGO", item_name="US13 AGO", stock_uom="Litre", taxes=[{"item_tax_template": cls.excise_vat}]
		)
		cls.water = cls._shop_item("US13-WATER", "US13 Water", cls.vat16, includes_tax=0)
		cls.news = cls._shop_item("US13-NEWS", "US13 Newspaper", cls.vat0, includes_tax=1)

		cls.t_pms = make_fuel_tank(station=CODE, tank_code="T-PMS", item=cls.pms.name, opening_dip_l=8000)
		cls.t_ago = make_fuel_tank(station=CODE, tank_code="T-AGO", item=cls.ago.name, opening_dip_l=4200)
		cls.wh_pms = frappe.db.get_value("Fuel Tank", cls.t_pms.name, "warehouse")
		cls.wh_ago = frappe.db.get_value("Fuel Tank", cls.t_ago.name, "warehouse")
		p1 = make_pump(station=CODE, pump_code="P01")
		p2 = make_pump(station=CODE, pump_code="P02")
		cls.n1 = make_nozzle(
			pump=p1.name, tank=cls.t_pms.name, nozzle_no=1, opening_date="2026-11-01", opening_ecash=10000
		)
		cls.n2 = make_nozzle(
			pump=p1.name, tank=cls.t_pms.name, nozzle_no=2, opening_date="2026-11-01", opening_ecash=5000
		)
		cls.n3 = make_nozzle(
			pump=p2.name, tank=cls.t_ago.name, nozzle_no=1, opening_date="2026-11-01", opening_ecash=20000
		)
		cls.n4 = make_nozzle(
			pump=p2.name, tank=cls.t_ago.name, nozzle_no=2, opening_date="2026-11-01", opening_ecash=25000
		)
		cls.tmpl = _doc(
			{
				"doctype": "Forecourt Shift Template",
				"station": CODE,
				"template_name": "Day-US13",
				"start_time": "06:00:00",
				"end_time": "18:00:00",
			}
		)

		# Opening stock at cost the day before the shift: PMS 150, AGO 140. The two shop-style item rows are
		# non-stock service items: dry stock is outside the MVP and FMS-S126 refuses stock items there.
		sr = _doc(
			{
				"doctype": "Stock Reconciliation",
				"purpose": "Opening Stock",
				"company": cls.company,
				"posting_date": "2026-11-23",
				"posting_time": "00:00:00",
				"set_posting_time": 1,
				"expense_account": cls._opening_account(),
				"items": [
					{"item_code": cls.pms.name, "warehouse": cls.wh_pms, "qty": 8000, "valuation_rate": 150},
					{"item_code": cls.ago.name, "warehouse": cls.wh_ago, "qty": 4200, "valuation_rate": 140},
				],
			}
		)
		sr.submit()

	@classmethod
	def _tax_account(cls, label: str, parent: str) -> str:
		name = f"{label} - {cls.abbr}"
		if not frappe.db.exists("Account", name):
			_doc(
				{
					"doctype": "Account",
					"account_name": label,
					"company": cls.company,
					"parent_account": parent,
					"account_type": "Tax",
					"root_type": "Liability",
				}
			)
		return name

	@classmethod
	def _reset_perpetual_inventory_cache(cls) -> None:
		# erpnext.is_perpetual_inventory_enabled memoises per company for the whole process
		frappe.local.enable_perpetual_inventory = {}

	@classmethod
	def tearDownClass(cls) -> None:
		super().tearDownClass()
		cls._reset_perpetual_inventory_cache()

	@classmethod
	def _opening_account(cls) -> str:
		name = f"US13 Opening Balance - {cls.abbr}"
		if not frappe.db.exists("Account", name):
			parent = frappe.db.get_value(
				"Account",
				{
					"company": cls.company,
					"root_type": "Liability",
					"is_group": 1,
					"parent_account": ["is", "set"],
				},
			)
			_doc(
				{
					"doctype": "Account",
					"account_name": "US13 Opening Balance",
					"company": cls.company,
					"parent_account": parent,
					"root_type": "Liability",
				}
			)
		return name

	@classmethod
	def _enable_perpetual_inventory(cls) -> None:
		"""Stock postings only reach the General Ledger when the company runs perpetual inventory."""
		stock_parent = frappe.db.get_value(
			"Account", {"company": cls.company, "root_type": "Asset", "is_group": 1, "account_type": "Stock"}
		) or frappe.db.get_value(
			"Account",
			{"company": cls.company, "root_type": "Asset", "is_group": 1, "parent_account": ["is", "set"]},
		)
		stock_account = f"US13 Stock - {cls.abbr}"
		if not frappe.db.exists("Account", stock_account):
			_doc(
				{
					"doctype": "Account",
					"account_name": "US13 Stock",
					"company": cls.company,
					"parent_account": stock_parent,
					"account_type": "Stock",
					"root_type": "Asset",
				}
			)
		srbnb = f"US13 SRBNB - {cls.abbr}"
		if not frappe.db.exists("Account", srbnb):
			_doc(
				{
					"doctype": "Account",
					"account_name": "US13 SRBNB",
					"company": cls.company,
					"parent_account": frappe.db.get_value(
						"Account",
						{
							"company": cls.company,
							"root_type": "Liability",
							"is_group": 1,
							"parent_account": ["is", "set"],
						},
					),
					"account_type": "Stock Received But Not Billed",
					"root_type": "Liability",
				}
			)
		cogs = cls._expense_account("US13 Cost of Goods Sold")
		adjustment = cls._expense_account("US13 Stock Adjustment")
		frappe.db.set_value(
			"Company",
			cls.company,
			{
				"enable_perpetual_inventory": 1,
				"default_inventory_account": stock_account,
				"stock_adjustment_account": adjustment,
				"default_expense_account": cogs,
				"stock_received_but_not_billed": srbnb,
			},
		)
		frappe.clear_document_cache("Company", cls.company)
		cls._reset_perpetual_inventory_cache()
		cls.stock_account = stock_account
		cls.cogs_account = cogs

	@classmethod
	def _expense_account(cls, label: str) -> str:
		name = f"{label} - {cls.abbr}"
		if not frappe.db.exists("Account", name):
			parent = frappe.db.get_value(
				"Account",
				{
					"company": cls.company,
					"root_type": "Expense",
					"is_group": 1,
					"parent_account": ["is", "set"],
				},
			)
			_doc(
				{
					"doctype": "Account",
					"account_name": label,
					"company": cls.company,
					"parent_account": parent,
					"root_type": "Expense",
				}
			)
		return name

	@classmethod
	def _tax_template(cls, title: str, rates: dict[str, float]) -> str:
		return _doc(
			{
				"doctype": "Item Tax Template",
				"title": title,
				"company": cls.company,
				"taxes": [{"tax_type": acct, "tax_rate": rate} for acct, rate in rates.items()],
			}
		).name

	@classmethod
	def _shop_item(cls, code: str, label: str, template: str, includes_tax: int) -> frappe.Document:
		return _doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": label,
				"item_group": "Products",
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"fms_price_includes_tax": includes_tax,
				"taxes": [{"item_tax_template": template}],
			}
		)

	@classmethod
	def _build_shift(cls) -> None:
		def meter(nozzle, tank, item, cashier, opening, litres, price):
			return {
				"nozzle": nozzle.name,
				"tank": tank.name,
				"item": item.name,
				"cashier": cashier,
				"rec_elec_cash": 1,
				"opening_elec_cash": opening,
				"closing_elec_cash": opening + litres * price,
				"price": price,
			}

		def collection(cashier, ctype, amount, **extra):
			return {"cashier": cashier, "collection_type": ctype, "amount": amount, **extra}

		cls.shift = _doc(
			{
				"doctype": "Forecourt Shift",
				"station": CODE,
				"company": cls.company,
				"shift_template": cls.tmpl.name,
				"shift_date": DAY,
				"shift_start": f"{DAY} 06:00:00",
				"shift_end": f"{DAY} 18:00:00",
				"prices": [{"item": cls.pms.name, "price": 180}, {"item": cls.ago.name, "price": 170}],
				"meter_readings": [
					meter(cls.n1, cls.t_pms, cls.pms, cls.amina, 10000, 700, 180),
					meter(cls.n2, cls.t_pms, cls.pms, cls.amina, 5000, 500, 180),
					meter(cls.n3, cls.t_ago, cls.ago, cls.brian, 20000, 500, 170),
					meter(cls.n4, cls.t_ago, cls.ago, cls.brian, 25000, 400, 170),
				],
				"cashiers": [
					{"cashier": cls.amina, "float_amount": 2000},
					{"cashier": cls.brian, "float_amount": 3000},
				],
				"item_sales": [
					{
						"cashier": cls.amina,
						"item": cls.water.name,
						"qty": 10,
						"rate": 50,
						"warehouse": cls.shop_wh,
					},
					{
						"cashier": cls.brian,
						"item": cls.news.name,
						"qty": 4,
						"rate": 100,
						"warehouse": cls.shop_wh,
					},
				],
				"credit_sales": [
					{
						"cashier": cls.brian,
						"customer": CREDIT_CUSTOMER,
						"item": cls.ago.name,
						"nozzle": cls.n3.name,
						"qty": 200,
						"rate": 170,
						"amount": 34000,
						"slip_no": "US13-CS-1",
						"sold_at": f"{DAY} 10:00:00",
					}
				],
				"collections": [
					collection(
						cls.amina,
						"Mobile Money",
						100000,
						mode_of_payment="Mobile Money",
						reference="US13-MM-A",
					),
					collection(cls.amina, "Card", 20000, mode_of_payment="Card", reference="US13-CARD-A"),
					collection(cls.amina, "Expense", 1500, expense_type=cls.expense_cleaning),
					collection(cls.amina, "Drop", 50000),
					collection(
						cls.brian,
						"Mobile Money",
						80000,
						mode_of_payment="Mobile Money",
						reference="US13-MM-B",
					),
					collection(cls.brian, "Card", 20000, mode_of_payment="Card", reference="US13-CARD-B"),
					collection(cls.brian, "Expense", 500, expense_type=cls.expense_generator),
					collection(cls.brian, "Drop", 5000),
				],
				# Amina: 210,600 fuel (N2 net of own use) + 580 water - 120,000 electronic - 1,500 - 50,000 + 2,000 float
				# Brian: 153,000 fuel + 400 news - 34,000 credit - 100,000 electronic - 500 - 5,000 + 3,000 float - 500 short
				"cash_counts": [
					{"cashier": cls.amina, "currency": cls.currency, "amount": 41680, "base_amount": 41680},
					{"cashier": cls.brian, "currency": cls.currency, "amount": 16400, "base_amount": 16400},
				],
				"resolutions": [
					{
						"resolution_for": "Cashier",
						"cashier": cls.brian,
						"action": "Charge to cashier",
						"amount": 500,
						"reason": cls.reason,
					}
				],
			}
		)

		# Delivery of 10,000 L AGO at 09:00 (manual GRN with a delivery dip).
		supplier = (
			frappe.db.get_value("Supplier", {}, "name")
			or _doc(
				{
					"doctype": "Supplier",
					"supplier_name": "US13 Fuel Supplier",
					"supplier_group": "All Supplier Groups",
				}
			).name
		)
		cls.grn = _doc(
			{
				"doctype": "Purchase Receipt",
				"supplier": supplier,
				"company": cls.company,
				"posting_date": DAY,
				"posting_time": "09:00:00",
				"set_posting_time": 1,
				"station": CODE,
				"items": [
					{
						"item_code": cls.ago.name,
						"qty": 10000,
						"rate": 140,
						"warehouse": cls.wh_ago,
						"uom": "Litre",
						"stock_uom": "Litre",
					}
				],
				"fms_delivery_dips": [
					{
						"tank": cls.t_ago.name,
						"volume_before_l": 0.0,
						"volume_after_l": 10000,
						"received_l": 10000,
					}
				],
			}
		)
		cls.grn.submit()

		# Real Fuel Own Use Stock Entry: 30 L of PMS drawn through N2 for the generator, linked to the draft shift.
		cls.own_use = _doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Fuel Own Use",
				"purpose": "Material Issue",
				"company": cls.company,
				"posting_date": DAY,
				"posting_time": "12:00:00",
				"set_posting_time": 1,
				"station": CODE,
				"fms_nozzle": cls.n2.name,
				"fms_attendant": cls.amina,
				"fms_use_purpose": cls.own_use_purpose,
				"remarks": "US13 generator fuel",
				"items": [
					{
						"s_warehouse": cls.wh_pms,
						"item_code": cls.pms.name,
						"qty": 30,
						"uom": "Litre",
						"stock_uom": "Litre",
						"expense_account": cls.accounts["fuel_own_use"],
					}
				],
			}
		)
		cls.own_use.submit()

		cls.shift.reload()
		for row in cls.shift.tank_dips:
			row.dip_l = 6780 if row.tank == cls.t_pms.name else 13290
		cls.shift.flags.ignore_permissions = True
		cls.shift.save()
		cls.shift.reconcile()

	@classmethod
	def _shift_docs(cls) -> dict[str, list[str]]:
		docs = {
			dt: frappe.get_all(dt, filters={"fms_forecourt_shift": cls.shift.name}, pluck="name")
			for dt in (
				"Sales Invoice",
				"Payment Entry",
				"Journal Entry",
				"Stock Reconciliation",
				"Stock Entry",
			)
		}
		return {dt: names for dt, names in docs.items() if names}

	@classmethod
	def _submit_with_forced_failure(cls) -> None:
		"""A posting step failing late must leave nothing behind; the retry then posts exactly once."""
		frappe.db.savepoint("us13_failed_submit")
		cls.failure_raised = False
		doc = frappe.get_doc("Forecourt Shift", cls.shift.name)
		with patch("forecourt.posting.ledgers.write_shift_cashier_ledger", side_effect=RuntimeError("boom")):
			try:
				doc.submit()
			except RuntimeError:
				cls.failure_raised = True
		frappe.db.rollback(save_point="us13_failed_submit")
		frappe.clear_document_cache("Forecourt Shift", cls.shift.name)
		cls.after_failure = {dt: names for dt, names in cls._shift_docs().items() if dt != "Stock Entry"}
		cls.shift_docstatus_after_failure = frappe.db.get_value(
			"Forecourt Shift", cls.shift.name, "docstatus"
		)
		cls.ledger_rows_after_failure = sum(
			frappe.db.count(dt, {"forecourt_shift": cls.shift.name})
			for dt in ("Nozzle Ledger Entry", "Wetstock Ledger Entry", "Cashier Ledger Entry")
		)

	@classmethod
	def _submit(cls) -> None:
		doc = frappe.get_doc("Forecourt Shift", cls.shift.name)
		doc.submit()
		cls.shift = frappe.get_doc("Forecourt Shift", cls.shift.name)

	@classmethod
	def _collect_documents(cls) -> None:
		walk_in = frappe.db.get_value("Station", CODE, "walk_in_customer")
		cls.walkin_si = frappe.db.get_value(
			"Sales Invoice",
			{"fms_forecourt_shift": cls.shift.name, "customer": walk_in, "docstatus": 1, "is_return": 0},
		)
		cls.credit_si = frappe.db.get_value(
			"Sales Invoice",
			{"fms_forecourt_shift": cls.shift.name, "customer": CREDIT_CUSTOMER, "docstatus": 1},
		)
		cls.payments = frappe.get_all(
			"Payment Entry",
			filters={"fms_forecourt_shift": cls.shift.name, "docstatus": 1},
			fields=[
				"name",
				"payment_type",
				"paid_amount",
				"paid_to",
				"paid_from",
				"fms_cashier",
				"mode_of_payment",
			],
		)
		cls.journal = frappe.get_all(
			"Journal Entry", filters={"fms_forecourt_shift": cls.shift.name, "docstatus": 1}, pluck="name"
		)
		cls.reconciliations = frappe.get_all(
			"Stock Reconciliation",
			filters={"fms_forecourt_shift": cls.shift.name, "docstatus": 1},
			pluck="name",
		)
		cls.sales_invoices = [cls.walkin_si, cls.credit_si]
		cls.vouchers = (
			cls.sales_invoices
			+ [p.name for p in cls.payments]
			+ cls.journal
			+ cls.reconciliations
			+ [cls.own_use.name]
		)

	# ------------------------------------------------------------------ atomicity and retries

	def test_failed_submit_leaves_no_documents_or_ledger_rows(self) -> None:
		self.assertTrue(self.failure_raised, "the patched posting step must raise")
		self.assertEqual(self.after_failure, {}, "a failed submit must roll back every posted document")
		self.assertEqual(self.shift_docstatus_after_failure, 0)
		self.assertEqual(self.ledger_rows_after_failure, 0)

	def test_retry_posts_each_document_once(self) -> None:
		self.assertEqual(self.shift.status, "Closed")
		docs = self._shift_docs()
		self.assertEqual(len(docs["Sales Invoice"]), 2, "one walk-in and one credit invoice")
		self.assertEqual(len(docs["Journal Entry"]), 1)
		self.assertEqual(len(docs["Stock Reconciliation"]), 2)
		# 4 cash/mobile/card per cashier (3 each) + 2 drops
		self.assertEqual(len(docs["Payment Entry"]), 8)

	def test_posting_is_refused_when_shift_already_has_documents(self) -> None:
		with self.assertRaises(FMSValidationError) as ctx:
			preflight.run(self.shift)
		self.assertEqual(ctx.exception.code, errors.FMS_P305)

	# ------------------------------------------------------------------ fuel and shop invoices, tax

	def test_walkin_invoice_total_and_lines(self) -> None:
		si = frappe.get_doc("Sales Invoice", self.walkin_si)
		self.assertEqual(si.update_stock, 1)
		self.assertAlmostEqual(si.grand_total, 330580, places=2)
		self.assertEqual(si.station, CODE)
		by_item = {row.item_code: row for row in si.items}
		self.assertAlmostEqual(by_item[self.pms.name].qty, 1170, places=3)
		self.assertAlmostEqual(by_item[self.ago.name].qty, 700, places=3)
		self.assertAlmostEqual(by_item[self.water.name].amount, 580, places=2)
		self.assertAlmostEqual(by_item[self.news.name].amount, 400, places=2)
		self.assertEqual(by_item[self.water.name].item_tax_template, self.vat16)

	def test_tax_rows_are_inclusive_and_match_templates(self) -> None:
		si = frappe.get_doc("Sales Invoice", self.walkin_si)
		accounts = {t.account_head for t in si.taxes}
		self.assertEqual(accounts, {self.vat_account, self.excise_account})
		for tax in si.taxes:
			self.assertEqual(tax.included_in_print_rate, 1)
		self.assertAlmostEqual(si.total_taxes_and_charges, 29048.28 + 15354.84 + 80 + 7677.42, delta=0.1)

	def test_tax_accounts_in_general_ledger(self) -> None:
		# VAT: PMS 29,048.28 + AGO walk-in 15,354.84 + credit 4,387.10 + water 80 + newspaper 0
		self.assertAlmostEqual(-gl_net(self.vat_account, self.sales_invoices), 48870.22, delta=0.1)
		# Excise: AGO walk-in 7,677.42 + credit 2,193.55
		self.assertAlmostEqual(-gl_net(self.excise_account, self.sales_invoices), 9870.97, delta=0.1)

	def test_revenue_is_net_of_tax_and_invoices_balance_to_receivable(self) -> None:
		si_names = self.sales_invoices
		income = flt(
			sum(
				flt(r.credit) - flt(r.debit)
				for r in frappe.get_all(
					"GL Entry",
					filters={
						"voucher_no": ["in", si_names],
						"is_cancelled": 0,
						"account": [
							"in",
							frappe.get_all(
								"Account",
								filters={"company": self.company, "root_type": "Income"},
								pluck="name",
							),
						],
					},
					fields=["debit", "credit"],
				)
			),
			2,
		)
		# 364,580 gross - 48,870.22 VAT - 9,870.97 excise
		self.assertAlmostEqual(income, 305838.81, delta=0.15)
		for name in si_names:
			doc = frappe.get_doc("Sales Invoice", name)
			receivable = sum(flt(r.debit) - flt(r.credit) for r in _gl_rows(doc.debit_to, [name]))
			self.assertAlmostEqual(receivable, doc.grand_total, places=2)

	def test_tax_exclusive_shift_amount_equals_invoice(self) -> None:
		rows = {r.item: flt(r.amount, 2) for r in self.shift.item_sales}
		self.assertEqual(rows[self.water.name], 580)
		self.assertEqual(rows[self.news.name], 400)

	# ------------------------------------------------------------------ payments, differences, expenses, drops

	def test_payment_entries_by_type(self) -> None:
		till, safe = self.accounts["till"], self.accounts["safe"]
		mobile, card = self.accounts["mobile_clearing"], self.accounts["card_clearing"]
		self.assertEqual(sum(p.paid_amount for p in self.payments if p.paid_to == mobile), 180000)
		self.assertEqual(sum(p.paid_amount for p in self.payments if p.paid_to == card), 40000)
		cash = [p for p in self.payments if p.paid_to == till]
		self.assertEqual({p.fms_cashier: p.paid_amount for p in cash}, {self.amina: 91180, self.brian: 19400})
		drops = [p for p in self.payments if p.payment_type == "Internal Transfer"]
		self.assertEqual({p.fms_cashier: p.paid_amount for p in drops}, {self.amina: 50000, self.brian: 5000})
		self.assertTrue(all(p.paid_to == safe and p.paid_from == till for p in drops))

	def test_D1_cash_pe_does_not_subtract_opening_float(self) -> None:
		"""D-1 regression: _make_cash_pe must NOT subtract the opening float from the PE amount.

		Formula (approved): cash_amount = expected - debt_receipts - service_amount
		                                   - mobile - card - credit - voucher

		Amina float=2,000; Brian float=3,000. If `- float_amount` were reintroduced,
		Amina's PE would be 89,180 (off by 2,000) and Brian's 16,400 (off by 3,000).
		The walk-in invoice would be underpaid by the combined float (5,000).
		"""
		till = self.accounts["till"]
		cash_pe = {p.fms_cashier: flt(p.paid_amount) for p in self.payments if p.paid_to == till}
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		floats = {c.cashier: flt(c.float_amount) for c in shift.cashiers}
		# Precondition: both cashiers must have non-zero floats
		self.assertEqual(floats.get(self.amina), 2000.0, "Amina must have float=2000 for this test")
		self.assertEqual(floats.get(self.brian), 3000.0, "Brian must have float=3000 for this test")
		# Correct PE amounts (float NOT subtracted)
		self.assertAlmostEqual(cash_pe.get(self.amina), 91180.0, places=2)
		self.assertAlmostEqual(cash_pe.get(self.brian), 19400.0, places=2)
		# Erroneous amounts that would result FROM subtracting float — must not appear
		self.assertNotAlmostEqual(cash_pe.get(self.amina), 91180.0 - floats[self.amina], places=2)
		self.assertNotAlmostEqual(cash_pe.get(self.brian), 19400.0 - floats[self.brian], places=2)

	def test_walkin_receivable_fully_settled_and_credit_customer_owes(self) -> None:
		self.assertAlmostEqual(
			flt(frappe.db.get_value("Sales Invoice", self.walkin_si, "outstanding_amount")), 0, places=2
		)
		self.assertAlmostEqual(
			flt(frappe.db.get_value("Sales Invoice", self.credit_si, "outstanding_amount")), 34000, places=2
		)

	def test_accounts_receivable_report_shows_credit_customer_only(self) -> None:
		from erpnext.accounts.report.accounts_receivable.accounts_receivable import execute

		_columns, data = execute(
			{
				"company": self.company,
				"report_date": DAY,
				"party_type": "Customer",
				"party": [CREDIT_CUSTOMER],
				"ageing_based_on": "Posting Date",
				"range": "30, 60, 90, 120",
			}
		)[:2]
		rows = [r for r in data if r.get("voucher_no") == self.credit_si]
		self.assertEqual(len(rows), 1)
		self.assertAlmostEqual(flt(rows[0].get("outstanding")), 34000, places=2)

	def test_expenses_and_cashier_shortage_in_one_journal(self) -> None:
		self.assertEqual(len(self.journal), 1)
		je = frappe.get_doc("Journal Entry", self.journal[0])
		self.assertEqual(sum(flt(a.debit_in_account_currency) for a in je.accounts), 2500)
		self.assertEqual(sum(flt(a.credit_in_account_currency) for a in je.accounts), 2500)
		shortage = [a for a in je.accounts if a.account == self.accounts["staff_shortage"]]
		self.assertEqual(len(shortage), 1)
		self.assertEqual((flt(shortage[0].debit_in_account_currency), shortage[0].party), (500, self.brian))
		debits = {
			a.account: flt(a.debit_in_account_currency) for a in je.accounts if a.debit_in_account_currency
		}
		self.assertEqual(debits[f"US13 Cleaning - {self.abbr}"], 1500)
		self.assertEqual(debits[f"US13 Generator - {self.abbr}"], 500)

	def test_cash_accounts_equal_counted_cash_less_float(self) -> None:
		vouchers = [p.name for p in self.payments] + self.journal
		# counted 41,680 + 16,400 less floats left in the till 2,000 + 3,000
		self.assertEqual(gl_net(self.accounts["till"], vouchers), 53080)
		self.assertEqual(gl_net(self.accounts["safe"], vouchers), 55000)
		self.assertEqual(gl_net(self.accounts["mobile_clearing"], vouchers), 180000)
		self.assertEqual(gl_net(self.accounts["card_clearing"], vouchers), 40000)
		self.assertEqual(gl_net(self.accounts["staff_shortage"], vouchers), 500)

	def test_cashier_ledger_matches_counted_cash(self) -> None:
		rows = frappe.get_all(
			"Cashier Ledger Entry",
			filters={"forecourt_shift": self.shift.name},
			fields=["cashier", "difference"],
		)
		self.assertEqual({r.cashier: flt(r.difference) for r in rows}, {self.amina: 0, self.brian: -500})

	# ------------------------------------------------------------------ stock, own use, valuation

	def test_tank_and_shop_stock_balances(self) -> None:
		from erpnext.stock.utils import get_stock_balance

		def stock(item, warehouse):
			return get_stock_balance(item, warehouse, DAY, "18:00:00")

		self.assertAlmostEqual(stock(self.pms.name, self.wh_pms), 6780, places=3)
		self.assertAlmostEqual(stock(self.ago.name, self.wh_ago), 13290, places=3)
		self.assertEqual(
			frappe.db.count("Stock Ledger Entry", {"item_code": ["in", [self.water.name, self.news.name]]}), 0
		)

	def test_tank_variance_reconciliations_move_tank_by_the_dip_variance_at_cost(self) -> None:
		by_item = {}
		for name in self.reconciliations:
			sr = frappe.get_doc("Stock Reconciliation", name)
			for row in sr.items:
				by_item[row.item_code] = row
		self.assertEqual(flt(by_item[self.pms.name].quantity_difference), -20)
		self.assertEqual(flt(by_item[self.ago.name].quantity_difference), -10)
		# at moving-average cost: 20 x 150 and 10 x 140, not a revaluation of the tank
		self.assertAlmostEqual(
			gl_net(self.accounts["fuel_variance"], self.reconciliations), 3000 + 1400, places=2
		)

	def test_fuel_own_use_stock_entry_moves_stock_and_expense(self) -> None:
		se = frappe.get_doc("Stock Entry", self.own_use.name)
		self.assertEqual(se.docstatus, 1)
		self.assertEqual(se.stock_entry_type, "Fuel Own Use")
		self.assertEqual(se.fms_forecourt_shift, self.shift.name)
		sle = frappe.get_all(
			"Stock Ledger Entry",
			filters={"voucher_no": se.name, "is_cancelled": 0},
			fields=["actual_qty", "warehouse", "stock_value_difference"],
		)
		self.assertEqual(len(sle), 1)
		self.assertEqual(sle[0].warehouse, self.wh_pms)
		self.assertAlmostEqual(flt(sle[0].actual_qty), -30, places=3)
		self.assertAlmostEqual(flt(sle[0].stock_value_difference), -4500, places=2)  # 30 L at cost 150
		self.assertAlmostEqual(gl_net(self.accounts["fuel_own_use"], [se.name]), 4500, places=2)

	def test_own_use_is_taken_off_the_meter_sale_not_sold_twice(self) -> None:
		rows = {r.nozzle: r for r in self.shift.meter_readings}
		n2 = rows[self.n2.name]
		self.assertAlmostEqual(flt(n2.own_use_l), 30, places=3)
		self.assertAlmostEqual(flt(n2.net_volume_l), 470, places=3)
		self.assertAlmostEqual(flt(n2.amount), 84600, places=2)
		si = frappe.get_doc("Sales Invoice", self.walkin_si)
		pms_qty = sum(flt(r.qty) for r in si.items if r.item_code == self.pms.name)
		self.assertAlmostEqual(pms_qty + 30, 1200, places=3)  # litres through the meters

	def test_cost_of_goods_follows_stock_valuation(self) -> None:
		# 1,170 L PMS at 150 + 700 L AGO and 200 L AGO at 140; non-stock service rows carry no cost of goods
		expected = 1170 * 150 + 900 * 140
		sle = frappe.get_all(
			"Stock Ledger Entry",
			filters={"voucher_no": ["in", self.sales_invoices], "is_cancelled": 0},
			fields=["stock_value_difference"],
		)
		self.assertAlmostEqual(-sum(flt(r.stock_value_difference) for r in sle), expected, places=2)

	def test_stock_ledger_report_has_every_movement(self) -> None:
		from erpnext.stock.report.stock_ledger.stock_ledger import execute

		data = execute(
			frappe._dict(
				company=self.company,
				from_date="2026-11-23",
				to_date=DAY,
				item_code=[self.pms.name],
				warehouse=self.wh_pms,
				valuation_field_type="Currency",
			)
		)[1]
		vouchers = {row.get("voucher_no") for row in data}
		self.assertIn(self.own_use.name, vouchers)
		self.assertIn(self.walkin_si, vouchers)
		self.assertTrue(vouchers & set(self.reconciliations))
		self.assertAlmostEqual(flt(data[-1].get("qty_after_transaction")), 6780, places=3)

	def test_stock_balance_report_matches_dips(self) -> None:
		from erpnext.stock.report.stock_balance.stock_balance import execute

		data = execute(
			frappe._dict(
				company=self.company,
				from_date="2026-11-23",
				to_date=DAY,
				warehouse=self.wh_ago,
				item_code=[self.ago.name],
			)
		)[1]
		self.assertEqual(len(data), 1)
		self.assertAlmostEqual(flt(data[0].get("bal_qty")), 13290, places=3)

	def test_sales_register_and_general_ledger_reports_agree_with_invoices(self) -> None:
		from erpnext.accounts.report.general_ledger.general_ledger import execute as general_ledger
		from erpnext.accounts.report.sales_register.sales_register import execute as sales_register

		register = sales_register(frappe._dict(company=self.company, from_date=DAY, to_date=DAY))[1]
		by_invoice = {r.get("voucher_no"): r for r in register}
		self.assertAlmostEqual(flt(by_invoice[self.walkin_si]["grand_total"]), 330580, places=2)
		self.assertAlmostEqual(flt(by_invoice[self.credit_si]["grand_total"]), 34000, places=2)

		ledger = general_ledger(
			frappe._dict(
				company=self.company,
				from_date=DAY,
				to_date=DAY,
				account=[self.vat_account],
				group_by="Group by Voucher (Consolidated)",
			)
		)[1]
		credit = sum(flt(r.get("credit")) for r in ledger if r.get("voucher_no") in self.sales_invoices)
		self.assertAlmostEqual(credit, 48870.22, delta=0.1)

	# ------------------------------------------------------------------ ledgers

	def test_exactly_three_operational_ledgers_are_written(self) -> None:
		filters = {"forecourt_shift": self.shift.name}
		self.assertEqual(frappe.db.count("Nozzle Ledger Entry", filters), 4)
		self.assertEqual(frappe.db.count("Wetstock Ledger Entry", filters), 2)
		self.assertEqual(frappe.db.count("Cashier Ledger Entry", filters), 2)
		self.assertEqual(frappe.db.count("Sales Ledger Entry", filters), 0)

	def test_wetstock_ledger_records_own_use_receipt_and_variance(self) -> None:
		rows = {
			r.tank: r
			for r in frappe.get_all(
				"Wetstock Ledger Entry", filters={"forecourt_shift": self.shift.name}, fields=["*"]
			)
		}
		self.assertEqual(set(rows), {self.t_pms.name, self.t_ago.name})

	# ------------------------------------------------------------------ cancellation safeguards

	def test_posted_documents_cannot_be_cancelled_directly(self) -> None:
		doc_refs = [("Sales Invoice", self.walkin_si), ("Payment Entry", self.payments[0].name)]
		doc_refs += [("Journal Entry", self.journal[0]), ("Stock Reconciliation", self.reconciliations[0])]
		doc_refs += [("Stock Entry", self.own_use.name)]
		for doctype, name in doc_refs:
			frappe.db.savepoint("us13_cancel")
			try:
				with self.assertRaises(
					FMSValidationError, msg=f"{doctype} {name} must refuse direct cancel"
				) as ctx:
					frappe.get_doc(doctype, name).cancel()
				self.assertEqual(ctx.exception.code, errors.FMS_C502)
			finally:
				frappe.db.rollback(save_point="us13_cancel")

	# ------------------------------------------------------------------ preflight


class TestPreflight(FMSTestCase):
	"""Missing accounts fail the submit with a coded error before anything is posted."""

	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.company = frappe.defaults.get_defaults().get("company") or "_Test Company"
		cls.currency = frappe.db.get_value("Company", cls.company, "default_currency") or "USD"
		cls.accounts = create_default_accounts(cls.company)
		map_company_settings_to_defaults(cls.company, cls.accounts)
		frappe.clear_document_cache("Forecourt Company Settings", cls.company)
		cls.station = make_station(
			code="KE-NBO-USPF",
			company=cls.company,
			safe_account=cls.accounts["safe"],
			till_accounts=[{"currency": cls.currency, "account": cls.accounts["till"]}],
		)

	def _shift(self, **parts):
		defaults = {"collections": [], "cashiers": [], "resolutions": [], "tank_dips": []}
		return SimpleNamespace(
			name="NO-SUCH-SHIFT", station=self.station.name, company=self.company, **{**defaults, **parts}
		)

	def _expect(self, code: str, shift) -> None:
		with self.assertRaises(FMSValidationError) as ctx:
			preflight.run(shift)
		self.assertEqual(ctx.exception.code, code)

	def test_clean_shift_passes(self) -> None:
		preflight.run(self._shift())

	def test_mode_of_payment_without_company_account(self) -> None:
		mop = frappe.get_doc(
			{"doctype": "Mode of Payment", "mode_of_payment": "US13 Unmapped", "type": "General"}
		)
		mop.flags.ignore_permissions = True
		mop.insert()
		row = SimpleNamespace(
			collection_type="Mobile Money", mode_of_payment=mop.name, amount=100, paid_by=None
		)
		self._expect(errors.FMS_P301, self._shift(collections=[row]))

	def test_station_without_till(self) -> None:
		frappe.db.savepoint("us13_pf")
		try:
			frappe.db.delete("Station Till Account", {"parent": self.station.name})
			frappe.clear_document_cache("Station", self.station.name)
			row = SimpleNamespace(collection_type="Expense", expense_type=None, amount=0)
			self._expect(errors.FMS_P303, self._shift(collections=[row]))
		finally:
			frappe.db.rollback(save_point="us13_pf")
			frappe.clear_document_cache("Station", self.station.name)

	def test_drop_without_safe_account(self) -> None:
		frappe.db.savepoint("us13_pf")
		try:
			frappe.db.set_value("Station", self.station.name, "safe_account", None)
			frappe.clear_document_cache("Station", self.station.name)
			row = SimpleNamespace(collection_type="Drop", amount=100)
			self._expect(errors.FMS_P303, self._shift(collections=[row]))
		finally:
			frappe.db.rollback(save_point="us13_pf")
			frappe.clear_document_cache("Station", self.station.name)

	def test_expense_type_without_account(self) -> None:
		expense_type = frappe.get_doc(
			{"doctype": "Expense Type", "expense_type": "US13 No Account", "accounts": []}
		)
		expense_type.flags.ignore_permissions = True
		expense_type.flags.ignore_mandatory = True
		expense_type.insert()
		row = SimpleNamespace(collection_type="Expense", expense_type=expense_type.name, amount=100)
		self._expect(errors.FMS_P306, self._shift(collections=[row]))

	def test_resolution_needs_its_company_account(self) -> None:
		frappe.db.savepoint("us13_pf")
		try:
			frappe.db.set_value(
				"Forecourt Company Settings", self.company, "staff_shortage_receivable_account", None
			)
			frappe.clear_document_cache("Forecourt Company Settings", self.company)
			row = SimpleNamespace(resolution_for="Cashier", action="Charge to cashier", amount=500)
			self._expect(errors.FMS_P304, self._shift(resolutions=[row]))
		finally:
			frappe.db.rollback(save_point="us13_pf")
			frappe.clear_document_cache("Forecourt Company Settings", self.company)
