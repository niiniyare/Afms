"""US-06: a manager creates a shift and sees every nozzle, tank, cashier and price pre-filled."""

from __future__ import annotations

import frappe
from frappe.utils import flt

from forecourt.forecourt_shift.create import create_shift
from forecourt.tests.test_opening_balances import _Base


class TestCreateShiftPrefill(_Base):
	CODE = "KE-U6-BBB"

	def setUp(self) -> None:
		super().setUp()
		price_list = frappe.get_cached_doc("Station", self.station.name).price_list
		for item, rate in ((self.pms.name, 180), (self.ago.name, 170)):
			frappe.get_doc(
				{
					"doctype": "Item Price",
					"item_code": item,
					"price_list": price_list,
					"price_list_rate": rate,
					"selling": 1,
					"valid_from": "2026-01-01",
				}
			).insert(ignore_permissions=True)

	def _create(self, shift_date: str = "2026-11-01"):
		out = create_shift(self.station.name, self.tmpl.name, shift_date)
		return frappe.get_doc("Forecourt Shift", out["shift"])

	def test_prefill_rows_for_every_nozzle_tank_cashier(self) -> None:
		s = self._create()
		self.assertEqual({r.nozzle for r in s.meter_readings}, {self.n1.name, self.n2.name})
		self.assertEqual({r.tank for r in s.tank_dips}, {self.t_pms.name, self.t_ago.name})
		self.assertEqual({r.cashier for r in s.cashiers}, {self.emp})
		self.assertEqual({r.item for r in s.prices}, {self.pms.name, self.ago.name})
		for r in s.prices:
			self.assertGreater(flt(r.price), 0)
		self.assertEqual(s.status, "Open")
		self.assertEqual(s.docstatus, 0)

	def test_shift_window_and_date(self) -> None:
		s = self._create("2026-11-01")
		self.assertEqual(str(frappe.utils.getdate(s.shift_start)), "2026-11-01")
		self.assertEqual(s.shift_date, frappe.utils.getdate("2026-11-01"))
		self.assertTrue(s.shift_end)
		self.assertGreater(frappe.utils.get_datetime(s.shift_end), frappe.utils.get_datetime(s.shift_start))

	def test_second_draft_refused(self) -> None:
		self._create("2026-11-01")
		with self.assertRaises(frappe.ValidationError) as ctx:
			create_shift(self.station.name, self.tmpl.name, "2026-11-02")
		self.assertIn("FMS-S116", str(ctx.exception))

	def test_overlap_with_submitted_shift_refused(self) -> None:
		a = self._create("2026-11-01")
		self.fake_submit(
			a, {self.n1.name: 12000, self.n2.name: 6000}, {self.t_pms.name: 7000, self.t_ago.name: 4800}
		)
		with self.assertRaises(frappe.ValidationError) as ctx:
			create_shift(self.station.name, self.tmpl.name, "2026-11-01")
		self.assertIn("FMS-S110", str(ctx.exception))

	def test_prices_locked_after_create(self) -> None:
		s = self._create()
		row = s.prices[0]
		s.prices[0].price = flt(row.price) + 50
		with self.assertRaises(frappe.ValidationError):
			s.save()

	def test_cashier_float_comes_from_template_roster(self) -> None:
		self.tmpl.append("cashiers", {"cashier": self.emp, "float_amount": 2000})
		self.tmpl.flags.ignore_permissions = True
		self.tmpl.save()
		frappe.clear_document_cache("Forecourt Shift Template", self.tmpl.name)
		s = self._create()
		self.assertEqual([flt(r.float_amount) for r in s.cashiers if r.cashier == self.emp], [2000.0])
