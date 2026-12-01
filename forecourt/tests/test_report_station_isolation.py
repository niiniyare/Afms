"""Station data isolation for Monthly Station Report and Shortage Recovery.

Both reports read ledger rows with ``frappe.get_all``, which ignores User Permissions, so they
restrict stations themselves through ``forecourt.reports.common.apply_station_permission``. These
tests run them through the real ``frappe.desk.query_report.run`` API (and the CSV export builder)
as a plain Station Manager permitted for ALPHA only, BRAVO only, or both, and compare against the
Administrator result for the same filters. Every negative check has a positive control, so a refusal
or an empty result is never mistaken for isolation.

A user with no Station or Station Group User Permission is unrestricted by design
(``get_permitted_stations`` returns None), so that case is not asserted here.
"""

from __future__ import annotations

import json

import frappe
from frappe.desk.query_report import _export_query, run
from frappe.tests.classes import IntegrationTestCase

USER = "test_iso_restricted@forecourt.example"
ALPHA = "KE-NBO-ALPHA"
BRAVO = "KE-NBO-BRAVO"
YEAR = {"from_date": "2026-01-01", "to_date": "2026-12-31"}
MONTHLY = "Monthly Station Report"
SHORTAGE = "Shortage Recovery"
DENIED = "FMS-R902"


def _permit(*stations: str) -> None:
	frappe.db.delete("User Permission", {"user": USER, "allow": "Station"})
	for station in stations:
		frappe.get_doc(
			{"doctype": "User Permission", "user": USER, "allow": "Station", "for_value": station}
		).insert(ignore_permissions=True)


def _as(user: str, fn, *args, **kwargs):
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user(previous)


def _run(user: str, report: str, filters: dict) -> dict:
	return _as(user, run, report, filters)


def _export(user: str, report: str, filters: dict) -> str:
	params = frappe._dict(
		report_name=report,
		file_format_type="CSV",
		filters=json.dumps(filters),
		custom_columns="[]",
	)
	_name, _ext, content = _as(user, _export_query, params, {"delimiter": ",", "quoting": 0}, False)
	return content.decode() if isinstance(content, bytes) else str(content)


def _monthly(user: str, station) -> dict:
	return _run(user, MONTHLY, {"station": station, **YEAR})


def _data_rows(result: dict) -> list[dict]:
	return [r for r in result["result"] if isinstance(r, dict)]


def _stations(result: dict) -> set[str]:
	return {r["station"] for r in _data_rows(result) if r.get("station")}


def _total_row(result: dict) -> dict | None:
	return next((r for r in _data_rows(result) if r.get("bold")), None)


def _cards(result: dict) -> dict:
	return {c["label"]: c["value"] for c in result.get("report_summary") or []}


class TestReportStationIsolation(IntegrationTestCase):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.has_data = False
		if not (frappe.db.exists("Station", ALPHA) and frappe.db.exists("Station", BRAVO)):
			return
		cls.admin_month = {s: _monthly("Administrator", s) for s in (ALPHA, BRAVO)}
		cls.admin_shortage = _run("Administrator", SHORTAGE, {})
		cls.has_data = bool(
			all(cls.admin_month[s]["report_summary"] and cls.admin_month[s]["result"] for s in (ALPHA, BRAVO))
			and BRAVO in _stations(cls.admin_shortage)
		)
		if not cls.has_data:
			return
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": USER,
					"first_name": "Isolation",
					"last_name": "Test",
					"enabled": 1,
					"new_password": "TestPass123!",
				}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", USER).add_roles("Station Manager")

	@classmethod
	def tearDownClass(cls) -> None:
		frappe.db.delete("User Permission", {"user": USER, "allow": "Station"})
		super().tearDownClass()

	def setUp(self) -> None:
		if not self.has_data:
			self.skipTest(f"{ALPHA} and {BRAVO} need monthly figures and a shortage on this site")

	def _assert_denied(self, result: dict) -> None:
		self.assertIn(DENIED, result.get("message") or "")
		self.assertEqual(_data_rows(result), [])
		self.assertEqual(result.get("report_summary") or [], [])

	# --- the test user itself ---------------------------------------------------------------

	def test_user_is_a_plain_station_manager(self) -> None:
		roles = set(frappe.get_roles(USER))
		self.assertIn("Station Manager", roles)
		for role in (
			"System Manager",
			"Station Accountant",
			"Forecourt Director",
			"Area Manager",
			"Forecourt Investor",
		):
			self.assertNotIn(role, roles)
		_permit(ALPHA)
		self.assertTrue(_as(USER, frappe.has_permission, "Forecourt Shift", "report"))

	# --- Monthly Station Report -------------------------------------------------------------

	def test_monthly_alpha_only(self) -> None:
		_permit(ALPHA)
		own = _monthly(USER, ALPHA)
		self.assertEqual(own["result"], self.admin_month[ALPHA]["result"], "positive control")
		self.assertEqual(own["report_summary"], self.admin_month[ALPHA]["report_summary"])
		self.assertTrue(own["report_summary"])
		self._assert_denied(_monthly(USER, BRAVO))

	def test_monthly_bravo_only(self) -> None:
		_permit(BRAVO)
		own = _monthly(USER, BRAVO)
		self.assertEqual(own["result"], self.admin_month[BRAVO]["result"], "positive control")
		self.assertEqual(own["report_summary"], self.admin_month[BRAVO]["report_summary"])
		self.assertTrue(own["report_summary"])
		self._assert_denied(_monthly(USER, ALPHA))

	def test_monthly_authorized_multi_station(self) -> None:
		_permit(ALPHA, BRAVO)
		for station in (ALPHA, BRAVO):
			result = _monthly(USER, station)
			self.assertEqual(result["result"], self.admin_month[station]["result"])
			self.assertEqual(result["report_summary"], self.admin_month[station]["report_summary"])
		self.assertNotEqual(
			self.admin_month[ALPHA]["report_summary"],
			self.admin_month[BRAVO]["report_summary"],
			"the two stations must differ for the checks above to prove anything",
		)

	def test_monthly_refuses_crafted_station_filters(self) -> None:
		_permit(ALPHA)
		for crafted in (
			[ALPHA, BRAVO],
			f"{ALPHA},{BRAVO}",
			["in", [ALPHA, BRAVO]],
			{"in": BRAVO},
		):
			with self.subTest(crafted=crafted):
				self._assert_denied(_monthly(USER, crafted))

	def test_monthly_export_matches_permission(self) -> None:
		_permit(ALPHA)
		allowed = _export(USER, MONTHLY, {"station": ALPHA, **YEAR})
		self.assertEqual(allowed, _export("Administrator", MONTHLY, {"station": ALPHA, **YEAR}))
		self.assertGreater(len(allowed.strip().splitlines()), 1, "positive control: data rows exported")
		denied = _export(USER, MONTHLY, {"station": BRAVO, **YEAR})
		admin_bravo = _export("Administrator", MONTHLY, {"station": BRAVO, **YEAR})
		self.assertGreater(len(admin_bravo.strip().splitlines()), 1)
		self.assertEqual(len(denied.strip().splitlines()), 1, "header only")
		self.assertNotEqual(denied, admin_bravo)

	# --- Shortage Recovery ------------------------------------------------------------------

	def test_shortage_alpha_only_sees_nothing_of_bravo(self) -> None:
		_permit(ALPHA)
		result = _run(USER, SHORTAGE, {})
		self.assertNotIn(BRAVO, _stations(result))
		self.assertIsNone(_total_row(result))
		self.assertTrue(all(v == 0 for v in _cards(result).values()), _cards(result))
		leak = [r["cashier"] for r in _data_rows(self.admin_shortage) if r.get("station") == BRAVO]
		dump = json.dumps(result, default=str)
		for token in [BRAVO, *leak]:
			self.assertNotIn(token, dump)

	def test_shortage_bravo_only_equals_administrator(self) -> None:
		_permit(BRAVO)
		result = _run(USER, SHORTAGE, {})
		admin_rows = [r for r in _data_rows(self.admin_shortage) if r.get("station") == BRAVO]
		self.assertTrue(admin_rows, "positive control")
		own_rows = [r for r in _data_rows(result) if r.get("station")]
		self.assertEqual(own_rows, admin_rows)
		self.assertEqual(_stations(result), {BRAVO})
		total = _total_row(result)
		self.assertIsNotNone(total)
		self.assertEqual(total["charged"], sum(r["charged"] for r in admin_rows))
		self.assertGreater(total["charged"], 0)
		self.assertEqual(_cards(result)["Total Charged"], total["charged"])

	def test_shortage_authorized_multi_station_equals_administrator(self) -> None:
		_permit(ALPHA, BRAVO)
		result = _run(USER, SHORTAGE, {})
		self.assertEqual(result["result"], self.admin_shortage["result"])
		self.assertEqual(result["report_summary"], self.admin_shortage["report_summary"])

	def test_shortage_explicit_other_station_filter_is_refused(self) -> None:
		_permit(BRAVO)
		self.assertIn(BRAVO, _stations(_run(USER, SHORTAGE, {"station": BRAVO})), "positive control")
		_permit(ALPHA)
		result = _run(USER, SHORTAGE, {"station": BRAVO})
		self._assert_denied(result)

	def test_shortage_company_wide_request_is_scoped(self) -> None:
		company = frappe.db.get_value("Station", BRAVO, "company")
		_permit(BRAVO)
		self.assertIn(BRAVO, _stations(_run(USER, SHORTAGE, {"company": company})), "positive control")
		_permit(ALPHA)
		result = _run(USER, SHORTAGE, {"company": company})
		self.assertNotIn(BRAVO, _stations(result))
		self.assertIsNone(_total_row(result))
		self.assertTrue(all(v == 0 for v in _cards(result).values()), _cards(result))

	def test_shortage_refuses_crafted_station_filters(self) -> None:
		_permit(ALPHA)
		for crafted in ([ALPHA, BRAVO], f"{ALPHA},{BRAVO}", ["in", [ALPHA, BRAVO]], {"in": BRAVO}):
			with self.subTest(crafted=crafted):
				self._assert_denied(_run(USER, SHORTAGE, {"station": crafted}))

	def test_shortage_export_matches_permission(self) -> None:
		admin_csv = _export("Administrator", SHORTAGE, {})
		self.assertIn(BRAVO, admin_csv, "positive control: administrator export holds BRAVO")
		_permit(BRAVO)
		self.assertEqual(_export(USER, SHORTAGE, {}), _export("Administrator", SHORTAGE, {"station": BRAVO}))
		_permit(ALPHA)
		restricted = _export(USER, SHORTAGE, {})
		self.assertNotIn(BRAVO, restricted)
		for cashier in {r["cashier"] for r in _data_rows(self.admin_shortage) if r.get("station") == BRAVO}:
			self.assertNotIn(cashier, restricted)
		self.assertEqual(len(restricted.strip().splitlines()), 1, "header only")
