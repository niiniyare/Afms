"""Role-based permission checks run as real, non-Administrator users.

Covers draft abandonment authority and station-level data restriction for
Station Manager, Forecourt Accountant, Forecourt Administrator and Forecourt Director.
Every assertion runs under frappe.set_user(<role user>); Administrator is never the actor.
"""

from __future__ import annotations

import frappe

from forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift import abandon_draft
from forecourt.tests.factories import make_station
from forecourt.tests.test_opening_balances import _Base

_REASON = "Created by mistake, never used"


class TestRolePermissions(_Base):
	CODE = "KE-RP-AAA"

	def _user(self, key: str, roles: list[str], stations: list[str] | None = None) -> str:
		email = f"rp_{key}@forecourt.example"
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

	def _as(self, user: str, fn, *args, **kwargs):
		prev = frappe.session.user
		frappe.set_user(user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user(prev)

	def _other_station(self) -> str:
		return make_station(code="KE-RP-BBB", company=self.company).name

	# ---- draft abandonment ------------------------------------------------

	def test_station_manager_of_station_can_abandon(self) -> None:
		draft = self.new_shift("2026-11-01")
		user = self._user("sm", ["Station Manager"], [self.station.name])
		out = self._as(user, abandon_draft, draft.name, _REASON)
		self.assertEqual(frappe.db.get_value("Forecourt Shift", draft.name, "status"), "Abandoned")
		self.assertTrue(out)

	def test_station_manager_of_other_station_cannot_abandon(self) -> None:
		draft = self.new_shift("2026-11-01")
		user = self._user("sm_other", ["Station Manager"], [self._other_station()])
		with self.assertRaises(frappe.PermissionError):
			self._as(user, abandon_draft, draft.name, _REASON)
		self.assertNotEqual(frappe.db.get_value("Forecourt Shift", draft.name, "status"), "Abandoned")

	def test_accountant_cannot_abandon(self) -> None:
		draft = self.new_shift("2026-11-01")
		for key, role in (("acct", "Forecourt Accountant"), ("sacct", "Station Accountant")):
			user = self._user(key, [role], [self.station.name])
			with self.assertRaises(frappe.PermissionError, msg=role) as ctx:
				self._as(user, abandon_draft, draft.name, _REASON)
			self.assertIn("FMS-S122", str(ctx.exception))
		self.assertNotEqual(frappe.db.get_value("Forecourt Shift", draft.name, "status"), "Abandoned")

	def test_administrator_and_director_roles_can_abandon(self) -> None:
		for key, role in (("adm", "Forecourt Administrator"), ("dir", "Forecourt Director")):
			draft = self.new_shift("2026-11-01")
			user = self._user(key, [role])
			self._as(user, abandon_draft, draft.name, _REASON)
			self.assertEqual(frappe.db.get_value("Forecourt Shift", draft.name, "status"), "Abandoned", role)

	# ---- station-level data restriction ------------------------------------

	def _ledger_rows(self, station_b: str) -> None:
		for station in (self.station.name, station_b):
			frappe.get_doc(
				{
					"doctype": "Nozzle Ledger Entry",
					"company": self.company,
					"station": station,
					"posting_date": "2026-11-01",
					"nozzle": self.n1.name,
				}
			).insert(ignore_permissions=True)

	def test_restricted_station_user_sees_only_own_station(self) -> None:
		from forecourt.wetstock.report.meter_movement.meter_movement import _data

		station_b = self._other_station()
		self._ledger_rows(station_b)
		filters = {"from_date": "2026-11-01", "to_date": "2026-11-30"}
		for key, role in (
			("sm_r", "Station Manager"),
			("acct_r", "Forecourt Accountant"),
		):
			user = self._user(key, [role, "Report Manager"], [self.station.name])
			rows = self._as(user, _data, dict(filters))
			stations = {r.station for r in rows}
			self.assertEqual(stations, {self.station.name}, role)
			self.assertEqual(self._as(user, _data, {**filters, "station": station_b}), [], role)

	def test_unrestricted_roles_see_every_station(self) -> None:
		from forecourt.wetstock.report.meter_movement.meter_movement import _data

		station_b = self._other_station()
		self._ledger_rows(station_b)
		filters = {"from_date": "2026-11-01", "to_date": "2026-11-30"}
		for key, role in (("adm_r", "Forecourt Administrator"), ("dir_r", "Forecourt Director")):
			user = self._user(key, [role, "Report Manager"])
			stations = {r.station for r in self._as(user, _data, dict(filters))}
			self.assertLessEqual({self.station.name, station_b}, stations, role)

	def test_restricted_manager_cannot_read_other_station_shift(self) -> None:
		other = self._other_station()
		own = self.new_shift("2026-11-01")
		user = self._user("sm_list", ["Station Manager"], [other])
		visible = self._as(user, frappe.get_list, "Forecourt Shift", pluck="name")
		self.assertNotIn(own.name, visible)
		for ptype in ("read", "write"):
			self.assertFalse(self._as(user, frappe.has_permission, "Forecourt Shift", ptype, own), ptype)
		own_user = self._user("sm_own", ["Station Manager"], [self.station.name])
		for ptype in ("read", "write"):
			self.assertTrue(self._as(own_user, frappe.has_permission, "Forecourt Shift", ptype, own), ptype)
