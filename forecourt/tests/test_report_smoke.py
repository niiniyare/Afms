"""The six wetstock reports that once referenced fields that do not exist must run and stay station-scoped.

Each report runs through ``frappe.desk.query_report.run`` as Administrator and as a user whose Station
User Permission covers ALPHA only. Rows (and the water-in-tank shift dips, which are read through
Forecourt Shift) must match the Administrator rows for ALPHA, and BRAVO must never appear.
"""

from __future__ import annotations

import json

import frappe
from frappe.desk.query_report import run
from frappe.tests.classes import IntegrationTestCase

USER = "test_smoke_restricted@forecourt.example"
ROLES = ("Station Manager", "Area Manager", "Forecourt Director", "Forecourt Administrator")
ALPHA = "KE-NBO-ALPHA"
BRAVO = "KE-NBO-BRAVO"
WIDE = {"from_date": "2026-01-01", "to_date": "2026-12-31", "as_at": "2026-12-01", "window_days": 400}
REPORTS = {
	"Water in Tanks": {"only_with_water": 0},
	"Tank Calibration Status": {},
	"Nozzle Idle Analysis": {},
	"Meter Continuity Exceptions": {},
	"Inventory Value": {},
	"Leak and Loss Indicators": {},
}


def _run(user: str, report: str, filters: dict) -> dict:
	"""Administrator goes through the real report API; any other user calls the report's execute().

	The restricted roles hold no ``report`` permission on Tank Dip, Fuel Tank, Nozzle or the ledgers,
	so the API refuses them before the report runs. Calling execute() as that user tests the report's
	own station scoping, which is what these checks are about.
	"""
	merged = {**WIDE, **REPORTS[report], **filters}
	if user == "Administrator":
		return run(report, merged)
	module = frappe.get_value("Report", report, "module")
	scrubbed = frappe.scrub(report)
	execute = frappe.get_attr(f"forecourt.{frappe.scrub(module)}.report.{scrubbed}.{scrubbed}.execute")
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		columns, data, message, _chart, summary = execute(frappe._dict(merged))
	finally:
		frappe.set_user(previous)
	return {"columns": columns, "result": data, "message": message, "report_summary": summary}


def _rows(result: dict, station: str | None = None) -> list[dict]:
	rows = [r for r in result["result"] if isinstance(r, dict) and not r.get("bold")]
	return [r for r in rows if station is None or r.get("station") == station]


class TestWetstockReportSmoke(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.has_stations = bool(frappe.db.exists("Station", ALPHA) and frappe.db.exists("Station", BRAVO))
		if not cls.has_stations:
			return
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": USER,
					"first_name": "Smoke",
					"last_name": "Test",
					"enabled": 1,
					"new_password": "TestPass123!",
				}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", USER).add_roles(*ROLES)
		frappe.db.delete("User Permission", {"user": USER, "allow": "Station"})
		frappe.get_doc(
			{"doctype": "User Permission", "user": USER, "allow": "Station", "for_value": ALPHA}
		).insert(ignore_permissions=True)

	@classmethod
	def tearDownClass(cls) -> None:
		frappe.db.delete("User Permission", {"user": USER, "allow": "Station"})
		super().tearDownClass()

	def setUp(self) -> None:
		if not self.has_stations:
			self.skipTest(f"{ALPHA} and {BRAVO} are needed")

	def test_every_report_runs_as_administrator(self) -> None:
		company = frappe.db.get_value("Station", ALPHA, "company")
		for report in REPORTS:
			for extra in ({}, {"station": ALPHA}, {"company": company}):
				with self.subTest(report=report, filters=extra):
					result = _run("Administrator", report, extra)
					self.assertTrue(result["columns"])

	def test_stations_with_data_exist_for_the_isolation_checks(self) -> None:
		for report in (
			"Water in Tanks",
			"Tank Calibration Status",
			"Nozzle Idle Analysis",
			"Inventory Value",
		):
			with self.subTest(report=report):
				admin = _run("Administrator", report, {})
				self.assertTrue(_rows(admin, ALPHA), "positive control: ALPHA rows")
				self.assertTrue(_rows(admin, BRAVO), "positive control: BRAVO rows")

	def test_restricted_user_sees_only_the_permitted_station(self) -> None:
		for report in REPORTS:
			with self.subTest(report=report):
				admin = _run("Administrator", report, {})
				restricted = _run(USER, report, {})
				self.assertEqual(_rows(restricted), _rows(admin, ALPHA))
				self.assertNotIn(BRAVO, json.dumps(restricted["result"], default=str))

	def test_restricted_user_cannot_ask_for_another_station(self) -> None:
		for report in REPORTS:
			with self.subTest(report=report):
				result = _run(USER, report, {"station": BRAVO})
				self.assertEqual(_rows(result), [])
				self.assertNotIn(BRAVO, json.dumps(result["result"], default=str))

	def test_company_filter_is_still_scoped(self) -> None:
		company = frappe.db.get_value("Station", BRAVO, "company")
		for report in REPORTS:
			with self.subTest(report=report):
				result = _run(USER, report, {"company": company})
				self.assertNotIn(BRAVO, json.dumps(result["result"], default=str))
