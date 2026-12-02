"""Whitelisted methods for the two per-user Number Cards (FMS-U, catalogue 13.2)."""

from __future__ import annotations

import frappe
from frappe.utils import flt, nowdate


@frappe.whitelist()
def get_my_open_shift_count() -> dict:
	"""
	Count open shifts where the current user's linked Employee appears in
	Shift Cashier.  Returns 0 when the user has no Employee record.
	"""
	employee = _current_employee()
	if not employee:
		return {"value": 0, "fieldtype": "Int"}

	count = frappe.db.sql(
		"""
        SELECT COUNT(DISTINCT `tabForecourt Shift`.`name`)
        FROM `tabForecourt Shift`
        INNER JOIN `tabShift Cashier`
            ON `tabShift Cashier`.`parent` = `tabForecourt Shift`.`name`
        WHERE `tabForecourt Shift`.`docstatus` = 0
          AND `tabForecourt Shift`.`status` != 'Abandoned'
          AND `tabShift Cashier`.`cashier` = %s
        """,
		(employee,),
	)[0][0]

	return {
		"value": int(count),
		"fieldtype": "Int",
		"route": ["List", "Forecourt Shift", {"docstatus": 0, "status": ["!=", "Abandoned"]}],
	}


@frappe.whitelist()
def get_my_balance() -> dict:
	"""
	Sum of Cashier Ledger Entry `difference` for the current user's Employee,
	this month, non-cancelled non-superseded rows.
	"""
	employee = _current_employee()
	if not employee:
		return {"value": 0.0, "fieldtype": "Currency"}

	from frappe.utils import get_first_day

	first_day = get_first_day(nowdate())

	result = frappe.db.sql(
		"""
        SELECT SUM(`difference`)
        FROM `tabCashier Ledger Entry`
        WHERE `cashier` = %s
          AND `posting_date` >= %s
          AND `is_cancelled` = 0
          AND (`superseded_by` IS NULL OR `superseded_by` = '')
        """,
		(employee, first_day),
	)

	total = flt(result[0][0] if result and result[0][0] is not None else 0, 2)

	return {
		"value": total,
		"fieldtype": "Currency",
		"route": ["query-report", "Cashier Statement"],
	}


def _current_employee() -> str | None:
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
