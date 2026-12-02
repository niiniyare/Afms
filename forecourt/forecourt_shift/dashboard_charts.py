"""Custom Dashboard Chart sources (catalogue 13.3)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import nowdate

from forecourt.permissions import get_permitted_stations


@frappe.whitelist()
def sales_by_hour_today(filters: dict | None = None) -> dict:
	"""
	Bar chart: fuel + non-fuel sales amount bucketed by hour of day, today only.
	Respects User Permissions on Station.
	"""
	filters = filters or {}
	today = nowdate()

	stations = get_permitted_stations(frappe.session.user)
	station_cond = ""
	bind: list = [today]

	if stations is not None:
		if not stations:
			return _empty_chart()
		placeholders = ", ".join(["%s"] * len(stations))
		station_cond = f"AND station IN ({placeholders})"
		bind.extend(stations)

	# f-string injects only %s placeholders; actual station values are in bind.
	sql = f"""  # nosec B608
        SELECT
            HOUR(FROM_UNIXTIME(UNIX_TIMESTAMP(posting_date))) AS hr,
            SUM(amount) AS total
        FROM `tabSales Ledger Entry`
        WHERE posting_date = %s
          AND is_cancelled = 0
          AND (superseded_by IS NULL OR superseded_by = '')
          {station_cond}
        GROUP BY hr
        ORDER BY hr
        """  # nosec B608
	rows = frappe.db.sql(sql, bind, as_dict=True)

	hour_map = {r.hr: r.total for r in rows}
	labels = [f"{h:02d}:00" for h in range(24)]
	values = [float(hour_map.get(h, 0)) for h in range(24)]

	return {
		"labels": labels,
		"datasets": [{"name": _("Sales"), "values": values}],
	}


def _empty_chart() -> dict:
	labels = [f"{h:02d}:00" for h in range(24)]
	return {"labels": labels, "datasets": [{"name": _("Sales"), "values": [0] * 24}]}
