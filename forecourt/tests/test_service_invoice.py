"""Service invoices: a cash-paid Sales Invoice (Include Payment, POS) linked to an open shift.

Station KE-NBO-SVCT, shift 2026-11-20 06:00-18:00. One nozzle sells 100 L PMS at 100 (10,000).
The cashier also sells a 1,000 service at the till. She counts 11,000 cash with no float.
The service invoice posts its own cash to the till, so the shift must not post it again.
"""

from __future__ import annotations

import frappe
from frappe.utils import flt

from forecourt.errors import FMSValidationError
from forecourt.forecourt_shift.service_invoice import create_service_invoice, service_totals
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
from forecourt.tests.test_golden_mvp import _make_employee

CODE = "KE-NBO-SVCT"
DAY = "2026-11-20"


def _doc(doc: dict) -> frappe.Document:
	d = frappe.get_doc(doc)
	d.flags.ignore_permissions = True
	d.insert()
	return d


def _gl_net(account: str, vouchers: list[str]) -> float:
	rows = frappe.get_all(
		"GL Entry",
		filters={"account": account, "voucher_no": ["in", vouchers], "is_cancelled": 0},
		fields=["debit", "credit"],
	)
	return flt(sum(flt(r.debit) - flt(r.credit) for r in rows), 2)


class _ServiceFixture(FMSTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.company = frappe.defaults.get_defaults().get("company") or "_Test Company"
		cls.abbr = frappe.db.get_value("Company", cls.company, "abbr")
		cls.currency = frappe.db.get_value("Company", cls.company, "default_currency") or "USD"
		cls.accounts = create_default_accounts(cls.company)
		map_company_settings_to_defaults(cls.company, cls.accounts)
		frappe.clear_document_cache("Forecourt Company Settings", cls.company)

		cls.cashier = _make_employee("Wanjiru SVCT", cls.company)
		cls.station = make_station(
			code=CODE,
			company=cls.company,
			safe_account=cls.accounts["safe"],
			till_accounts=[{"currency": cls.currency, "account": cls.accounts["till"]}],
		)
		cls.pms = make_fuel_item("SVCT-PMS", item_name="SVCT PMS", stock_uom="Litre")
		cls.service = _doc(
			{
				"doctype": "Item",
				"item_code": "SVCT-WASH",
				"item_name": "SVCT Car Wash",
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		)
		cls.tank = make_fuel_tank(station=CODE, tank_code="T-PMS", item=cls.pms.name, opening_dip_l=8000)
		warehouse = frappe.db.get_value("Fuel Tank", cls.tank.name, "warehouse")
		pump = make_pump(station=CODE, pump_code="P01")
		cls.nozzle = make_nozzle(
			pump=pump.name, tank=cls.tank.name, nozzle_no=1, opening_date="2026-11-01", opening_ecash=10000
		)
		template = _doc(
			{
				"doctype": "Forecourt Shift Template",
				"station": CODE,
				"template_name": "Day-SVCT",
				"start_time": "06:00:00",
				"end_time": "18:00:00",
			}
		)
		opening_account = f"SVCT Opening - {cls.abbr}"
		if not frappe.db.exists("Account", opening_account):
			_doc(
				{
					"doctype": "Account",
					"account_name": "SVCT Opening",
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
					"root_type": "Liability",
				}
			)
		_doc(
			{
				"doctype": "Stock Reconciliation",
				"purpose": "Opening Stock",
				"company": cls.company,
				"posting_date": "2026-11-19",
				"posting_time": "00:00:00",
				"set_posting_time": 1,
				"expense_account": opening_account,
				"items": [
					{"item_code": cls.pms.name, "warehouse": warehouse, "qty": 8000, "valuation_rate": 80}
				],
			}
		).submit()
		cls.shift = _doc(
			{
				"doctype": "Forecourt Shift",
				"station": CODE,
				"company": cls.company,
				"shift_template": template.name,
				"shift_date": DAY,
				"shift_start": f"{DAY} 06:00:00",
				"shift_end": f"{DAY} 18:00:00",
				"prices": [{"item": cls.pms.name, "price": 100}],
				"meter_readings": [
					{
						"nozzle": cls.nozzle.name,
						"tank": cls.tank.name,
						"item": cls.pms.name,
						"cashier": cls.cashier,
						"rec_elec_cash": 1,
						"opening_elec_cash": 10000,
						"closing_elec_cash": 20000,
						"price": 100,
					}
				],
				"cashiers": [{"cashier": cls.cashier, "float_amount": 0}],
				"cash_counts": [
					{"cashier": cls.cashier, "currency": cls.currency, "amount": 11000, "base_amount": 11000}
				],
			}
		)

	def setUp(self) -> None:
		frappe.db.savepoint("svc_test")
		self.addCleanup(frappe.db.rollback, save_point="svc_test")

	def _wash(self, rate: float = 1000) -> list[dict]:
		return [{"item_code": self.service.name, "qty": 1, "rate": rate}]

	def _sell(self, **kw) -> dict:
		args = {"shift": self.shift.name, "cashier": self.cashier, "items": self._wash(), **kw}
		return create_service_invoice(**args)


class TestServiceInvoice(_ServiceFixture):
	def test_service_invoice_posts_once_with_its_own_payment(self) -> None:
		made = self._sell(vehicle="KDA 123A", driver="Otieno")
		si = frappe.get_doc("Sales Invoice", made["name"])
		self.assertEqual(si.docstatus, 1)
		self.assertEqual(flt(si.grand_total), 1000)
		self.assertEqual(flt(si.paid_amount), 1000)
		self.assertEqual(flt(si.outstanding_amount), 0)
		self.assertEqual(
			(si.station, si.fms_forecourt_shift, si.fms_cashier), (CODE, self.shift.name, self.cashier)
		)
		self.assertEqual((si.fms_vehicle, si.fms_driver), ("KDA 123A", "Otieno"))
		self.assertEqual(si.update_stock, 0)
		self.assertEqual(frappe.db.count("Payment Entry Reference", {"reference_name": si.name}), 0)
		self.assertEqual(frappe.db.count("Stock Ledger Entry", {"voucher_no": si.name}), 0)
		till = self.accounts["till"]
		self.assertEqual(_gl_net(till, [si.name]), 1000)

	def test_shift_summarises_service_invoices_per_cashier(self) -> None:
		self._sell()
		self.assertEqual(service_totals(self.shift.name), {self.cashier: 1000})
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		shift.save()
		self.assertEqual(flt(shift.cashiers[0].service_amount), 1000)
		self.assertEqual(flt(shift.total_service_amount), 1000)
		self.assertEqual(flt(shift.cashiers[0].expected), 11000)

	def _save_shift_as_cashier_user(self, invoice: str | None = None) -> frappe.Document:
		frappe.db.set_value("Employee", self.cashier, "user_id", frappe.session.user)
		if invoice:
			frappe.db.set_value("Sales Invoice", invoice, {"posting_date": DAY, "posting_time": "10:00:00"})
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		shift.save()
		return shift

	def test_service_invoice_is_not_pulled_into_shop_items(self) -> None:
		made = self._sell(items=self._wash(300))
		shift = self._save_shift_as_cashier_user(made["name"])
		self.assertEqual(len(shift.item_sales), 0)
		self.assertEqual(flt(shift.total_item_amount), 0)
		self.assertEqual(flt(shift.total_service_amount), 300)
		self.assertEqual(flt(shift.cashiers[0].expected), 10300, "fuel 10,000 plus the 300 service once")

	def test_pos_sale_of_another_station_is_not_pulled_in(self) -> None:
		made = self._sell(items=self._wash(300))
		frappe.db.set_value(
			"Sales Invoice", made["name"], {"fms_is_service_invoice": 0, "station": "KE-NBO-OTHER"}
		)
		shift = self._save_shift_as_cashier_user(made["name"])
		self.assertEqual(len(shift.item_sales), 0)

	def test_non_fuel_pos_sale_of_this_station_is_not_pulled_in(self) -> None:
		made = self._sell(items=self._wash(300))
		frappe.db.set_value("Sales Invoice", made["name"], "fms_is_service_invoice", 0)
		shift = self._save_shift_as_cashier_user(made["name"])
		self.assertEqual(len(shift.item_sales), 0)
		self.assertEqual(flt(shift.total_item_amount), 0)
		self.assertEqual(flt(shift.cashiers[0].item_amount), 0)

	def test_fuel_sold_through_pos_is_not_duplicated_as_a_shop_item(self) -> None:
		made = self._sell(items=self._wash(300))
		frappe.db.set_value("Sales Invoice", made["name"], "fms_is_service_invoice", 0)
		frappe.db.set_value("Sales Invoice Item", {"parent": made["name"]}, "item_code", self.pms.name)
		shift = self._save_shift_as_cashier_user(made["name"])
		self.assertEqual(len(shift.item_sales), 0)
		self.assertEqual(flt(shift.total_fuel_amount), 10000, "fuel stays what the meters say")
		self.assertEqual(flt(shift.cashiers[0].expected), 10000)

	def test_rows_pulled_by_an_earlier_version_are_dropped_and_typed_rows_stay(self) -> None:
		made = self._sell(items=self._wash(300))
		frappe.db.set_value("Sales Invoice", made["name"], "fms_is_service_invoice", 0)
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		shift.append(
			"item_sales",
			{
				"cashier": self.cashier,
				"item": self.service.name,
				"qty": 1,
				"rate": 300,
				"amount": 300,
				"pos_doctype": "Sales Invoice",
				"pos_invoice": made["name"],
			},
		)
		shift.append("item_sales", {"cashier": self.cashier, "item": self.service.name, "qty": 1, "rate": 50})
		shift.save()
		self.assertEqual([r.pos_invoice for r in shift.item_sales], [None])

	def test_fuel_and_stock_items_are_refused(self) -> None:
		with self.assertRaises(FMSValidationError) as ctx:
			self._sell(items=[{"item_code": self.pms.name, "qty": 1, "rate": 100}])
		self.assertIn("FMS-S125", str(ctx.exception))

	def test_only_cash_payment_modes_are_accepted(self) -> None:
		with self.assertRaises(FMSValidationError) as ctx:
			self._sell(mode_of_payment="Mobile Money")
		self.assertIn("FMS-S125", str(ctx.exception))

	def test_cashier_must_be_on_the_shift(self) -> None:
		other = _make_employee("Stranger SVCT", self.company)
		with self.assertRaises(FMSValidationError) as ctx:
			self._sell(cashier=other)
		self.assertIn("FMS-S125", str(ctx.exception))

	def test_closed_shift_refuses_new_service_invoices(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Closed")
		self.addCleanup(frappe.db.set_value, "Forecourt Shift", self.shift.name, "status", "Open")
		with self.assertRaises(FMSValidationError) as ctx:
			self._sell()
		self.assertIn("FMS-S125", str(ctx.exception))


class TestServiceInvoiceClose(_ServiceFixture):
	def test_closing_the_shift_does_not_post_the_service_cash_twice(self) -> None:
		made = self._sell()
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		for row in shift.tank_dips:
			row.dip_l = 7900
		shift.flags.ignore_permissions = True
		shift.save()
		shift.reconcile()
		shift.submit()
		shift.reload()
		self.assertEqual(flt(shift.cashiers[0].difference), 0)

		walk_in = frappe.db.get_value("Station", CODE, "walk_in_customer")
		walkin_si = frappe.db.get_value(
			"Sales Invoice",
			{
				"fms_forecourt_shift": shift.name,
				"customer": walk_in,
				"fms_is_service_invoice": 0,
				"docstatus": 1,
			},
		)
		self.assertTrue(walkin_si, "the shift still posts its own walk-in invoice")
		self.assertEqual(flt(frappe.db.get_value("Sales Invoice", walkin_si, "grand_total")), 10000)
		self.assertEqual(flt(frappe.db.get_value("Sales Invoice", walkin_si, "outstanding_amount")), 0)

		payments = frappe.get_all(
			"Payment Entry", filters={"fms_forecourt_shift": shift.name, "docstatus": 1}, pluck="name"
		)
		vouchers = [made["name"], walkin_si, *payments]
		self.assertEqual(_gl_net(self.accounts["till"], vouchers), 11000, "till equals counted cash")
		refs = frappe.get_all(
			"Payment Entry Reference", filters={"parent": ["in", payments or [""]]}, pluck="reference_name"
		)
		self.assertNotIn(made["name"], refs)


class TestItemSalesGuard(_ServiceFixture):
	"""FMS-S126: hand-typed Item Sales rows may be non-stock services only (dry stock is outside the MVP)."""

	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.dry_stock = _doc(
			{
				"doctype": "Item",
				"item_code": "SVCT-WATER",
				"item_name": "SVCT Bottled Water",
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 1,
			}
		)

	def _type_row(self, item: str) -> frappe.Document:
		shift = frappe.get_doc("Forecourt Shift", self.shift.name)
		shift.append("item_sales", {"cashier": self.cashier, "item": item, "qty": 2, "rate": 50})
		return shift

	def test_stock_item_row_is_refused_and_nothing_is_totalled(self) -> None:
		shift = self._type_row(self.dry_stock.name)
		with self.assertRaises(frappe.ValidationError) as ctx:
			shift.save()
		self.assertIn("FMS-S126", str(ctx.exception))
		stored = frappe.get_doc("Forecourt Shift", self.shift.name)
		self.assertEqual(len(stored.item_sales), 0)
		self.assertEqual(flt(stored.total_item_amount), 0)

	def test_fuel_item_row_is_refused(self) -> None:
		shift = self._type_row(self.pms.name)
		with self.assertRaises(frappe.ValidationError) as ctx:
			shift.save()
		self.assertIn("FMS-S126", str(ctx.exception))

	def test_non_stock_service_row_is_still_accepted_and_totalled(self) -> None:
		shift = self._type_row(self.service.name)
		shift.save()
		self.assertEqual(len(shift.item_sales), 1)
		self.assertEqual(flt(shift.total_item_amount), 100)

	def test_service_invoice_still_works_beside_the_guard(self) -> None:
		made = self._sell()
		self.assertEqual(frappe.db.get_value("Sales Invoice", made["name"], "docstatus"), 1)
		self.assertEqual(service_totals(self.shift.name), {self.cashier: 1000})
