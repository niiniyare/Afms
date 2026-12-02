"""Acceptance flows behind the three Desk pages, checked in three layers.

Created / drafted: the record exists and the page API lists it.
Submitted: the native document is submitted (where the DocType is submittable).
Impact: the stock ledger, general ledger or wetstock ledger moved by the right amount.

Station KE-NBO-SVCT, shift 2026-11-20 06:00-18:00 (see test_service_invoice for the fixture).
"""

from __future__ import annotations

from types import SimpleNamespace

import frappe
from frappe.utils import flt

from forecourt.api.operations import get_operations
from forecourt.api.sales_cash import get_sales_cash
from forecourt.corrections import whole_shift
from forecourt.errors import FMSValidationError
from forecourt.forecourt_shift.service_invoice import service_totals
from forecourt.tests.test_service_invoice import CODE, DAY, _doc, _gl_net, _ServiceFixture


def _gl_all(vouchers: list[str], account: str | None = None) -> float:
	"""Net debit over every GL row of the vouchers, cancelled and reversal rows included."""
	filters: dict = {"voucher_no": ["in", vouchers]}
	if account:
		filters["account"] = account
	rows = frappe.get_all("GL Entry", filters=filters, fields=["debit", "credit"])
	return flt(sum(flt(r.debit) - flt(r.credit) for r in rows), 2)


def _close(shift_name: str, dip_l: float = 7900) -> frappe.Document:
	shift = frappe.get_doc("Forecourt Shift", shift_name)
	for row in shift.tank_dips:
		row.dip_l = dip_l
	shift.flags.ignore_permissions = True
	shift.save()
	shift.reconcile()
	shift.submit()
	shift.reload()
	return shift


class TestServiceInvoiceLifecycle(_ServiceFixture):
	def test_invoice_currency_is_the_company_currency(self) -> None:
		made = self._sell()
		si = frappe.get_doc("Sales Invoice", made["name"])
		self.assertEqual(si.currency, self.currency)
		self.assertEqual(si.party_account_currency, self.currency)
		self.assertEqual(flt(si.conversion_rate), 1)
		self.assertEqual(self.currency, frappe.db.get_value("Company", self.company, "default_currency"))
		page = get_sales_cash(station=CODE, shift=self.shift.name)
		self.assertEqual(page["currency"], self.currency)

	def test_pos_payment_is_inside_the_invoice_and_lands_in_the_station_till(self) -> None:
		made = self._sell()
		si = frappe.get_doc("Sales Invoice", made["name"])
		self.assertEqual(si.is_pos, 1)
		self.assertEqual([(p.mode_of_payment, flt(p.amount)) for p in si.payments], [("Cash", 1000)])
		self.assertEqual(si.payments[0].account, self.accounts["till"])
		self.assertEqual(_gl_net(self.accounts["till"], [si.name]), 1000)
		self.assertEqual(frappe.db.count("Payment Entry Reference", {"reference_name": si.name}), 0)
		self.assertEqual(frappe.db.count("Stock Ledger Entry", {"voucher_no": si.name}), 0)

	def test_cancel_on_an_open_shift_removes_it_from_cashier_and_shift_totals(self) -> None:
		made = self._sell()
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		shift.save()
		self.assertEqual(flt(shift.total_service_amount), 1000)

		frappe.get_doc("Sales Invoice", made["name"]).cancel()

		self.assertEqual(frappe.db.get_value("Sales Invoice", made["name"], "docstatus"), 2)
		self.assertEqual(dict(service_totals(self.shift.name)), {})
		self.assertEqual(_gl_all([made["name"]], self.accounts["till"]), 0, "till cash reversed")
		shift.reload()
		shift.save()
		self.assertEqual(flt(shift.total_service_amount), 0)
		self.assertEqual(flt(shift.cashiers[0].service_amount), 0)
		page = get_sales_cash(station=CODE, shift=self.shift.name)
		self.assertEqual(page["summary"]["services"], 0)
		self.assertEqual(page["service_invoices"]["rows"], [])

	def test_cancel_is_refused_once_the_shift_is_closed(self) -> None:
		made = self._sell()
		_close(self.shift.name)
		frappe.db.savepoint("cancel_attempt")
		with self.assertRaises(FMSValidationError) as ctx:
			frappe.get_doc("Sales Invoice", made["name"]).cancel()
		# a request would roll back the whole failed cancel; the test does it explicitly
		frappe.db.rollback(save_point="cancel_attempt")
		self.assertIn("FMS-C502", str(ctx.exception))
		self.assertEqual(frappe.db.get_value("Sales Invoice", made["name"], "docstatus"), 1)

	def test_whole_shift_cancellation_reverses_the_service_invoice_with_the_rest(self) -> None:
		made = self._sell()
		shift = _close(self.shift.name)
		generated = frappe.get_all(
			"Sales Invoice", filters={"fms_forecourt_shift": shift.name, "docstatus": 1}, pluck="name"
		)
		self.assertIn(made["name"], generated)
		self.assertEqual(len(generated), 2, "service invoice plus the shift walk-in invoice")

		frappe.flags.fms_correction = True
		self.addCleanup(setattr, frappe.flags, "fms_correction", False)
		correction = SimpleNamespace(forecourt_shift=shift.name, db_set=lambda *a, **k: None)
		whole_shift.apply(correction)

		for name in generated:
			self.assertEqual(frappe.db.get_value("Sales Invoice", name, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value("Forecourt Shift", shift.name, "status"), "Cancelled")
		payments = frappe.get_all("Payment Entry", filters={"fms_forecourt_shift": shift.name}, pluck="name")
		self.assertEqual(_gl_all([*generated, *payments], self.accounts["till"]), 0, "till nets to zero")

	def test_whole_shift_cancellation_is_refused_in_a_frozen_period(self) -> None:
		self._sell()
		shift = _close(self.shift.name)
		frappe.db.set_value("Company", self.company, "accounts_frozen_till_date", "2026-12-31")
		self.addCleanup(frappe.db.set_value, "Company", self.company, "accounts_frozen_till_date", None)
		with self.assertRaises(frappe.ValidationError) as ctx:
			whole_shift._assert_period_open(shift)
		self.assertIn("closed accounting period", str(ctx.exception))


class TestFlowsOnOpenShift(_ServiceFixture):
	"""Deliveries, own use, incidents and collections, each in its own layer."""

	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.wh_pms = frappe.db.get_value("Fuel Tank", cls.tank.name, "warehouse")
		cls.supplier = (
			frappe.db.exists("Supplier", "ACC Fuel Supplier")
			or _doc(
				{
					"doctype": "Supplier",
					"supplier_name": "ACC Fuel Supplier",
					"supplier_group": "All Supplier Groups",
				}
			).name
		)
		cls.purpose = (
			frappe.db.exists("Own Use Purpose", "ACC Generator")
			or _doc(
				{
					"doctype": "Own Use Purpose",
					"purpose": "ACC Generator",
					"requires_vehicle": 0,
					"accounts": [{"company": cls.company, "expense_account": cls.accounts["fuel_own_use"]}],
				}
			).name
		)

	def _stock(self, warehouse: str) -> float:
		rows = frappe.get_all(
			"Stock Ledger Entry",
			filters={"warehouse": warehouse, "item_code": self.pms.name, "is_cancelled": 0},
			fields=["actual_qty"],
		)
		return flt(sum(flt(r.actual_qty) for r in rows), 3)

	def _ops(self) -> dict:
		return get_operations(station=CODE, shift=self.shift.name)

	def test_delivery_grn_draft_then_submit_then_stock_and_wetstock_impact(self) -> None:
		before_stock = self._stock(self.wh_pms)
		grn = _doc(
			{
				"doctype": "Purchase Receipt",
				"supplier": self.supplier,
				"company": self.company,
				"posting_date": DAY,
				"posting_time": "09:00:00",
				"set_posting_time": 1,
				"station": CODE,
				"items": [
					{
						"item_code": self.pms.name,
						"qty": 5000,
						"rate": 80,
						"warehouse": self.wh_pms,
						"uom": "Litre",
						"stock_uom": "Litre",
					}
				],
				"fms_delivery_dips": [
					{
						"tank": self.tank.name,
						"volume_before_l": 8000,
						"volume_after_l": 13000,
						"received_l": 5000,
					}
				],
			}
		)
		# 1 created: draft listed, no stock yet
		listed = {d["name"]: d for d in self._ops()["deliveries"]}
		self.assertEqual(listed[grn.name]["docstatus"], 0)
		self.assertEqual(listed[grn.name]["dips"][0]["received_l"], 5000)
		self.assertEqual(self._stock(self.wh_pms), before_stock)
		# 2 submitted
		grn.submit()
		listed = {d["name"]: d for d in self._ops()["deliveries"]}
		self.assertEqual(listed[grn.name]["docstatus"], 1)
		# 3 impact: stock in, wetstock ledger row, stock valued in the GL
		self.assertEqual(self._stock(self.wh_pms), before_stock + 5000)
		self.assertTrue(
			frappe.db.exists("Wetstock Ledger Entry", {"voucher_no": grn.name, "is_cancelled": 0})
		)
		self.assertEqual(_gl_all([grn.name]), 0, "receipt journal balances")

	def test_own_use_draft_then_submit_then_stock_and_expense_impact(self) -> None:
		before_stock = self._stock(self.wh_pms)
		se = _doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Fuel Own Use",
				"purpose": "Material Issue",
				"company": self.company,
				"posting_date": DAY,
				"posting_time": "12:00:00",
				"set_posting_time": 1,
				"station": CODE,
				"fms_nozzle": self.nozzle.name,
				"fms_attendant": self.cashier,
				"fms_use_purpose": self.purpose,
				"remarks": "ACC generator fuel",
				"items": [
					{
						"s_warehouse": self.wh_pms,
						"item_code": self.pms.name,
						"qty": 25,
						"uom": "Litre",
						"stock_uom": "Litre",
						"expense_account": self.accounts["fuel_own_use"],
					}
				],
			}
		)
		self.assertEqual(frappe.db.get_value("Stock Entry", se.name, "fms_forecourt_shift"), self.shift.name)
		listed = {r["name"]: r for r in self._ops()["own_use"]}
		self.assertEqual((listed[se.name]["docstatus"], listed[se.name]["litres"]), (0, 25))
		self.assertEqual(self._stock(self.wh_pms), before_stock)

		se.submit()
		listed = {r["name"]: r for r in self._ops()["own_use"]}
		self.assertEqual(listed[se.name]["docstatus"], 1)
		self.assertEqual(self._stock(self.wh_pms), before_stock - 25)
		sle = frappe.get_all(
			"Stock Ledger Entry",
			filters={"voucher_no": se.name, "is_cancelled": 0},
			fields=["actual_qty", "stock_value_difference"],
		)
		self.assertEqual([flt(r.actual_qty) for r in sle], [-25])
		self.assertLess(flt(sle[0].stock_value_difference), 0, "stock leaves at cost")
		# the expense reaches the P&L only when the company runs perpetual inventory
		if frappe.db.get_value("Company", self.company, "enable_perpetual_inventory"):
			self.assertEqual(
				_gl_net(self.accounts["fuel_own_use"], [se.name]), -flt(sle[0].stock_value_difference)
			)
		else:
			self.assertEqual(frappe.db.count("GL Entry", {"voucher_no": se.name}), 0)
		# own use reaches the wetstock ledger through the shift close, not at submit
		self.assertFalse(frappe.db.exists("Wetstock Ledger Entry", {"voucher_no": se.name}))

	def test_incident_is_a_plain_record_that_posts_nothing(self) -> None:
		gl = frappe.db.count("GL Entry")
		sle = frappe.db.count("Stock Ledger Entry")
		inc = _doc(
			{
				"doctype": "Forecourt Incident",
				"station": CODE,
				"shift": self.shift.name,
				"category": "Spill or Leak",
				"severity": "Medium",
				"description": "ACC spill at pump 1",
			}
		)
		self.assertTrue(inc.name.startswith(f"INC-{CODE}-"))
		self.assertEqual(inc.company, self.company)
		self.assertEqual(frappe.db.get_value("DocType", "Forecourt Incident", "is_submittable"), 0)
		self.assertIn(inc.name, [i["name"] for i in self._ops()["incidents"]])
		inc = frappe.get_doc("Forecourt Incident", inc.name)
		inc.status = "Resolved"
		with self.assertRaises(frappe.ValidationError):
			inc.save()
		inc = frappe.get_doc("Forecourt Incident", inc.name)
		inc.status = "Resolved"
		inc.resolution = "Absorbed and cleaned"
		inc.save()
		self.assertEqual((frappe.db.count("GL Entry"), frappe.db.count("Stock Ledger Entry")), (gl, sle))

	def test_collections_and_expenses_are_shift_rows_with_no_posting_until_close(self) -> None:
		expense_account = f"ACC Cleaning - {self.abbr}"
		if not frappe.db.exists("Account", expense_account):
			_doc(
				{
					"doctype": "Account",
					"account_name": "ACC Cleaning",
					"company": self.company,
					"parent_account": frappe.db.get_value(
						"Account",
						{
							"company": self.company,
							"root_type": "Expense",
							"is_group": 1,
							"parent_account": ["is", "set"],
						},
					),
					"root_type": "Expense",
				}
			)
		expense_type = (
			frappe.db.exists("Expense Type", "ACC Cleaning")
			or _doc(
				{
					"doctype": "Expense Type",
					"expense_type": "ACC Cleaning",
					"accounts": [{"company": self.company, "expense_account": expense_account}],
				}
			).name
		)
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		shift.flags.ignore_permissions = True
		for kind, amount, extra in (
			("Mobile Money", 2000, {"mode_of_payment": "Mobile Money", "reference": "ACC-MM-1"}),
			("Card", 500, {"mode_of_payment": "Card", "reference": "ACC-CARD-1"}),
			("Expense", 300, {"expense_type": expense_type}),
			("Drop", 1000, {}),
		):
			shift.append(
				"collections", {"cashier": self.cashier, "collection_type": kind, "amount": amount, **extra}
			)
		shift.cash_counts[0].amount = shift.cash_counts[0].base_amount = 6200
		pes_before = frappe.db.count("Payment Entry", {"fms_forecourt_shift": shift.name})
		shift.save()

		# created: rows on the page, nothing posted
		page = get_sales_cash(station=CODE, shift=shift.name)
		self.assertEqual(sum(flt(c["amount"]) for c in page["collections"]["rows"]), 2500, "mobile + card")
		self.assertEqual(frappe.db.count("Payment Entry", {"fms_forecourt_shift": shift.name}), pes_before)
		self.assertEqual(get_operations(station=CODE, shift=shift.name)["expenses"]["total"], 300)

		# submitted (close): one Payment Entry per electronic collection, expense journal, drop journal
		shift = _close(shift.name)
		self.assertEqual(flt(shift.cashiers[0].difference), 0)
		pes = frappe.get_all(
			"Payment Entry",
			filters={"fms_forecourt_shift": shift.name, "docstatus": 1},
			fields=["name", "paid_amount", "reference_no"],
		)
		refs = {p.reference_no: flt(p.paid_amount) for p in pes}
		self.assertEqual(
			{k: v for k, v in refs.items() if k and k.startswith("ACC-")},
			{"ACC-MM-1": 2000, "ACC-CARD-1": 500},
		)
		# impact: expense account carries the expense, till equals counted cash
		je = frappe.get_all(
			"Journal Entry", filters={"fms_forecourt_shift": shift.name, "docstatus": 1}, pluck="name"
		)
		self.assertEqual(_gl_net(expense_account, je), 300)
		walk_in = frappe.get_all(
			"Sales Invoice", filters={"fms_forecourt_shift": shift.name, "docstatus": 1}, pluck="name"
		)
		self.assertEqual(
			_gl_net(self.accounts["till"], [*walk_in, *[p.name for p in pes], *je]),
			6200,
			"till after electronic collections, expense and drop equals the counted cash",
		)
