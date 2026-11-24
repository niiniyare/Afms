"""Station scope for the Overview, Operations and Sales & Cash pages.

The scope is decided on the server from the user's Station and Station Group permissions. The
station chosen in the page is a request, never a grant: ``resolve_stations`` refuses anything the
user may not see.
"""

from __future__ import annotations

import frappe
from frappe import _

from forecourt.permissions import get_permitted_stations

ALL = "All"


def scope_stations(user: str | None = None) -> list[dict]:
	"""Active stations the user may see, oldest code first."""
	user = user or frappe.session.user
	permitted = get_permitted_stations(user)
	filters: dict = {"status": "Active"}
	if permitted is not None:
		if not permitted:
			return []
		filters["name"] = ["in", permitted]
	return frappe.get_all(
		"Station",
		filters=filters,
		fields=["name", "station_name", "company", "station_group", "dip_entry_mode"],
		order_by="name asc",
	)


def resolve_stations(station: str | None, user: str | None = None) -> list[dict]:
	"""Stations a request covers. Raises PermissionError for a station outside the user's scope."""
	scope = scope_stations(user)
	if not scope:
		frappe.throw(
			_("You have no station assigned. Ask an administrator to give you station access."),
			frappe.PermissionError,
		)
	if not station or station == ALL:
		return scope
	picked = [s for s in scope if s.name == station]
	if not picked:
		frappe.throw(_("You do not have access to station {0}.").format(station), frappe.PermissionError)
	return picked


@frappe.whitelist()
def get_scope() -> dict:
	"""What the page selector offers: the stations in scope, whether to show the picker and an All option."""
	stations = scope_stations()
	return {
		"stations": stations,
		"show_selector": len(stations) > 1,
		"allow_all": len(stations) > 1,
		"default": stations[0].name if len(stations) == 1 else ALL if stations else None,
	}
