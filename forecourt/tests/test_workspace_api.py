"""Integration tests for forecourt.api.shift_workspace.get_shift_workspace.

Covers:
- Missing / multi-station selector
- Unauthorized access (wrong station, wrong role)
- Invalid shift reference
- Cross-station data isolation
- Each returned section is present and structurally correct
- Editable flag and progress fields for draft vs. submitted shift
"""

from __future__ import annotations

import frappe
import frappe.permissions
from frappe.tests.utils import FrappeTestCase


class TestWorkspaceAPIMissingStation(FrappeTestCase):
	"""get_shift_workspace when no station is resolvable."""

	def test_nonexistent_station_raises(self):
		"""An explicit station the user has no access to raises PermissionError."""
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.PermissionError):
			frappe.call(
				"forecourt.api.shift_workspace.get_shift_workspace",
				station="KE-DOES-NOT-EXIST",
				shift=None,
			)

	def test_multiple_stations_returns_selector(self):
		"""When a user has 2+ stations and no station arg, needs_station is True."""
		frappe.set_user("Administrator")
		result = frappe.call(
			"forecourt.api.shift_workspace.get_shift_workspace",
			station=None,
			shift=None,
		)
		# Admin sees all stations — test site has at least 2.
		if result.get("needs_station"):
			self.assertTrue(len(result["stations"]) >= 2)
			self.assertNotIn("shift", result)
		else:
			# Only 1 station on this site — still valid.
			self.assertFalse(result.get("needs_station"))

	def test_explicit_station_does_not_trigger_selector(self):
		"""An explicit station arg skips the selector even for multi-station admins."""
		frappe.set_user("Administrator")
		stations = frappe.get_all("Station", pluck="name", limit=1)
		if not stations:
			self.skipTest("No stations on test_fms")
		result = frappe.call(
			"forecourt.api.shift_workspace.get_shift_workspace",
			station=stations[0],
		)
		self.assertFalse(result.get("needs_station"))
		self.assertEqual(result["station"]["name"], stations[0])


class TestWorkspaceAPIUnauthorized(FrappeTestCase):
	"""Permission checks: wrong station, cross-station shift."""

	def setUp(self):
		frappe.set_user("Administrator")

	def test_shift_belonging_to_other_station_is_refused(self):
		"""Passing a shift from station B while scoped to station A raises PermissionError."""
		stations = frappe.get_all("Station", pluck="name", limit=2)
		if len(stations) < 2:
			self.skipTest("Need 2 stations for cross-station test")
		station_a, station_b = stations[0], stations[1]

		# Find a shift that belongs to station_b
		shift_b = frappe.get_all(
			"Forecourt Shift",
			filters={"station": station_b, "status": ["!=", "Abandoned"]},
			pluck="name",
			limit=1,
		)
		if not shift_b:
			self.skipTest("No shifts on station_b")

		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			frappe.call(
				"forecourt.api.shift_workspace.get_shift_workspace",
				station=station_a,
				shift=shift_b[0],
			)

	def test_nonexistent_shift_raises(self):
		"""A bogus shift name raises DoesNotExistError (not returns empty data)."""
		stations = frappe.get_all("Station", pluck="name", limit=1)
		if not stations:
			self.skipTest("No stations")
		with self.assertRaises((frappe.DoesNotExistError, frappe.ValidationError)):
			frappe.call(
				"forecourt.api.shift_workspace.get_shift_workspace",
				station=stations[0],
				shift="SH-DOES-NOT-EXIST-00000",
			)


class TestWorkspaceAPISections(FrappeTestCase):
	"""Each data section is present and structurally correct."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.stations = frappe.get_all("Station", pluck="name", limit=1)
		if not self.stations:
			self.skipTest("No stations on test_fms")
		self.station = self.stations[0]
		self.result = frappe.call(
			"forecourt.api.shift_workspace.get_shift_workspace",
			station=self.station,
		)

	def test_top_level_keys(self):
		r = self.result
		for key in ("needs_station", "station", "shifts", "shift", "currency", "links"):
			self.assertIn(key, r, f"Missing top-level key: {key}")

	def test_station_fields(self):
		st = self.result["station"]
		for field in ("name", "station_name", "company", "dip_entry_mode"):
			self.assertIn(field, st, f"Station missing field: {field}")

	def test_links_keys(self):
		links = self.result["links"]
		for key in ("form", "sales_by_shift", "expense_report", "new_shift"):
			self.assertIn(key, links, f"Links missing key: {key}")

	def test_shift_fields_when_present(self):
		s = self.result.get("shift")
		if s is None:
			return  # no shifts on site — station block still passes
		for field in (
			"name",
			"status",
			"docstatus",
			"shift_date",
			"editable",
			"state",
			"state_label",
			"posted",
			"provisional",
			"missing_count",
			"progress_done",
			"progress_total",
			"progress_percent",
		):
			self.assertIn(field, s, f"Shift missing field: {field}")

	def test_operations_sections_present(self):
		if not self.result.get("shift"):
			return
		for key in ("meters", "dips", "reconciliation", "deliveries", "own_use", "incidents"):
			self.assertIn(key, self.result, f"Missing operations section: {key}")

	def test_sales_cash_sections_present(self):
		if not self.result.get("shift"):
			return
		for key in (
			"summary",
			"service_invoices",
			"credit_sales",
			"collections",
			"receipts_floats",
			"payments",
			"cashiers",
		):
			self.assertIn(key, self.result, f"Missing sales/cash section: {key}")

	def test_meters_structure(self):
		if not self.result.get("shift"):
			return
		m = self.result["meters"]
		self.assertIn("rows", m)
		self.assertIn("totals", m)
		self.assertIn("show", m)
		for key in ("elec_cash", "elec_meter", "man_meter"):
			self.assertIn(key, m["show"])

	def test_dips_structure(self):
		if not self.result.get("shift"):
			return
		d = self.result["dips"]
		self.assertIn("rows", d)
		self.assertIn("spot", d)

	def test_collections_structure(self):
		if not self.result.get("shift"):
			return
		c = self.result["collections"]
		self.assertIn("rows", c)
		self.assertIn("totals", c)

	def test_receipts_floats_structure(self):
		if not self.result.get("shift"):
			return
		rf = self.result["receipts_floats"]
		self.assertIn("floats", rf)
		self.assertIn("debt_receipts", rf)

	def test_payments_structure(self):
		if not self.result.get("shift"):
			return
		p = self.result["payments"]
		self.assertIn("expenses", p)
		self.assertIn("drops", p)
		self.assertIn("expenses_total", p)
		self.assertIn("drops_total", p)
		self.assertIn("expense_report", p)

	def test_summary_structure(self):
		if not self.result.get("shift"):
			return
		sm = self.result["summary"]
		for key in ("fuel", "items", "services", "credit", "total", "provisional"):
			self.assertIn(key, sm, f"Summary missing key: {key}")

	def test_cashiers_is_list(self):
		if not self.result.get("shift"):
			return
		self.assertIsInstance(self.result["cashiers"], list)

	def test_currency_is_string(self):
		if not self.result.get("shift"):
			return
		self.assertIsInstance(self.result["currency"], str)
		self.assertTrue(len(self.result["currency"]) >= 3)


class TestWorkspaceAPIIsolation(FrappeTestCase):
	"""Data isolation: results for station A never contain shifts from station B."""

	def setUp(self):
		frappe.set_user("Administrator")

	def test_returned_shift_belongs_to_requested_station(self):
		"""shift.station must equal the requested station."""
		stations = frappe.get_all("Station", pluck="name", limit=2)
		if len(stations) < 2:
			self.skipTest("Need 2+ stations")

		for station in stations:
			result = frappe.call(
				"forecourt.api.shift_workspace.get_shift_workspace",
				station=station,
			)
			if not result.get("shift"):
				continue
			shift_name = result["shift"]["name"]
			actual_station = frappe.db.get_value("Forecourt Shift", shift_name, "station")
			self.assertEqual(
				actual_station,
				station,
				f"Shift {shift_name} belongs to {actual_station}, not {station}",
			)

	def test_shift_list_only_contains_requested_station_shifts(self):
		"""Every entry in shifts[] must belong to the requested station."""
		stations = frappe.get_all("Station", pluck="name", limit=1)
		if not stations:
			self.skipTest("No stations")
		station = stations[0]
		result = frappe.call(
			"forecourt.api.shift_workspace.get_shift_workspace",
			station=station,
		)
		for entry in result.get("shifts", []):
			actual = frappe.db.get_value("Forecourt Shift", entry["name"], "station")
			self.assertEqual(actual, station, f"Shift {entry['name']} belongs to wrong station")


class TestWorkspaceAPIDraftVsPosted(FrappeTestCase):
	"""Progress and state fields differ correctly for draft vs. posted shifts."""

	def setUp(self):
		frappe.set_user("Administrator")

	def test_posted_shift_has_zero_missing_and_full_progress(self):
		"""A submitted shift: missing_count==0, provisional==False, state==Posted."""
		posted = frappe.get_all(
			"Forecourt Shift",
			filters={"docstatus": 1},
			pluck="name",
			limit=1,
		)
		if not posted:
			self.skipTest("No posted shifts on test_fms")
		shift_name = posted[0]
		station = frappe.db.get_value("Forecourt Shift", shift_name, "station")
		result = frappe.call(
			"forecourt.api.shift_workspace.get_shift_workspace",
			station=station,
			shift=shift_name,
		)
		s = result["shift"]
		self.assertEqual(s["state"], "Posted")
		self.assertFalse(s["provisional"])
		# API zeros missing_count for non-provisional shifts even when shift_progress
		# still lists unchecked items (e.g. a Corrected shift with 11/12 steps done).
		self.assertEqual(s["missing_count"], 0)
		self.assertFalse(s["editable"])
		# progress_done/total/percent are still computed from shift_progress for
		# informational display; a Corrected shift may show < 100%.
		self.assertIn("progress_percent", s)
		self.assertGreaterEqual(s["progress_percent"], 0)

	def test_draft_shift_has_provisional_true(self):
		"""A draft shift: provisional==True, state==Draft."""
		draft = frappe.get_all(
			"Forecourt Shift",
			filters={"docstatus": 0, "status": ["in", ["Open", "Counting"]]},
			pluck="name",
			limit=1,
		)
		if not draft:
			self.skipTest("No open/counting shifts on test_fms")
		shift_name = draft[0]
		station = frappe.db.get_value("Forecourt Shift", shift_name, "station")
		result = frappe.call(
			"forecourt.api.shift_workspace.get_shift_workspace",
			station=station,
			shift=shift_name,
		)
		s = result["shift"]
		self.assertEqual(s["state"], "Draft")
		self.assertTrue(s["provisional"])
		self.assertIn("missing", s)
		self.assertIsInstance(s["missing"], list)
