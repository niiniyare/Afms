"""Cash-paid service invoices sold at the till and linked to an open shift.

A service invoice is a native Sales Invoice with "Include Payment (POS)". ERPNext posts the
payment inside the invoice itself (debit till, credit receivable), so no Payment Entry exists and
nothing is posted twice. The shift only reads these invoices: it adds them to the cashier's
expected amount and leaves the walk-in invoice and its cash Payment Entry for fuel and items.
"""

from __future__ import annotations

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import cint, flt

from forecourt.errors import FMS_S125, FMSValidationError

_OPEN_STATUSES = ("Open", "Counting")


def service_totals(shift: str | None) -> dict[str, float]:
	"""Submitted service invoice totals per cashier for the shift."""
	totals: dict[str, float] = defaultdict(float)
	if not shift:
		return totals
	for row in frappe.get_all(
		"Sales Invoice",
		filters={"fms_forecourt_shift": shift, "fms_is_service_invoice": 1, "docstatus": 1},
		fields=["fms_cashier", "rounded_total", "grand_total"],
	):
		if row.fms_cashier:
			totals[row.fms_cashier] += flt(row.rounded_total or row.grand_total)
	return totals


def service_invoices(shift: str) -> list[dict]:
	"""Submitted service invoices for the shift, for the Sales & Cash page."""
	return frappe.get_all(
		"Sales Invoice",
		filters={"fms_forecourt_shift": shift, "fms_is_service_invoice": 1, "docstatus": 1},
		fields=[
			"name",
			"posting_date",
			"fms_cashier as cashier",
			"fms_vehicle as vehicle",
			"fms_driver as driver",
			"rounded_total",
			"grand_total",
			"outstanding_amount",
		],
		order_by="creation asc",
	)


def validate_service_invoice(doc, method: str | None = None) -> None:
	"""Sales Invoice validate hook: enforce the service-invoice rules on flagged invoices."""
	if not cint(doc.get("fms_is_service_invoice")):
		return
	if doc.is_return:
		return
	shift = frappe.db.get_value(
		"Forecourt Shift",
		doc.fms_forecourt_shift,
		["name", "station", "company", "status", "docstatus"],
		as_dict=True,
	)
	if not doc.fms_forecourt_shift or not shift:
		_fail(_("Link the service invoice to the shift it was sold in."))
	if shift.docstatus != 0 or shift.status not in _OPEN_STATUSES:
		_fail(
			_("Shift {0} is {1}. Service invoices can only be added to an open shift.").format(
				shift.name, shift.status
			)
		)
	if doc.company != shift.company or doc.get("station") != shift.station:
		_fail(_("Company and station must match shift {0}.").format(shift.name))
	station = frappe.get_cached_doc("Station", shift.station)
	if doc.customer != station.walk_in_customer:
		_fail(
			_("A service invoice is sold to the station walk-in customer ({0}).").format(
				station.walk_in_customer
			)
		)
	if not doc.fms_cashier or not frappe.db.exists(
		"Shift Cashier", {"parent": shift.name, "cashier": doc.fms_cashier}
	):
		_fail(_("The cashier must be on shift {0}.").format(shift.name))
	if not cint(doc.is_pos):
		_fail(_("Tick Include Payment (POS). A service invoice is paid at the till when it is sold."))
	if cint(doc.update_stock):
		_fail(_("A service invoice does not move stock. Untick Update Stock."))
	_check_items(doc)
	_check_payments(doc)
	_route_cash_to_till(doc, station)


def _route_cash_to_till(doc, station) -> None:
	"""ERPNext resets each payment account to the Mode of Payment default; cash belongs in the station till."""
	till = _till_account(station, doc.company)
	if not till:
		_fail(
			_("Station {0} has no till account. Add one under Till Accounts on the Station.").format(
				station.name
			)
		)
	for row in doc.payments:
		if flt(row.amount):
			row.account = till


def _check_items(doc) -> None:
	for row in doc.items:
		flags = frappe.get_cached_value("Item", row.item_code, ["is_stock_item", "fms_is_fuel"]) or (0, 0)
		if cint(flags[0]) or cint(flags[1]):
			_fail(
				_(
					"Row {0}: {1} is a stock or fuel item. Fuel and stock sales come from the shift, not a service invoice."
				).format(row.idx, row.item_code)
			)


def _check_payments(doc) -> None:
	paid = 0.0
	for row in doc.payments:
		if not flt(row.amount):
			continue
		if frappe.db.get_value("Mode of Payment", row.mode_of_payment, "type") != "Cash":
			_fail(
				_(
					"Row {0}: only cash payments are supported on a service invoice. Record mobile and card receipts as shift collections."
				).format(row.idx)
			)
		paid += flt(row.amount)
	total = flt(doc.rounded_total or doc.grand_total)
	if abs(paid - total) > 0.005:
		_fail(_("The cash paid ({0}) must equal the invoice total ({1}).").format(paid, total))


def _fail(message: str) -> None:
	raise FMSValidationError(FMS_S125, message)


@frappe.whitelist()
def create_service_invoice(
	shift: str,
	cashier: str,
	items: str | list,
	mode_of_payment: str = "Cash",
	vehicle: str | None = None,
	driver: str | None = None,
) -> dict:
	"""Create and submit one cash-paid service Sales Invoice for an open shift.

	Runs as the caller, so Sales Invoice permissions and station scope apply. The invoice carries
	the shift, station, cashier, vehicle and driver; its cash lands in the station till account.
	"""
	rows = frappe.parse_json(items) if isinstance(items, str) else items
	if not rows:
		raise FMSValidationError(FMS_S125, _("Add at least one service line."))
	frappe.has_permission("Forecourt Shift", "read", shift, throw=True)
	station_name, company = frappe.db.get_value("Forecourt Shift", shift, ["station", "company"])
	station = frappe.get_cached_doc("Station", station_name)
	till = _till_account(station, company)
	if not till:
		raise FMSValidationError(
			FMS_S125,
			_("Station {0} has no till account. Add one under Till Accounts on the Station.").format(
				station_name
			),
		)

	si = frappe.new_doc("Sales Invoice")
	si.company = company
	si.station = station_name
	si.customer = station.walk_in_customer
	si.cost_center = station.cost_center
	si.posting_date = frappe.utils.nowdate()
	si.set_posting_time = 0
	si.is_pos = 1
	si.update_stock = 0
	si.flags.ignore_pos_profile = True
	si.fms_forecourt_shift = shift
	si.fms_cashier = cashier
	si.fms_is_service_invoice = 1
	si.fms_vehicle = (vehicle or "").strip() or None
	si.fms_driver = (driver or "").strip() or None
	for row in rows:
		si.append(
			"items",
			{
				"item_code": row.get("item_code"),
				"qty": flt(row.get("qty")) or 1,
				"rate": flt(row.get("rate")),
				"cost_center": station.cost_center,
			},
		)
	si.run_method("set_missing_values")
	si.run_method("calculate_taxes_and_totals")
	total = flt(si.rounded_total or si.grand_total)
	si.append("payments", {"mode_of_payment": mode_of_payment, "account": till, "amount": total})
	si.paid_amount = total
	si.insert()
	si.submit()
	return {"name": si.name, "total": total}


def _till_account(station, company: str) -> str | None:
	currency = frappe.db.get_value("Company", company, "default_currency") or ""
	for row in station.till_accounts:
		if not row.currency or row.currency == currency:
			return row.account
	return station.till_accounts[0].account if station.till_accounts else None
