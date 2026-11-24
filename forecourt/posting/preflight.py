"""Checks run before a shift posts anything, so a missing account fails the submit with a coded error.

Nothing here writes. Each check raises ``FMSValidationError`` naming the thing to fix, instead of
a posting step silently skipping a document and leaving the books short.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from forecourt import errors
from forecourt.errors import FMSValidationError

_POSTED_DOCTYPES = ("Sales Invoice", "Payment Entry", "Journal Entry", "Stock Reconciliation")


def run(shift) -> None:
	"""Raise a coded error when the shift cannot be posted completely."""
	_check_not_already_posted(shift)
	station = frappe.get_cached_doc("Station", shift.station)
	settings = frappe.get_cached_doc("Forecourt Company Settings", shift.company)
	till = _till_account(station, shift.company)
	_check_till_and_safe(shift, station, settings, till)
	_check_collections(shift, settings)
	_check_expense_accounts(shift)
	_check_resolution_accounts(shift, settings)
	_check_tank_variance_account(shift, settings)
	_warn_without_perpetual_inventory(shift)


def _warn_without_perpetual_inventory(shift) -> None:
	if frappe.db.get_value("Company", shift.company, "enable_perpetual_inventory"):
		return
	frappe.msgprint(
		_(
			"Company {0} does not use perpetual inventory, so fuel sales, own use and tank variances "
			"will move stock but post no stock accounting. Enable it in the Company before the pilot."
		).format(shift.company),
		indicator="orange",
		alert=True,
	)


def _till_account(station, company: str) -> str | None:
	currency = frappe.db.get_value("Company", company, "default_currency") or ""
	for row in station.till_accounts:
		if not row.currency or row.currency == currency:
			return row.account
	return station.till_accounts[0].account if station.till_accounts else None


def _check_not_already_posted(shift) -> None:
	for doctype in _POSTED_DOCTYPES:
		filters = {"fms_forecourt_shift": shift.name, "docstatus": 1}
		if doctype == "Sales Invoice":
			filters["is_return"] = 0
			filters["fms_is_service_invoice"] = 0
		existing = frappe.get_all(doctype, filters=filters, pluck="name", limit=1)
		if existing:
			_raise(
				errors.FMS_P305,
				_(
					"Shift {0} already has a posted {1} ({2}). Posting is not repeated. "
					"Use a Shift Correction to change a posted shift."
				).format(shift.name, doctype, existing[0]),
			)


def _check_till_and_safe(shift, station, settings, till: str | None) -> None:
	needs_till = bool(shift.collections) or bool(shift.cashiers)
	if needs_till and not till:
		_raise(
			errors.FMS_P303,
			_("Station {0} has no till account. Add one under Till Accounts on the Station.").format(
				station.name
			),
		)
	has_drops = any(r.collection_type == "Drop" and flt(r.amount) > 0 for r in shift.collections)
	returns_float = (getattr(settings, "float_after_shift", "") or "") == "Returned to safe" and any(
		flt(r.float_amount) > 0 for r in shift.cashiers
	)
	if (has_drops or returns_float) and not getattr(station, "safe_account", None):
		_raise(
			errors.FMS_P303,
			_("Station {0} has no safe account but this shift has cash drops or float returns.").format(
				station.name
			),
		)


def _check_collections(shift, settings) -> None:
	for row in shift.collections:
		ctype = row.collection_type
		if ctype in ("Mobile Money", "Card"):
			_require_clearing(shift.company, row)
		elif ctype == "Voucher":
			if not getattr(settings, "voucher_clearing_account", None):
				_require_clearing(shift.company, row, fallback=True)
		elif ctype == "Debt Receipt":
			if (row.paid_by or "Cash").strip() in ("Mobile Money", "Card"):
				_require_clearing(shift.company, row)


def _require_clearing(company: str, row, fallback: bool = False) -> None:
	mop = row.mode_of_payment
	account = (
		frappe.db.get_value("Mode of Payment Account", {"parent": mop, "company": company}, "default_account")
		if mop
		else None
	)
	if account:
		return
	if fallback and not mop:
		_raise(
			errors.FMS_P304,
			_("Set the voucher clearing account in Forecourt Company Settings for {0}.").format(company),
		)
	_raise(
		errors.FMS_P301,
		_(
			"Mode of Payment {0} has no account for company {1}. Add it under Accounts on the Mode of Payment."
		).format(mop or _("(blank)"), company),
	)


def _check_expense_accounts(shift) -> None:
	for row in shift.collections:
		if row.collection_type != "Expense" or not flt(row.amount):
			continue
		account = (
			frappe.db.get_value(
				"Expense Type Account",
				{"parent": row.expense_type, "company": shift.company},
				"expense_account",
			)
			if row.expense_type
			else None
		)
		if not account:
			_raise(
				errors.FMS_P306,
				_(
					"Expense Type {0} has no expense account for company {1}. Add one on the Expense Type."
				).format(row.expense_type or _("(blank)"), shift.company),
			)


_ACTION_ACCOUNT = {
	"Charge to cashier": ("staff_shortage_receivable_account", _("Staff shortage receivable account")),
	"Record excess": ("cash_over_account", _("Cash over account")),
	"Write off": ("cash_short_account", _("Cash short account")),
}


def _check_resolution_accounts(shift, settings) -> None:
	for row in shift.resolutions:
		if row.resolution_for != "Cashier" or flt(row.amount) <= 0:
			continue
		entry = _ACTION_ACCOUNT.get(row.action)
		if entry and not getattr(settings, entry[0], None):
			_raise(
				errors.FMS_P304,
				_("Set {0} in Forecourt Company Settings for {1}; the resolution '{2}' needs it.").format(
					entry[1], shift.company, row.action
				),
			)


def _check_tank_variance_account(shift, settings) -> None:
	if getattr(settings, "fuel_stock_variance_account", None):
		return
	if frappe.db.get_value("Company", shift.company, "stock_adjustment_account"):
		return
	if any(flt(r.variance_l) for r in shift.tank_dips):
		_raise(
			errors.FMS_P304,
			_("Set the fuel stock variance account in Forecourt Company Settings for {0}.").format(
				shift.company
			),
		)


def _raise(code: str, message: str) -> None:
	raise FMSValidationError(code, message)
