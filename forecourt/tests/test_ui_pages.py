"""Overview, Operations and Sales & Cash page APIs, plus the Forecourt Incident record.

Station KE-NBO-SVCT (from the service-invoice fixture), shift 2026-11-25. One nozzle sells 100 L at
100 with E-cash only. These are integration tests of the server calls the Desk pages make; the pages
themselves are checked in the Desk, not here.
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

import frappe
from frappe.utils import flt, today

from forecourt.api import operations, overview, sales_cash, scope
from forecourt.forecourt_shift.service_invoice import create_service_invoice
from forecourt.tests.factories import make_station
from forecourt.tests.test_service_invoice import CODE, _ServiceFixture

OTHER = "KE-NBO-OTHR"


def _user(key: str, roles: list[str], stations: list[str] | None = None) -> str:
	email = f"ui_{key}@forecourt.example"
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": key,
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	frappe.db.delete("User Permission", {"user": email})
	for st in stations or []:
		frappe.get_doc(
			{"doctype": "User Permission", "user": email, "allow": "Station", "for_value": st}
		).insert(ignore_permissions=True)
	frappe.clear_cache(user=email)
	return email


def _as(user: str, fn, *args, **kwargs):
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		return fn(*args, **kwargs)
	finally:
		frappe.set_user(previous)


class _PageFixture(_ServiceFixture):
	@classmethod
	def setUpClass(cls) -> None:
		super().setUpClass()
		cls.other = make_station(code=OTHER, company=cls.company)

	def _meter_row(self) -> str:
		return frappe.get_doc("Forecourt Shift", self.shift.name).meter_readings[0].name


class TestScope(_PageFixture):
	def test_one_station_user_gets_no_selector_and_no_all(self) -> None:
		user = _user("one", ["Station Manager"], [CODE])
		info = _as(user, scope.get_scope)
		self.assertEqual([s.name for s in info["stations"]], [CODE])
		self.assertFalse(info["show_selector"])
		self.assertFalse(info["allow_all"])
		self.assertEqual(info["default"], CODE)

	def test_two_station_user_gets_selector_and_all(self) -> None:
		user = _user("two", ["Station Manager"], [CODE, OTHER])
		info = _as(user, scope.get_scope)
		self.assertTrue(info["show_selector"])
		self.assertTrue(info["allow_all"])
		self.assertEqual(info["default"], "All")

	def test_a_station_outside_the_scope_is_refused_on_the_server(self) -> None:
		user = _user("outside", ["Station Manager"], [CODE])
		for call in (
			lambda: overview.get_overview(OTHER),
			lambda: operations.get_operations(OTHER),
			lambda: sales_cash.get_sales_cash(OTHER),
		):
			with self.assertRaises(frappe.PermissionError):
				_as(user, call)

	def test_all_means_only_the_stations_in_scope(self) -> None:
		user = _user("allscope", ["Station Manager"], [CODE])
		data = _as(user, overview.get_overview, "All")
		self.assertEqual(data["stations"], [CODE])

	def test_a_user_with_a_shift_of_another_station_cannot_open_it(self) -> None:
		user = _user("shiftguard", ["Station Manager"], [OTHER])
		with self.assertRaises(frappe.PermissionError):
			_as(user, operations.get_operations, OTHER, self.shift.name)


class TestOverview(_PageFixture):
	def test_period_ranges(self) -> None:
		self.assertEqual(overview.period_range("Today"), (today(), today()))
		start, end = overview.period_range("This month")
		self.assertTrue(start.endswith("-01"))
		self.assertEqual(end, today())
		self.assertEqual(
			overview.period_range("Custom", "2026-11-01", "2026-11-05"), ("2026-11-01", "2026-11-05")
		)
		with self.assertRaises(frappe.ValidationError):
			overview.period_range("Custom", "2026-11-05", "2026-11-01")
		with self.assertRaises(frappe.ValidationError):
			overview.period_range("Custom")

	def test_money_is_grouped_per_company(self) -> None:
		data = overview.get_overview(CODE)
		self.assertEqual(len(data["companies"]), 1)
		company = data["companies"][0]
		self.assertEqual(company["company"], self.company)
		self.assertEqual(company["stations"], [CODE])
		for key in ("sales", "expenses"):
			self.assertIn("route", company["kpis"][key]["link"])
		self.assertIn("available_total", company["balances"])
		self.assertIn("unsettled_total", company["balances"])
		self.assertEqual(set(company["obligations"]), {"receivable", "payable"})

	def test_current_shift_shows_progress_from_real_requirements(self) -> None:
		card = overview.get_overview(CODE)["shifts"][0]["shift"]
		self.assertEqual(card["name"], self.shift.name)
		self.assertEqual(card["progress"]["total"], card["progress"]["done"] + len(card["missing"]))
		self.assertTrue(any("Reconcile" in m for m in card["missing"]))

	def test_station_without_open_shift_returns_no_shift(self) -> None:
		rows = overview.get_overview("All")["shifts"]
		other = (
			next(r for r in rows if r["station"] == OTHER)
			if any(r["station"] == OTHER for r in rows)
			else None
		)
		if other:
			self.assertIsNone(other["shift"])

	def _late_alert(self, now_utc: datetime, shift_end: str, status: str = "Open") -> bool:
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"shift_end": shift_end, "status": status})
		real = overview.station_local_now
		with patch.object(overview, "station_local_now", lambda tz: real(tz, now_utc)):
			alerts = overview.get_overview(CODE)["alerts"]
		return any(a["key"] == "late_shifts" for a in alerts)

	def test_late_shift_alert_uses_the_station_time_zone(self) -> None:
		self.assertEqual(frappe.db.get_value("Station", CODE, "timezone"), "Africa/Nairobi")
		now = datetime(2026, 12, 1, 20, 50, tzinfo=UTC)  # 23:50 in Nairobi, 02:20 next day in Kolkata
		self.assertTrue(self._late_alert(now, "2026-12-01 23:30:00"))
		self.assertFalse(self._late_alert(now, "2026-12-01 23:55:00"))

	def test_late_shift_alert_at_station_midnight(self) -> None:
		now = datetime(2026, 12, 1, 21, 0, tzinfo=UTC)  # 00:00:00 on 2 December in Nairobi
		self.assertTrue(self._late_alert(now, "2026-12-01 23:59:59"))
		self.assertFalse(self._late_alert(now, "2026-12-02 00:00:00"))
		self.assertFalse(self._late_alert(now, "2026-12-02 00:00:01"))

	def test_late_shift_alert_keeps_its_other_criteria(self) -> None:
		now = datetime(2026, 12, 1, 21, 0, tzinfo=UTC)
		self.assertTrue(self._late_alert(now, "2026-12-01 08:00:00"))
		self.assertFalse(self._late_alert(now, "2026-12-01 08:00:00", status="Abandoned"))
		self.assertFalse(self._late_alert(now, "2026-12-01 08:00:00", status="Closed"))
		frappe.db.set_value("Forecourt Shift", self.shift.name, "docstatus", 1)
		self.assertFalse(self._late_alert(now, "2026-12-01 08:00:00"))

	def test_genuine_open_shift_is_still_surfaced_as_open(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"shift_end": "2026-12-01 23:55:00"})
		now = datetime(2026, 12, 1, 20, 50, tzinfo=UTC)
		real = overview.station_local_now
		with patch.object(overview, "station_local_now", lambda tz: real(tz, now)):
			keys = {a["key"] for a in overview.get_overview(CODE)["alerts"]}
		self.assertIn("open_shifts", keys)
		self.assertNotIn("late_shifts", keys)

	def test_unknown_station_time_zone_falls_back_to_system_time(self) -> None:
		frappe.db.set_value("Station", CODE, "timezone", "Mars/Olympus")
		frappe.db.set_value("Forecourt Shift", self.shift.name, "shift_end", "2026-12-01 08:00:00")
		with patch("frappe.utils.now_datetime", return_value=datetime(2026, 12, 1, 12, 0)):
			alerts = overview.get_overview(CODE)["alerts"]
		self.assertTrue(any(a["key"] == "late_shifts" for a in alerts))

	def test_fuel_loss_keeps_shortage_and_gain_separate_without_money(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"docstatus": 1, "shift_date": today()})
		dips = frappe.get_all("Shift Tank Dip", filters={"parent": self.shift.name}, pluck="name")
		self.assertTrue(dips)
		frappe.db.set_value("Shift Tank Dip", dips[0], "variance_l", -12.5)
		loss = overview._fuel_loss([CODE])
		product = next(p for p in loss["products"] if p["item"] == self.pms.name)
		self.assertEqual((product["shortage_l"], product["gain_l"]), (12.5, 0))
		self.assertEqual(set(product), {"item", "item_name", "shortage_l", "gain_l"})
		frappe.db.set_value("Shift Tank Dip", dips[0], "variance_l", 4)
		product = next(p for p in overview._fuel_loss([CODE])["products"] if p["item"] == self.pms.name)
		self.assertEqual((product["shortage_l"], product["gain_l"]), (0, 4))
		self.assertEqual(loss["link"]["route"], ["query-report", "Wetstock Variance"])


class TestOperations(_PageFixture):
	def test_meter_rows_carry_location_cashier_tank_and_totals(self) -> None:
		data = operations.get_operations(CODE, self.shift.name)
		meters = data["meters"]
		self.assertEqual(len(meters["rows"]), 1)
		row = meters["rows"][0]
		self.assertEqual(row["cashier"], self.cashier)
		self.assertTrue(row["tank_name"])
		self.assertIn("P01", row["location"])
		self.assertEqual(row["elec_cash"], {"opening": 10000.0, "closing": 20000.0, "rollover": 0})
		self.assertIsNone(row["elec_meter"])
		self.assertIsNone(row["man_meter"])
		self.assertEqual(meters["show"], {"elec_cash": True, "elec_meter": False, "man_meter": False})
		self.assertEqual(row["sales_qty_l"], 100.0)
		self.assertEqual(row["amount"], 10000.0)
		self.assertEqual(meters["totals"]["net_volume_l"], 100.0)
		self.assertEqual(meters["totals"]["amount"], 10000.0)

	def test_raw_readings_stay_separate_from_calculated_values(self) -> None:
		row = operations.get_operations(CODE, self.shift.name)["meters"]["rows"][0]
		self.assertEqual(row["elec_cash"]["closing"], 20000.0)
		self.assertNotEqual(row["elec_cash"]["closing"], row["amount"])

	def test_entering_a_closing_reading_uses_the_shift_save_and_recalculates(self) -> None:
		result = operations.save_meter_reading(
			self.shift.name, self._meter_row(), {"closing_elec_cash": 20500}
		)
		row = result["section"]["rows"][0]
		self.assertEqual(row["elec_cash"]["closing"], 20500.0)
		self.assertEqual(row["sales_qty_l"], 105.0)
		self.assertEqual(result["section"]["totals"]["amount"], 10500.0)

	def test_rtt_litres_reduce_sales_quantity(self) -> None:
		result = operations.save_meter_reading(self.shift.name, self._meter_row(), {"test_volume_l": 5})
		row = result["section"]["rows"][0]
		self.assertEqual((row["rtt_l"], row["sales_qty_l"]), (5.0, 95.0))

	def test_opening_readings_cannot_be_entered_from_the_page(self) -> None:
		with self.assertRaises(frappe.ValidationError):
			operations.save_meter_reading(self.shift.name, self._meter_row(), {"opening_elec_cash": 1})

	def test_unknown_row_is_refused(self) -> None:
		with self.assertRaises(frappe.ValidationError):
			operations.save_meter_reading(self.shift.name, "nope", {"closing_elec_cash": 1})

	def test_closed_shift_cannot_be_entered(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Closed")
		with self.assertRaises(frappe.ValidationError):
			operations.save_meter_reading(self.shift.name, self._meter_row(), {"closing_elec_cash": 20100})
		self.assertFalse(operations.get_operations(CODE, self.shift.name)["shift"]["editable"])

	def test_opening_source_reports_without_rewriting(self) -> None:
		before = frappe.get_doc("Forecourt Shift", self.shift.name).meter_readings[0].opening_elec_cash
		info = operations.get_opening_source(self.shift.name)
		self.assertTrue(info["all_match"])
		self.assertEqual(info["rows"][0]["differences"], [])
		after = frappe.get_doc("Forecourt Shift", self.shift.name).meter_readings[0].opening_elec_cash
		self.assertEqual(before, after)

	def test_dip_section_shows_only_the_fields_of_the_entry_mode(self) -> None:
		dips = operations.get_operations(CODE, self.shift.name)["dips"]["rows"]
		self.assertTrue(dips)
		for d in dips:
			if d["by_chart"]:
				self.assertIsNotNone(d["dip_mm"])
			else:
				self.assertIsNone(d["dip_mm"])
				self.assertIsNone(d["water_mm"])

	def test_closing_dip_keeps_the_original_reading_and_feeds_reconciliation(self) -> None:
		dip = operations.get_operations(CODE, self.shift.name)["dips"]["rows"][0]
		values = {"dip_l": 7900} if not dip["by_chart"] else {"dip_mm": 1000}
		result = operations.save_shift_dip(self.shift.name, dip["row"], values)
		saved = result["section"]["rows"][0]
		self.assertGreater(saved["dip_l"], 0)
		rec = operations.get_operations(CODE, self.shift.name)["reconciliation"]["rows"][0]
		self.assertIsNotNone(rec["actual_dip_l"])
		self.assertIsNotNone(rec["variance_l"])

	def test_reconciliation_is_separate_and_read_only(self) -> None:
		data = operations.get_operations(CODE, self.shift.name)
		self.assertIn("dips", data)
		self.assertIn("reconciliation", data)
		rec = data["reconciliation"]["rows"][0]
		for key in (
			"opening_l",
			"received_l",
			"meter_sales_l",
			"own_use_l",
			"expected_l",
			"tolerance_l",
			"status",
		):
			self.assertIn(key, rec)
		self.assertEqual(rec["expected_l"], 7900)
		self.assertEqual(rec["variance_l"], 100)
		self.assertEqual(rec["status"], "Needs reason")
		self.assertEqual(rec["link"]["route"], ["query-report", "Wetstock Variance"])
		self.assertEqual(rec["link"]["options"]["tank"], rec["tank"])
		stock_entries = frappe.db.count("Stock Entry", {"fms_forecourt_shift": self.shift.name})
		operations.get_operations(CODE, self.shift.name)
		self.assertEqual(
			frappe.db.count("Stock Entry", {"fms_forecourt_shift": self.shift.name}), stock_entries
		)

	def test_dip_entry_never_creates_stock_or_accounting_documents(self) -> None:
		dip = operations.get_operations(CODE, self.shift.name)["dips"]["rows"][0]
		counts = {dt: frappe.db.count(dt) for dt in ("Stock Reconciliation", "Journal Entry", "GL Entry")}
		operations.save_shift_dip(
			self.shift.name, dip["row"], {"dip_l": 7900} if not dip["by_chart"] else {"dip_mm": 1000}
		)
		self.assertEqual(counts, {dt: frappe.db.count(dt) for dt in counts})

	def test_own_use_deliveries_expenses_and_incidents_are_listed_from_existing_documents(self) -> None:
		data = operations.get_operations(CODE, self.shift.name)
		self.assertEqual(data["own_use"], [])
		self.assertEqual(data["deliveries"], [])
		self.assertEqual(data["expenses"]["rows"], [])
		self.assertEqual(data["expenses"]["link"]["route"], ["query-report", "Station Expense Register"])
		frappe.get_doc(
			{
				"doctype": "Forecourt Incident",
				"station": CODE,
				"shift": self.shift.name,
				"incident_time": f"{self.shift.shift_date} 10:00:00",
				"category": "Safety",
				"severity": "Low",
				"description": "Spill near pump 1",
			}
		).insert(ignore_permissions=True)
		incidents = operations.get_operations(CODE, self.shift.name)["incidents"]
		self.assertEqual([i.category for i in incidents], ["Safety"])

	def test_operations_includes_cashier_list_for_expense_dialog(self) -> None:
		data = operations.get_operations(CODE, self.shift.name)
		self.assertIn("cashiers", data)
		self.assertTrue(any(c["cashier"] == self.cashier for c in data["cashiers"]))

	def test_stations_with_several_in_scope_must_pick_one(self) -> None:
		user = _user("pick", ["Station Manager"], [CODE, OTHER])
		self.assertTrue(_as(user, operations.get_operations)["needs_station"])


class TestSalesCash(_PageFixture):
	def test_summary_separates_fuel_services_and_credit(self) -> None:
		summary = sales_cash.get_sales_cash(CODE, self.shift.name)["summary"]
		self.assertEqual((summary["fuel"], summary["services"], summary["credit"]), (10000.0, 0.0, 0.0))
		self.assertEqual(summary["total"], 10000.0)
		self.assertNotIn("pitstop", " ".join(summary).lower())

	def test_service_invoice_appears_and_the_total_includes_it_once(self) -> None:
		create_service_invoice(self.shift.name, self.cashier, self._wash())
		frappe.get_doc("Forecourt Shift", self.shift.name).save()
		data = sales_cash.get_sales_cash(CODE, self.shift.name)
		self.assertEqual(len(data["service_invoices"]["rows"]), 1)
		self.assertEqual(data["service_invoices"]["total"], 1000.0)
		self.assertEqual(data["summary"]["services"], 1000.0)
		self.assertEqual(data["summary"]["total"], 11000.0)
		cashier = data["cashiers"][0]
		self.assertEqual(cashier["expected"], 11000.0)
		self.assertEqual(cashier["services"], 1000.0)
		self.assertEqual(cashier["cash_counted"], 11000.0)
		self.assertEqual(cashier["difference"], 0.0)

	def test_cashier_reconciliation_carries_the_required_columns(self) -> None:
		cashier = sales_cash.get_sales_cash(CODE, self.shift.name)["cashiers"][0]
		for key in (
			"expected",
			"cash_counted",
			"count_submitted",
			"float_amount",
			"mobile",
			"card",
			"credit_slips",
			"receipts",
			"drops",
			"authorised_payments",
			"difference",
			"resolved",
			"resolutions",
		):
			self.assertIn(key, cashier)

	def test_count_submitted_flag_distinguishes_absent_from_zero(self) -> None:
		"""E2: count_submitted=False before any entry; True after save (even with amount=0).

		Uses _blank_draft (a fresh shift with no cash_counts) so the fixture's
		pre-loaded count row on self.shift does not interfere.
		"""
		blank = self._blank_draft()
		# A new shift with no cashiers has no cashier rows yet; add the cashier via a collection.
		# Simpler: add a cashier row directly then check count_submitted.
		doc = frappe.get_doc("Forecourt Shift", blank)
		doc.append("cashiers", {"cashier": self.cashier, "float_amount": 0})
		doc.flags.ignore_permissions = True
		doc.save()
		cashier_before = next(
			c for c in sales_cash.get_sales_cash(CODE, blank)["cashiers"] if c["cashier"] == self.cashier
		)
		self.assertFalse(cashier_before["count_submitted"])
		sales_cash.save_cash_count(blank, self.cashier, 0)
		cashier_after = next(
			c for c in sales_cash.get_sales_cash(CODE, blank)["cashiers"] if c["cashier"] == self.cashier
		)
		self.assertTrue(cashier_after["count_submitted"])
		self.assertEqual(cashier_after["cash_counted"], 0.0)

	def test_service_form_offers_service_items_only(self) -> None:
		form = sales_cash.get_service_form(self.shift.name)
		codes = {i.name for i in form["items"]}
		self.assertIn(self.service.name, codes)
		self.assertNotIn(self.pms.name, codes)
		self.assertEqual([c["value"] for c in form["cashiers"]], [self.cashier])
		self.assertTrue(form["can_create"])

	def _blank_draft(self, day: str = "2026-11-22") -> str:
		"""A second draft at the station; only one draft may be open, so the fixture shift is posted first."""
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"docstatus": 1, "status": "Closed"})
		template = frappe.db.get_value("Forecourt Shift Template", {"station": CODE}, "name")
		doc = frappe.get_doc(
			{
				"doctype": "Forecourt Shift",
				"station": CODE,
				"company": self.company,
				"shift_template": template,
				"shift_date": day,
				"shift_start": f"{day} 06:00:00",
				"shift_end": f"{day} 18:00:00",
			}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		return doc.name

	def test_a_draft_shift_is_selectable_and_marked_provisional(self) -> None:
		data = sales_cash.get_sales_cash(CODE, self.shift.name)
		shift = data["shift"]
		self.assertEqual((shift["docstatus"], shift["state"], shift["posted"]), (0, "Draft", False))
		self.assertTrue(shift["provisional"])
		self.assertTrue(data["summary"]["provisional"])
		entry = next(s for s in data["shifts"] if s["name"] == self.shift.name)
		self.assertEqual(entry["state"], "Draft")
		self.assertIn("Draft", entry["label"])
		self.assertIn(entry["status"], entry["label"])

	def test_a_submitted_shift_is_posted_and_not_provisional(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"docstatus": 1, "status": "Closed"})
		data = sales_cash.get_sales_cash(CODE, self.shift.name)
		shift = data["shift"]
		self.assertEqual((shift["state"], shift["posted"], shift["provisional"]), ("Posted", True, False))
		self.assertFalse(data["summary"]["provisional"])
		self.assertFalse(shift["incomplete"])
		self.assertEqual(shift["missing"], [])
		entry = next(s for s in data["shifts"] if s["name"] == self.shift.name)
		self.assertIn("Posted", entry["label"])
		self.assertNotIn("Draft", entry["label"])

	def test_a_cancelled_shift_is_never_shown_as_posted(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, {"docstatus": 2})
		shift = sales_cash.get_sales_cash(CODE, self.shift.name)["shift"]
		self.assertEqual((shift["state"], shift["posted"], shift["provisional"]), ("Cancelled", False, False))

	def test_draft_and_submitted_shifts_are_both_in_the_selector(self) -> None:
		blank = self._blank_draft()
		states = {s["name"]: s["state"] for s in sales_cash.get_sales_cash(CODE)["shifts"]}
		self.assertEqual((states[self.shift.name], states[blank]), ("Posted", "Draft"))

	def test_an_incomplete_draft_lists_what_is_still_to_enter(self) -> None:
		frappe.db.set_value("Shift Meter Reading", {"parent": self.shift.name}, "closing_elec_cash", 0)
		shift = sales_cash.get_sales_cash(CODE, self.shift.name)["shift"]
		self.assertTrue(shift["incomplete"])
		self.assertGreater(shift["missing_count"], 0)
		self.assertTrue(shift["missing"])

	def test_an_empty_draft_loads_with_zero_figures_and_no_error(self) -> None:
		blank = self._blank_draft()
		data = sales_cash.get_sales_cash(CODE, blank)
		self.assertEqual(data["shift"]["state"], "Draft")
		self.assertTrue(data["summary"]["provisional"])
		self.assertEqual(
			(data["summary"]["fuel"], data["summary"]["items"], data["summary"]["services"]), (0, 0, 0)
		)
		self.assertEqual(data["cashiers"], [])
		self.assertEqual(data["service_invoices"]["rows"], [])

	def test_a_chosen_shift_outside_the_recent_list_is_still_selectable(self) -> None:
		newer = self._blank_draft("2026-11-23")
		with patch.object(sales_cash, "SHIFT_LIST_LIMIT", 1):
			data = sales_cash.get_sales_cash(CODE, self.shift.name)
		names = [s["name"] for s in data["shifts"]]
		self.assertEqual(names, [newer, self.shift.name])
		self.assertEqual(data["shift"]["name"], self.shift.name)

	def test_station_scope_and_permissions_still_apply_to_drafts(self) -> None:
		inside = _user("sc_in", ["Station Manager"], [CODE])
		data = _as(inside, sales_cash.get_sales_cash, CODE, self.shift.name)
		self.assertEqual(data["shift"]["state"], "Draft")
		outside = _user("sc_out", ["Station Manager"], [OTHER])
		with self.assertRaises(frappe.PermissionError):
			_as(outside, sales_cash.get_sales_cash, CODE, self.shift.name)
		with self.assertRaises(frappe.PermissionError):
			_as(outside, sales_cash.get_sales_cash, OTHER, self.shift.name)

	def test_closed_shift_cannot_take_a_service_invoice_from_the_page(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Closed")
		self.assertFalse(sales_cash.get_service_form(self.shift.name)["can_create"])

	def test_add_collection_appends_a_row_and_recalculates_cashier(self) -> None:
		result = sales_cash.add_collection(
			self.shift.name,
			{
				"collection_type": "Mobile Money",
				"cashier": self.cashier,
				"reference": "MM-TEST-001",
				"amount": 500,
			},
		)
		self.assertTrue(result["saved"])
		# collection row appears in the returned list
		refs = [c["reference"] for c in result["collections"]["rows"]]
		self.assertIn("MM-TEST-001", refs)
		# cashier row is refreshed: mobile money increases accounted
		cashier = next(c for c in result["cashiers"] if c["cashier"] == self.cashier)
		self.assertEqual(cashier["mobile"], 500.0)

	def test_add_collection_refuses_invalid_type(self) -> None:
		with self.assertRaises(frappe.ValidationError):
			sales_cash.add_collection(self.shift.name, {"collection_type": "Cheque", "amount": 100})

	def test_add_collection_refused_on_closed_shift(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Closed")
		with self.assertRaises(frappe.ValidationError):
			sales_cash.add_collection(
				self.shift.name, {"collection_type": "Card", "cashier": self.cashier, "amount": 200}
			)

	def test_save_cash_count_sets_counted_cash_and_computes_difference(self) -> None:
		result = sales_cash.save_cash_count(self.shift.name, self.cashier, 9000)
		cashier = next(c for c in result["cashiers"] if c["cashier"] == self.cashier)
		self.assertEqual(cashier["cash_counted"], 9000.0)
		# expected is 10000 (100 L x 100), so difference = 9000 - 10000 = -1000
		self.assertEqual(cashier["difference"], -1000.0)
		self.assertFalse(cashier["resolved"])

	def test_save_cash_count_replaces_a_prior_entry(self) -> None:
		sales_cash.save_cash_count(self.shift.name, self.cashier, 9500)
		result = sales_cash.save_cash_count(self.shift.name, self.cashier, 10000)
		cashier = next(c for c in result["cashiers"] if c["cashier"] == self.cashier)
		self.assertEqual(cashier["cash_counted"], 10000.0)
		self.assertEqual(cashier["difference"], 0.0)

	def test_save_cash_count_refused_on_closed_shift(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Closed")
		with self.assertRaises(frappe.ValidationError):
			sales_cash.save_cash_count(self.shift.name, self.cashier, 10000)

	def test_save_cash_count_refused_for_unknown_cashier(self) -> None:
		with self.assertRaises(frappe.ValidationError):
			sales_cash.save_cash_count(self.shift.name, "NOBODY", 10000)

	def test_add_resolution_clears_the_difference(self) -> None:
		sales_cash.save_cash_count(self.shift.name, self.cashier, 9000)
		result = sales_cash.add_resolution(
			self.shift.name,
			{
				"resolution_for": "Cashier",
				"cashier": self.cashier,
				"action": "Write off",
				"amount": 1000,
				"reason": "Counting error",
			},
		)
		cashier = next(c for c in result["cashiers"] if c["cashier"] == self.cashier)
		self.assertEqual(cashier["difference"], -1000.0)
		self.assertTrue(cashier["resolved"])
		self.assertEqual(cashier["resolutions"][0]["action"], "Write off")

	def test_add_resolution_refused_on_closed_shift(self) -> None:
		frappe.db.set_value("Forecourt Shift", self.shift.name, "status", "Closed")
		with self.assertRaises(frappe.ValidationError):
			sales_cash.add_resolution(
				self.shift.name,
				{"cashier": self.cashier, "action": "Write off", "amount": 500, "reason": "Counting error"},
			)

	def test_add_collection_refuses_cashier_not_on_shift(self) -> None:
		"""D-2: unknown cashier must be rejected; shift must not be mutated."""
		doc_before = frappe.get_doc("Forecourt Shift", self.shift.name)
		cashier_names_before = [c.cashier for c in doc_before.cashiers]
		with self.assertRaises(frappe.ValidationError):
			sales_cash.add_collection(
				self.shift.name,
				{"collection_type": "Mobile Money", "cashier": "EMP-GHOST-001", "amount": 500},
			)
		doc_after = frappe.get_doc("Forecourt Shift", self.shift.name)
		self.assertEqual([c.cashier for c in doc_after.cashiers], cashier_names_before)

	def test_save_cash_count_zero_records_a_submitted_count(self) -> None:
		"""D-5: explicitly entered 0.00 must be persisted as a count row, not silently dropped."""
		sales_cash.save_cash_count(self.shift.name, self.cashier, 0)
		doc = frappe.get_doc("Forecourt Shift", self.shift.name)
		rows = [r for r in doc.cash_counts if r.cashier == self.cashier]
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].amount, 0.0)

	def test_save_cash_count_raises_when_company_has_no_configured_currency(self) -> None:
		"""D-3: missing company currency must raise a clear config error, not fall back to USD."""
		real = frappe.get_cached_value
		with (
			patch(
				"frappe.get_cached_value",
				side_effect=lambda dt, name, fld: (
					None if dt == "Company" and fld == "default_currency" else real(dt, name, fld)
				),
			),
			patch("frappe.db.get_default", return_value=None),
		):
			with self.assertRaises(frappe.ValidationError):
				sales_cash.save_cash_count(self.shift.name, self.cashier, 100)


class TestForecourtIncident(_PageFixture):
	def _incident(self, **kw) -> frappe.Document:
		doc = {
			"doctype": "Forecourt Incident",
			"station": CODE,
			"incident_time": f"{DAY_TIME}",
			"category": "Equipment Failure",
			"severity": "Medium",
			"description": "Dispenser display fault",
			**kw,
		}
		return frappe.get_doc(doc)

	def test_shift_must_belong_to_the_same_station(self) -> None:
		other_shift = None
		with self.assertRaises(frappe.ValidationError):
			self._incident(shift=self.shift.name, station=OTHER).insert(ignore_permissions=True)
		self.assertIsNone(other_shift)

	def test_resolved_needs_a_resolution(self) -> None:
		with self.assertRaises(frappe.ValidationError):
			self._incident(status="Resolved").insert(ignore_permissions=True)
		self.assertEqual(
			self._incident(status="Resolved", resolution="Display replaced")
			.insert(ignore_permissions=True)
			.status,
			"Resolved",
		)

	def test_station_manager_sees_only_incidents_of_their_station(self) -> None:
		self._incident().insert(ignore_permissions=True)
		self._incident(station=OTHER).insert(ignore_permissions=True)
		user = _user("inc", ["Station Manager"], [CODE])
		names = _as(
			user, lambda: [i.station for i in frappe.get_list("Forecourt Incident", fields=["station"])]
		)
		self.assertTrue(names)
		self.assertEqual(set(names), {CODE})

	def test_incident_posts_nothing(self) -> None:
		counts = {dt: frappe.db.count(dt) for dt in ("GL Entry", "Stock Ledger Entry", "Journal Entry")}
		self._incident().insert(ignore_permissions=True)
		self.assertEqual(counts, {dt: frappe.db.count(dt) for dt in counts})


DAY_TIME = "2026-11-25 10:00:00"
