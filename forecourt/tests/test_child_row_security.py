"""Child-row security: Shift Meter Reading and Shift Tank Dip cannot be bypassed.

The browser check F04 showed that parent validation does not protect rows reached
directly through ``/api/resource/<child doctype>/<name>``. These tests drive the same
code paths the REST layer uses (``frappe.api.v1`` / ``frappe.api.v2`` handlers,
``frappe.client``) and plain document operations, and assert both the FMS error code and
that the stored data is unchanged.

Integration tests: they need a bench site.
"""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.utils import flt

from forecourt.tests.test_opening_balances import _Base

METER = "Shift Meter Reading"
TANK = "Shift Tank Dip"


def _put_v1(doctype: str, name: str, data: dict):
	"""What PUT /api/resource/<doctype>/<name> does (frappe.api.v1.update_doc)."""
	from frappe.api import v1

	with patch.object(v1, "get_request_form_data", return_value=dict(data)):
		return v1.update_doc(doctype, name)


def _put_v2(doctype: str, name: str, data: dict):
	"""What PATCH /api/v2/document/<doctype>/<name> does."""
	from frappe.api import v2

	frappe.local.form_dict = frappe._dict(data)
	return v2.update_doc(doctype, name)


def _delete_v1(doctype: str, name: str):
	from frappe.api import v1

	return v1.delete_doc(doctype, name)


def _delete_v2(doctype: str, name: str):
	from frappe.api import v2

	return v2.delete_doc(doctype, name)


class _RowBase(_Base):
	CODE = "KE-ROW-SEC"

	def setUp(self) -> None:
		super().setUp()
		self.shift = self.new_shift("2026-11-01")
		self.m1 = self.meter(self.shift, self.n1.name)
		self.m2 = self.meter(self.shift, self.n2.name)
		self.t1 = self.tank(self.shift, self.t_pms.name)

	def stored(self, doctype: str, name: str, *fields: str):
		return frappe.db.get_value(doctype, name, list(fields), as_dict=True)

	def assertRejected(self, fn, code: str):
		with self.assertRaises(frappe.ValidationError) as ctx:
			fn()
		self.assertIn(code, str(ctx.exception))
		return str(ctx.exception)

	def row_count(self, doctype: str) -> int:
		return frappe.db.count(doctype, {"parent": self.shift.name})

	def split_segment(self, shift_name: str, nozzle: str) -> str:
		"""Mimic Fuel Price Change: add a segment-2 meter row for *nozzle* (validate skipped)."""
		shift = frappe.get_doc("Forecourt Shift", shift_name)
		cur = next(r for r in shift.meter_readings if r.nozzle == nozzle and (r.segment_no or 1) == 1)
		shift.append(
			"meter_readings",
			{
				"nozzle": nozzle,
				"tank": cur.tank,
				"item": cur.item,
				"cashier": cur.cashier,
				"segment_no": 2,
				"price": 190,
				"rec_elec_cash": cur.rec_elec_cash,
				"rec_elec_meter": cur.rec_elec_meter,
				"rec_man_meter": cur.rec_man_meter,
				"row_sales_basis": cur.row_sales_basis,
				"source": "Manual",
			},
		)
		shift.flags.ignore_validate = True
		shift.flags.fms_segment_split = True
		shift.save(ignore_permissions=True)
		shift.reload()
		return next(r for r in shift.meter_readings if r.nozzle == nozzle and r.segment_no == 2).name


class TestDirectMeterRowUpdate(_RowBase):
	"""PUT /api/resource/Shift Meter Reading/<name>"""

	def test_put_opening_rejected_v1(self) -> None:
		for key in ("opening_elec_cash", "opening_elec_meter", "opening_man_meter"):
			self.assertRejected(lambda k=key: _put_v1(METER, self.m1.name, {k: 1}), "FMS-S121")
		row = self.stored(METER, self.m1.name, "opening_elec_cash", "opening_elec_meter", "opening_man_meter")
		self.assertEqual(flt(row.opening_elec_cash), 10000)
		self.assertEqual(flt(row.opening_elec_meter), 100)
		self.assertEqual(flt(row.opening_man_meter), 100)

	def test_put_opening_rejected_v2(self) -> None:
		self.assertRejected(lambda: _put_v2(METER, self.m1.name, {"opening_elec_cash": 5}), "FMS-S121")
		self.assertEqual(flt(self.stored(METER, self.m1.name, "opening_elec_cash").opening_elec_cash), 10000)

	def test_put_opening_rejected_via_document_save(self) -> None:
		row = frappe.get_doc(METER, self.m1.name)
		row.opening_elec_cash = 3
		self.assertRejected(row.save, "FMS-S121")

	def test_put_blank_fixed_fields_rejected(self) -> None:
		"""Blanking price / basis / segment would make the row silently sell nothing."""
		for field, value in (
			("price", 0),
			("row_sales_basis", ""),
			("segment_no", 0),
			("nozzle", ""),
			("rec_elec_cash", 0),
		):
			self.assertRejected(lambda f=field, v=value: _put_v1(METER, self.m1.name, {f: v}), "FMS-S124")
		row = self.stored(
			METER, self.m1.name, "price", "row_sales_basis", "segment_no", "nozzle", "rec_elec_cash"
		)
		self.assertEqual(flt(row.price), 180)
		self.assertEqual(row.row_sales_basis, "Elec Cash")
		self.assertEqual(row.segment_no, 1)
		self.assertEqual(row.nozzle, self.n1.name)
		self.assertEqual(row.rec_elec_cash, 1)

	def test_put_changed_fixed_fields_rejected(self) -> None:
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"price": 1}), "FMS-S124")
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"row_sales_basis": "Man Mtr"}), "FMS-S124")
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"nozzle": self.n2.name}), "FMS-S124")
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"segment_no": 2}), "FMS-S124")

	def test_put_row_to_another_shift_rejected(self) -> None:
		other = self.new_shift("2026-11-02", allow_open_drafts=True)
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"parent": other.name}), "FMS-S123")
		self.assertEqual(self.stored(METER, self.m1.name, "parent").parent, self.shift.name)

	def test_put_closing_reading_still_allowed(self) -> None:
		_put_v1(METER, self.m1.name, {"closing_elec_cash": 10500})
		row = self.stored(METER, self.m1.name, "closing_elec_cash", "opening_elec_cash", "price")
		self.assertEqual(flt(row.closing_elec_cash), 10500)
		self.assertEqual(flt(row.opening_elec_cash), 10000)
		self.assertEqual(flt(row.price), 180)

	def test_put_on_submitted_or_abandoned_shift_rejected(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Abandoned")
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"closing_elec_cash": 1}), "FMS-S123")
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"status": "Closed", "docstatus": 1})
		self.assertRejected(lambda: _put_v1(METER, self.m1.name, {"closing_elec_cash": 1}), "FMS-S123")


class TestDirectMeterRowDeleteAndInsert(_RowBase):
	def test_delete_v1_rejected(self) -> None:
		before = self.row_count(METER)
		self.assertRejected(lambda: _delete_v1(METER, self.m1.name), "FMS-S123")
		self.assertEqual(self.row_count(METER), before)

	def test_delete_v2_and_client_delete_rejected(self) -> None:
		before = self.row_count(METER)
		self.assertRejected(lambda: _delete_v2(METER, self.m1.name), "FMS-S123")
		self.assertRejected(lambda: frappe.client.delete_doc(METER, self.m1.name), "FMS-S123")
		self.assertRejected(lambda: frappe.delete_doc(METER, self.m1.name), "FMS-S123")
		self.assertEqual(self.row_count(METER), before)

	def test_delete_then_recreate_cannot_lose_price_or_basis(self) -> None:
		"""The F04 exploit: delete the row, add a bare one, get zero sales without error."""
		before = self.row_count(METER)
		self.assertRejected(lambda: _delete_v1(METER, self.m1.name), "FMS-S123")
		bare = frappe.get_doc(
			{
				"doctype": METER,
				"parent": self.shift.name,
				"parenttype": "Forecourt Shift",
				"parentfield": "meter_readings",
				"nozzle": self.n1.name,
				"closing_elec_cash": 20000,
			}
		)
		self.assertRejected(bare.insert, "FMS-S123")
		self.assertEqual(self.row_count(METER), before)
		row = self.stored(METER, self.m1.name, "price", "row_sales_basis")
		self.assertEqual(flt(row.price), 180)
		self.assertEqual(row.row_sales_basis, "Elec Cash")

	def test_duplicate_row_insert_rejected(self) -> None:
		before = self.row_count(METER)
		dup = frappe.get_doc(
			{
				"doctype": METER,
				"parent": self.shift.name,
				"parenttype": "Forecourt Shift",
				"parentfield": "meter_readings",
				"nozzle": self.n1.name,
				"tank": self.t_pms.name,
				"item": self.pms.name,
				"segment_no": 1,
				"price": 180,
				"rec_elec_cash": 1,
				"row_sales_basis": "Elec Cash",
				"opening_elec_cash": 3,
			}
		)
		self.assertRejected(dup.insert, "FMS-S123")
		self.assertEqual(self.row_count(METER), before)

	def test_duplicate_row_via_parent_save_rejected(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		dup = doc.meter_readings[0].as_dict()
		dup.pop("name", None)
		doc.append("meter_readings", dup)
		msg = self.assertRejected(doc.save, "FMS-S123")
		self.assertIn("appears 2 times", msg)

	def test_parent_save_with_replaced_row_rejected(self) -> None:
		"""Replacement keeps the right openings but drops price and basis."""
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		old = self.meter(doc, self.n1.name)
		doc.remove(old)
		doc.append(
			"meter_readings",
			{
				"nozzle": self.n1.name,
				"tank": self.t_pms.name,
				"item": self.pms.name,
				"segment_no": 1,
				"opening_elec_cash": 10000,
				"closing_elec_cash": 20000,
			},
		)
		msg = self.assertRejected(doc.save, "FMS-S123")
		self.assertIn("FMS-S124", msg)  # the replacement row is also incomplete
		self.assertEqual(self.row_count(METER), 2)

	def test_parent_save_with_row_removed_rejected(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		doc.remove(self.meter(doc, self.n2.name))
		self.assertRejected(doc.save, "FMS-S123")
		self.assertEqual(self.row_count(METER), 2)

	def test_parent_api_update_with_blanked_child_rejected(self) -> None:
		"""frappe.client.save with a child payload that blanks price and basis."""
		payload = frappe.get_doc("Forecourt Shift", self.shift.name).as_dict()
		payload["meter_readings"][0]["price"] = 0
		payload["meter_readings"][0]["row_sales_basis"] = ""
		msg = self.assertRejected(lambda: frappe.client.save(payload), "FMS-S124")
		self.assertIn("no price", msg)

	def test_parent_save_legitimate_closing_edit_allowed(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		self.meter(doc, self.n1.name).closing_elec_cash = 10800
		doc.save()
		doc.reload()
		row = self.meter(doc, self.n1.name)
		self.assertEqual(flt(row.closing_elec_cash), 10800)
		self.assertEqual((row.row_sales_basis, flt(row.price), row.segment_no), ("Elec Cash", 180, 1))

	def test_insert_payload_rows_are_completed_not_duplicated(self) -> None:
		"""A caller-supplied row without segment/basis is completed; the template adds no second one."""
		doc = frappe.get_doc(
			{
				"doctype": "Forecourt Shift",
				"station": self.station.name,
				"company": self.company,
				"shift_template": self.tmpl.name,
				"shift_date": "2026-11-05",
				"prices": [{"item": self.pms.name, "price": 180}, {"item": self.ago.name, "price": 170}],
				"meter_readings": [
					{
						"nozzle": self.n1.name,
						"cashier": self.emp,
						"rec_elec_cash": 1,
						"opening_elec_cash": 1,
					}
				],
			}
		)
		doc.flags.ignore_permissions = True
		with patch("forecourt.forecourt_shift.openings.open_drafts", return_value=[]):
			doc.insert()
		rows = [r for r in doc.meter_readings if r.nozzle == self.n1.name]
		self.assertEqual(len(rows), 1)
		self.assertEqual((rows[0].segment_no, rows[0].row_sales_basis), (1, "Elec Cash"))
		self.assertEqual(flt(rows[0].price), 180)
		self.assertEqual(flt(rows[0].opening_elec_cash), 10000)


class TestMultipleSegments(_RowBase):
	def setUp(self) -> None:
		super().setUp()
		self.seg2 = self.split_segment(self.shift.name, self.n1.name)

	def test_split_row_is_created_by_the_price_change_path(self) -> None:
		row = self.stored(METER, self.seg2, "segment_no", "price", "row_sales_basis", "nozzle")
		self.assertEqual((row.segment_no, flt(row.price), row.nozzle), (2, 190, self.n1.name))
		self.assertEqual(row.row_sales_basis, "Elec Cash")

	def test_segment2_fixed_fields_and_delete_protected(self) -> None:
		before = self.row_count(METER)
		self.assertRejected(lambda: _put_v1(METER, self.seg2, {"price": 0}), "FMS-S124")
		self.assertRejected(lambda: _put_v1(METER, self.seg2, {"row_sales_basis": ""}), "FMS-S124")
		self.assertRejected(lambda: _put_v1(METER, self.seg2, {"segment_no": 1}), "FMS-S124")
		self.assertRejected(lambda: _delete_v1(METER, self.seg2), "FMS-S123")
		self.assertEqual(self.row_count(METER), before)

	def test_segment2_opening_direct_edit_rejected_once_set(self) -> None:
		frappe.db.set_value(METER, self.seg2, "opening_elec_cash", 10300)
		self.assertRejected(lambda: _put_v1(METER, self.seg2, {"opening_elec_cash": 1}), "FMS-S121")
		self.assertEqual(flt(self.stored(METER, self.seg2, "opening_elec_cash").opening_elec_cash), 10300)

	def test_segment2_opening_follows_segment1_closing_on_parent_save(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		seg1 = next(r for r in doc.meter_readings if r.nozzle == self.n1.name and r.segment_no == 1)
		seg2 = next(r for r in doc.meter_readings if r.name == self.seg2)
		seg1.closing_elec_cash = 10400
		doc.save()
		doc.reload()
		seg2 = next(r for r in doc.meter_readings if r.name == self.seg2)
		self.assertEqual(flt(seg2.opening_elec_cash), 10400)

	def test_segment2_opening_cannot_be_forced_off_segment1_closing(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		seg1 = next(r for r in doc.meter_readings if r.nozzle == self.n1.name and r.segment_no == 1)
		seg2 = next(r for r in doc.meter_readings if r.name == self.seg2)
		seg1.closing_elec_cash = 10400
		seg2.opening_elec_cash = 99999
		self.assertRejected(doc.save, "FMS-S121")

	def test_extra_segment_row_added_directly_or_via_parent_rejected(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		src = self.meter(doc, self.n2.name)
		doc.append(
			"meter_readings",
			{
				"nozzle": self.n2.name,
				"tank": src.tank,
				"item": src.item,
				"segment_no": 2,
				"price": 190,
				"rec_elec_cash": 1,
				"row_sales_basis": "Elec Cash",
			},
		)
		self.assertRejected(doc.save, "FMS-S123")

	def test_two_segment_rows_with_same_segment_number_rejected(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		dup = next(r for r in doc.meter_readings if r.name == self.seg2).as_dict()
		dup.pop("name", None)
		doc.append("meter_readings", dup)
		self.assertRejected(doc.save, "FMS-S123")


class TestTankRows(_RowBase):
	def test_put_opening_rejected(self) -> None:
		self.assertRejected(lambda: _put_v1(TANK, self.t1.name, {"opening_l": 1}), "FMS-S121")
		self.assertEqual(flt(self.stored(TANK, self.t1.name, "opening_l").opening_l), 8000)

	def test_put_opening_rejected_via_parent_and_client(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		self.tank(doc, self.t_pms.name).opening_l = 1
		self.assertRejected(doc.save, "FMS-S121")
		self.assertRejected(lambda: frappe.client.set_value(TANK, self.t1.name, "opening_l", 5), "FMS-S121")

	def test_put_fixed_fields_rejected(self) -> None:
		self.assertRejected(lambda: _put_v1(TANK, self.t1.name, {"tank": self.t_ago.name}), "FMS-S124")
		self.assertRejected(lambda: _put_v1(TANK, self.t1.name, {"tank": ""}), "FMS-S124")
		# item is fetched from the tank on every save, so a forged item is overwritten, not stored
		_put_v1(TANK, self.t1.name, {"item": self.ago.name})
		self.assertEqual(self.stored(TANK, self.t1.name, "tank", "item").item, self.pms.name)
		self.assertEqual(self.stored(TANK, self.t1.name, "tank").tank, self.t_pms.name)

	def test_dip_entry_allowed(self) -> None:
		_put_v1(TANK, self.t1.name, {"dip_l": 7900})
		row = self.stored(TANK, self.t1.name, "dip_l", "opening_l")
		self.assertEqual((flt(row.dip_l), flt(row.opening_l)), (7900, 8000))

	def test_delete_rejected_at_every_entry_point(self) -> None:
		before = self.row_count(TANK)
		self.assertRejected(lambda: _delete_v1(TANK, self.t1.name), "FMS-S123")
		self.assertRejected(lambda: _delete_v2(TANK, self.t1.name), "FMS-S123")
		self.assertRejected(lambda: frappe.client.delete_doc(TANK, self.t1.name), "FMS-S123")
		self.assertEqual(self.row_count(TANK), before)

	def test_delete_and_replace_via_parent_rejected(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		doc.remove(self.tank(doc, self.t_pms.name))
		doc.append(
			"tank_dips",
			{"tank": self.t_pms.name, "item": self.pms.name, "opening_l": 8000, "dip_l": 8000},
		)
		self.assertRejected(doc.save, "FMS-S123")
		self.assertEqual(self.row_count(TANK), 2)

	def test_direct_insert_and_duplicate_rejected(self) -> None:
		before = self.row_count(TANK)
		dup = frappe.get_doc(
			{
				"doctype": TANK,
				"parent": self.shift.name,
				"parenttype": "Forecourt Shift",
				"parentfield": "tank_dips",
				"tank": self.t_pms.name,
				"item": self.pms.name,
				"opening_l": 1,
			}
		)
		self.assertRejected(dup.insert, "FMS-S123")
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		d = self.tank(doc, self.t_pms.name).as_dict()
		d.pop("name", None)
		doc.append("tank_dips", d)
		self.assertRejected(doc.save, "FMS-S123")
		self.assertEqual(self.row_count(TANK), before)

	def test_tank_dip_allowed_via_parent_save(self) -> None:
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		self.tank(doc, self.t_pms.name).dip_l = 7950
		doc.save()
		doc.reload()
		row = self.tank(doc, self.t_pms.name)
		self.assertEqual((flt(row.dip_l), flt(row.opening_l)), (7950, 8000))


class TestCorrectionFlagStillWorks(_RowBase):
	"""Authorised correction code sets frappe.flags.fms_correction and is not blocked at row level."""

	def test_correction_flag_allows_direct_row_changes(self) -> None:
		row = frappe.get_doc(METER, self.m1.name)
		row.opening_elec_cash = 10100
		self.assertRejected(row.save, "FMS-S121")
		frappe.flags.fms_correction = True
		try:
			row = frappe.get_doc(METER, self.m1.name)
			row.opening_elec_cash = 10100
			row.save()
		finally:
			frappe.flags.fms_correction = False
		self.assertEqual(flt(self.stored(METER, self.m1.name, "opening_elec_cash").opening_elec_cash), 10100)
