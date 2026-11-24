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
