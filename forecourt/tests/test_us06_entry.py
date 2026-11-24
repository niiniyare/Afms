"""US-06: live reconciliation on unsaved shift entry (preview with the form's document)."""

from __future__ import annotations

import json

import frappe
from frappe.utils import flt

from forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift import preview
from forecourt.tests.test_opening_balances import _Base


class TestPreviewUnsaved(_Base):
	CODE = "KE-U6-CCC"

	def _form_doc(self, shift) -> dict:
		return json.loads(frappe.as_json(shift.as_dict()))

	def _edit(self, shift, **by_nozzle_closing) -> dict:
		"""Return the form JSON with closings typed in but not saved."""
		data = self._form_doc(shift)
		for row in data["meter_readings"]:
			noz = row["nozzle"]
			if noz in by_nozzle_closing:
				row["closing_elec_cash"] = by_nozzle_closing[noz]
		return data

	def test_unsaved_closing_changes_totals_and_row_values(self) -> None:
		shift = self.new_shift("2026-11-01")
		saved = preview(shift.name)
		self.assertEqual(flt(saved["total_fuel_amount"]), 0)

		n1 = self.meter(shift, self.n1.name)
		data = self._edit(shift, **{self.n1.name: flt(n1.opening_elec_cash) + 18000})
		out = preview(shift.name, json.dumps(data))
		self.assertEqual(flt(out["total_fuel_amount"]), 18000)
		self.assertGreater(flt(out["total_fuel_volume"]), 0)
		row = out["rows"]["meter_readings"][n1.name]
		self.assertEqual(flt(row["amount"]), 18000)
		self.assertAlmostEqual(flt(row["net_volume_l"]), 100.0, places=2)

		shift.reload()
		self.assertEqual(flt(self.meter(shift, self.n1.name).closing_elec_cash), flt(n1.opening_elec_cash))

	def test_unsaved_dip_gives_tank_expected_and_variance(self) -> None:
		shift = self.new_shift("2026-11-01")
		n1 = self.meter(shift, self.n1.name)
		data = self._edit(shift, **{self.n1.name: flt(n1.opening_elec_cash) + 18000})
		tank = self.tank(shift, self.t_pms.name)
		for row in data["tank_dips"]:
			if row["tank"] == self.t_pms.name:
				row["dip_l"] = flt(tank.opening_l) - 100
		out = preview(shift.name, json.dumps(data))
		row = out["rows"]["tank_dips"][tank.name]
		self.assertAlmostEqual(flt(row["sales_l"]), 100.0, places=2)
		self.assertAlmostEqual(flt(row["expected_l"]), flt(tank.opening_l) - 100, places=2)
		self.assertAlmostEqual(flt(row["variance_l"]), 0, places=2)
		self.assertTrue(row["within_tolerance"])

	def test_unsaved_cash_count_changes_cashier_difference(self) -> None:
		shift = self.new_shift("2026-11-01")
		n1 = self.meter(shift, self.n1.name)
		data = self._edit(shift, **{self.n1.name: flt(n1.opening_elec_cash) + 18000})
		data["cash_counts"] = [
			{
				"doctype": "Shift Cash Count",
				"cashier": self.emp,
				"currency": self.currency,
				"amount": 17500,
				"base_amount": 17500,
			}
		]
		out = preview(shift.name, json.dumps(data))
		cashier = next(c for c in out["cashiers"] if c["cashier"] == self.emp)
		self.assertEqual(flt(cashier["expected"]), 18000)
		self.assertEqual(flt(cashier["accounted"]), 17500)
		self.assertEqual(flt(cashier["difference"]), -500)
		self.assertEqual(flt(out["total_difference"]), -500)

	def test_readiness_lists_required_resolutions(self) -> None:
		shift = self.new_shift("2026-11-01")
		n1 = self.meter(shift, self.n1.name)
		data = self._edit(shift, **{self.n1.name: flt(n1.opening_elec_cash) + 18000})
		out = preview(shift.name, json.dumps(data))
		self.assertEqual(out["readiness"]["state"], "Blocked")
		codes = {i["code"] for i in out["readiness"]["items"]}
		self.assertIn("FMS-S105", codes)
		self.assertIn("FMS-S106", codes)

	def test_row_edit_to_locked_opening_returns_errors_not_exception(self) -> None:
		shift = self.new_shift("2026-11-01")
		data = self._form_doc(shift)
		data["meter_readings"][0]["opening_elec_cash"] = 999999
		out = preview(shift.name, json.dumps(data))
		self.assertTrue(out.get("errors"))
		self.assertIn("FMS-S121", " ".join(out["errors"]))

	def test_preview_rejects_mismatched_document(self) -> None:
		shift = self.new_shift("2026-11-01")
		data = self._form_doc(shift)
		data["name"] = "SOMETHING-ELSE"
		with self.assertRaises(frappe.ValidationError):
			preview(shift.name, json.dumps(data))

	def test_preview_writes_nothing(self) -> None:
		shift = self.new_shift("2026-11-01")
		n1 = self.meter(shift, self.n1.name)
		data = self._edit(shift, **{self.n1.name: flt(n1.opening_elec_cash) + 5000})
		before = frappe.db.get_value("Forecourt Shift", shift.name, ["modified", "total_fuel_amount"])
		preview(shift.name, json.dumps(data))
		after = frappe.db.get_value("Forecourt Shift", shift.name, ["modified", "total_fuel_amount"])
		self.assertEqual(before, after)


class TestCompleteDraftEntry(_Base):
	"""A manager enters every kind of figure, saves, and sees a balanced reconciliation."""

	CODE = "KE-U6-DDD"

	def setUp(self) -> None:
		super().setUp()
		from forecourt.tests.test_golden_mvp import _make_customer

		self.customer = _make_customer("US06 Credit Customer")
		self.expense_type = frappe.get_doc(
			{
				"doctype": "Expense Type",
				"expense_type": f"US06 Cleaning {self.CODE}",
				"accounts": [{"company": self.company, "expense_account": self.accounts["till"]}],
			}
		)
		self.expense_type.flags.ignore_permissions = True
		self.expense_type.insert()
		self.shop_item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"{self.CODE}-SHOP",
				"item_name": "Engine Oil 1L",
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		)
		self.shop_item.flags.ignore_permissions = True
		self.shop_item.insert()

	def _enter_everything(self, shift) -> None:
		n1 = self.meter(shift, self.n1.name)
		n1.closing_elec_cash = flt(n1.opening_elec_cash) + 126000
		n1.closing_elec_meter = flt(n1.opening_elec_meter) + 700
		n1.closing_man_meter = flt(n1.opening_man_meter) + 700
		self.tank(shift, self.t_pms.name).dip_l = 7300
		shift.append("item_sales", {"cashier": self.emp, "item": self.shop_item.name, "qty": 5, "rate": 200})
		shift.append(
			"credit_sales",
			{
				"cashier": self.emp,
				"customer": self.customer,
				"item": self.pms.name,
				"nozzle": self.n1.name,
				"qty": 100,
				"rate": 180,
				"amount": 18000,
				"slip_no": "US06-CS-1",
				"sold_at": "2026-11-01 10:00:00",
			},
		)
		for ctype, amount, extra in (
			("Mobile Money", 30000, {"mode_of_payment": "Mobile Money", "reference": "US06-MM-1"}),
			("Card", 10000, {"mode_of_payment": "Card", "reference": "US06-CARD-1"}),
			("Expense", 1000, {"expense_type": self.expense_type.name}),
			("Drop", 5000, {}),
		):
			shift.append(
				"collections",
				{"cashier": self.emp, "collection_type": ctype, "amount": amount, **extra},
			)
		shift.append(
			"cash_counts",
			{
				"cashier": self.emp,
				"currency": self.currency,
				"amount": 63000,
				"base_amount": 63000,
			},
		)

	def test_complete_draft_saves_and_balances(self) -> None:
		shift = self.new_shift("2026-11-01")
		self._enter_everything(shift)
		shift.save()
		shift.reload()

		self.assertEqual(shift.docstatus, 0)
		self.assertEqual(flt(shift.total_fuel_amount), 126000)
		self.assertEqual(flt(shift.total_item_amount), 1000)
		self.assertEqual(flt(shift.total_credit), 18000)
		self.assertEqual(flt(shift.total_mobile), 30000)
		self.assertEqual(flt(shift.total_card), 10000)
		self.assertEqual(flt(shift.total_expenses), 1000)
		self.assertEqual(flt(shift.total_difference), 0)
		cashier = shift.cashiers[0]
		self.assertEqual(flt(cashier.expected), 127000)
		self.assertEqual(flt(cashier.accounted), 127000)
		self.assertEqual(flt(cashier.difference), 0)
		tank = self.tank(shift, self.t_pms.name)
		self.assertAlmostEqual(flt(tank.expected_l), 7300, places=2)
		self.assertAlmostEqual(flt(tank.variance_l), 0, places=2)

	def test_complete_draft_has_no_blocking_readiness_items(self) -> None:
		shift = self.new_shift("2026-11-01")
		self._enter_everything(shift)
		shift.save()
		items = shift.get_close_readiness()["items"]
		self.assertEqual([i for i in items if i["severity"] == "blocking"], [])

	def test_missing_reference_and_expense_type_are_named(self) -> None:
		shift = self.new_shift("2026-11-01")
		self._enter_everything(shift)
		for row in shift.collections:
			if row.collection_type == "Mobile Money":
				row.reference = None
			if row.collection_type == "Expense":
				row.expense_type = None
		shift.save()
		codes = {i["code"] for i in shift.get_close_readiness()["items"]}
		self.assertIn("FMS-S114", codes)
		self.assertIn("FMS-S109", codes)

	def test_delivery_receipt_flows_into_tank_expected_stock(self) -> None:
		from forecourt.tests.golden import _ensure_supplier

		warehouse = frappe.db.get_value("Fuel Tank", self.t_pms.name, "warehouse")
		pr = frappe.get_doc(
			{
				"doctype": "Purchase Receipt",
				"supplier": _ensure_supplier("US06 Fuel Supplier"),
				"company": self.company,
				"posting_date": "2026-11-01",
				"posting_time": "09:00:00",
				"set_posting_time": 1,
				"station": self.station.name,
				"items": [
					{
						"item_code": self.pms.name,
						"qty": 1000,
						"rate": 150,
						"warehouse": warehouse,
						"uom": "Litre",
						"stock_uom": "Litre",
					}
				],
				"fms_delivery_dips": [
					{
						"tank": self.t_pms.name,
						"volume_before_l": 8000,
						"volume_after_l": 9000,
						"received_l": 1000,
					}
				],
			}
		)
		pr.flags.ignore_permissions = True
		pr.insert()
		pr.submit()

		shift = self.new_shift("2026-11-01")
		self._enter_everything(shift)
		self.tank(shift, self.t_pms.name).dip_l = 8300
		shift.save()
		tank = self.tank(shift, self.t_pms.name)
		self.assertAlmostEqual(flt(tank.receipts_l), 1000, places=2)
		self.assertAlmostEqual(flt(tank.expected_l), 8300, places=2)
		self.assertAlmostEqual(flt(tank.variance_l), 0, places=2)

	def test_complete_draft_submits_and_posts(self) -> None:
		orig = frappe.db.get_single_value("Stock Settings", "allow_negative_stock") or 0
		frappe.db.set_single_value("Stock Settings", "allow_negative_stock", 1)
		try:
			shift = self.new_shift("2026-11-01")
			self._enter_everything(shift)
			shift.save()
			shift.reconcile()
			shift.reload()
			shift.submit()
		finally:
			frappe.db.set_single_value("Stock Settings", "allow_negative_stock", orig)

		self.assertEqual(frappe.db.get_value("Forecourt Shift", shift.name, "status"), "Closed")
		by_shift = {"forecourt_shift": shift.name}
		self.assertEqual(frappe.db.count("Nozzle Ledger Entry", by_shift), 2)
		self.assertEqual(frappe.db.count("Wetstock Ledger Entry", by_shift), 2)
		self.assertEqual(frappe.db.count("Cashier Ledger Entry", by_shift), 1)
		nle = frappe.get_all(
			"Nozzle Ledger Entry", filters={**by_shift, "nozzle": self.n1.name}, fields=["net_l", "amount"]
		)
		self.assertAlmostEqual(flt(nle[0].net_l), 700, places=2)
		invoices = frappe.get_all(
			"Sales Invoice",
			filters={"fms_forecourt_shift": shift.name, "docstatus": 1},
			fields=["customer", "grand_total"],
		)
		credit = [i for i in invoices if i.customer == self.customer]
		self.assertEqual(len(credit), 1)
		self.assertEqual(flt(credit[0].grand_total), 18000)
		vouchers = []
		for dt in ("Sales Invoice", "Payment Entry", "Journal Entry", "Stock Reconciliation"):
			vouchers += frappe.get_all(
				dt, filters={"fms_forecourt_shift": shift.name, "docstatus": 1}, pluck="name"
			)
		gl = frappe.get_all(
			"GL Entry",
			filters={"voucher_no": ["in", vouchers], "is_cancelled": 0},
			fields=["debit", "credit"],
		)
		debit = sum(flt(r.debit) for r in gl)
		self.assertGreater(debit, 0)
		self.assertAlmostEqual(debit, sum(flt(r.credit) for r in gl), places=2)
