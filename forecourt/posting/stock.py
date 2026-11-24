"""F14: Post Stock Reconciliations and drop/float Payment Entries."""

from __future__ import annotations

import frappe
from frappe.utils import flt, get_datetime


def post_stock_reconciliations(shift) -> list[str]:
	"""Post one Stock Reconciliation per tank with a closing dip.

	Respects Forecourt Company Settings.post_tank_variance:
	- 'Every shift with dips': post if a closing dip exists.
	- 'Outside tolerance only': post only when the variance exceeds the tolerance.
	- 'Last shift of day': same as 'Every shift with dips' (multi-shift detection not
	  yet implemented; treated as every shift for now — see FMS-F14 PR notes).

	Returns list of Stock Reconciliation names.
	"""
	company_settings = frappe.get_cached_doc("Forecourt Company Settings", shift.company)
	mode = (getattr(company_settings, "post_tank_variance", "") or "Every shift with dips").strip()
	posting_date = str(get_datetime(shift.shift_end).date())
	posting_time = get_datetime(shift.shift_end).strftime("%H:%M:%S")

	posted: list[str] = []

	for dip_row in shift.tank_dips:
		qty = flt(dip_row.dip_l, 3)
		if qty <= 0:
			continue

		if mode == "Outside tolerance only":
			if not _exceeds_tolerance(dip_row, company_settings):
				continue

		warehouse = frappe.db.get_value("Fuel Tank", dip_row.tank, "warehouse")
		if not warehouse:
			continue

		if _book_qty_matches(dip_row.item, warehouse, posting_date, posting_time, qty):
			continue

		valuation_rate = _reconciliation_valuation_rate(
			shift, dip_row.item, warehouse, posting_date, posting_time
		)

		sr = frappe.new_doc("Stock Reconciliation")
		sr.company = shift.company
		sr.purpose = "Stock Reconciliation"
		sr.posting_date = posting_date
		sr.posting_time = posting_time
		sr.set_posting_time = 1
		sr.fms_forecourt_shift = shift.name
		sr.station = shift.station
		variance_account = getattr(company_settings, "fuel_stock_variance_account", None)
		if variance_account:
			sr.expense_account = variance_account
		sr.append(
			"items",
			{
				"item_code": dip_row.item,
				"warehouse": warehouse,
				"qty": qty,
				"valuation_rate": valuation_rate,
			},
		)
		from erpnext.stock.doctype.stock_reconciliation.stock_reconciliation import (
			EmptyStockReconciliationItemsError,
		)

		sr.flags.ignore_permissions = True
		logged = len(frappe.local.message_log)
		try:
			sr.insert(ignore_permissions=True)
			sr.submit()
			posted.append(sr.name)
		except EmptyStockReconciliationItemsError:
			# ERPNext found no quantity or value change; drop its red message, the shift is fine.
			del frappe.local.message_log[logged:]

	return posted


def _book_qty_matches(item: str, warehouse: str, posting_date: str, posting_time: str, qty: float) -> bool:
	"""True when book stock at the shift end already equals the dip (zero tank variance)."""
	from erpnext.stock.stock_ledger import get_previous_sle

	sle = get_previous_sle(
		{
			"item_code": item,
			"warehouse": warehouse,
			"posting_date": posting_date,
			"posting_time": posting_time,
		}
	)
	if not sle:
		return False
	return flt(sle.get("qty_after_transaction"), 3) == flt(qty, 3)


def post_drop_entries(shift) -> list[str]:
	"""Post one Internal Transfer Payment Entry per Drop collection (till → safe).

	Returns list of Payment Entry names.
	"""
	station = frappe.get_cached_doc("Station", shift.station)
	safe_account = getattr(station, "safe_account", None)
	if not safe_account:
		return []

	till_account = _till_account(station, shift.company)
	if not till_account:
		return []

	posting_date = str(get_datetime(shift.shift_end).date())
	posted: list[str] = []

	for row in shift.collections:
		if row.collection_type != "Drop":
			continue
		amount = flt(row.amount, 2)
		if amount <= 0:
			continue

		pe = frappe.new_doc("Payment Entry")
		pe.payment_type = "Internal Transfer"
		pe.company = shift.company
		pe.posting_date = posting_date
		pe.paid_from = till_account
		pe.paid_from_account_currency = frappe.db.get_value("Account", till_account, "account_currency")
		pe.paid_to = safe_account
		pe.paid_to_account_currency = frappe.db.get_value("Account", safe_account, "account_currency")
		pe.paid_amount = amount
		pe.received_amount = amount
		pe.fms_forecourt_shift = shift.name
		pe.fms_cashier = row.cashier
		pe.station = shift.station
		pe.flags.ignore_permissions = True
		pe.insert(ignore_permissions=True)
		pe.submit()
		posted.append(pe.name)
		frappe.db.set_value("Shift Collection", row.name, "payment_entry", pe.name, update_modified=False)

	return posted


def post_float_returns(shift) -> list[str]:
	"""Post Internal Transfer PEs returning cashier floats to the safe (D27).

	Only posted when Forecourt Company Settings.float_after_shift == 'Returned to safe'.
	Returns list of Payment Entry names.
	"""
	company_settings = frappe.get_cached_doc("Forecourt Company Settings", shift.company)
	if (getattr(company_settings, "float_after_shift", "") or "Stays in till") != "Returned to safe":
		return []

	station = frappe.get_cached_doc("Station", shift.station)
	safe_account = getattr(station, "safe_account", None)
	if not safe_account:
		return []

	till_account = _till_account(station, shift.company)
	if not till_account:
		return []

	posting_date = str(get_datetime(shift.shift_end).date())
	posted: list[str] = []

	for cashier_row in shift.cashiers:
		float_amount = flt(cashier_row.float_amount, 2)
		if float_amount <= 0:
			continue

		pe = frappe.new_doc("Payment Entry")
		pe.payment_type = "Internal Transfer"
		pe.company = shift.company
		pe.posting_date = posting_date
		pe.paid_from = till_account
		pe.paid_from_account_currency = frappe.db.get_value("Account", till_account, "account_currency")
		pe.paid_to = safe_account
		pe.paid_to_account_currency = frappe.db.get_value("Account", safe_account, "account_currency")
		pe.paid_amount = float_amount
		pe.received_amount = float_amount
		pe.fms_forecourt_shift = shift.name
		pe.fms_cashier = cashier_row.cashier
		pe.station = shift.station
		pe.flags.ignore_permissions = True
		pe.insert(ignore_permissions=True)
		pe.submit()
		posted.append(pe.name)

	return posted


# ── private helpers ──────────────────────────────────────────────────────────


def _till_account(station, company: str) -> str | None:
	company_currency = frappe.db.get_value("Company", company, "default_currency") or ""
	for row in station.till_accounts:
		if not row.currency or row.currency == company_currency:
			return row.account
	return station.till_accounts[0].account if station.till_accounts else None


def _reconciliation_valuation_rate(
	shift, item_code: str, warehouse: str, posting_date: str, posting_time: str
) -> float:
	"""Cost rate for a tank Stock Reconciliation.

	A reconciliation must move the tank by the dip variance at cost (moving average), never
	revalue the whole tank. Order: moving-average rate at shift end, Bin rate, last purchase
	rate, item valuation rate. The shift selling price is the last resort, used only when the
	item has no cost history at all (ERPNext rejects a zero rate for positive stock).
	"""
	from erpnext.stock.stock_ledger import get_previous_sle

	sle = get_previous_sle(
		{
			"item_code": item_code,
			"warehouse": warehouse,
			"posting_date": posting_date,
			"posting_time": posting_time,
		}
	)
	rate = flt(sle.get("valuation_rate")) if sle else 0.0
	if rate <= 0:
		rate = flt(
			frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate")
		)
	if rate <= 0:
		rate = flt(frappe.db.get_value("Item", item_code, "last_purchase_rate"))
	if rate <= 0:
		rate = flt(frappe.db.get_value("Item", item_code, "valuation_rate"))
	if rate <= 0:
		rate = _item_valuation_rate(shift, item_code)
	return flt(rate, 4)


def _item_valuation_rate(shift, item_code: str) -> float:
	"""Last-resort rate: the shift selling price, then the item's standard selling rate, then 0.0."""
	for row in shift.prices:
		if row.item == item_code and flt(row.price):
			return flt(row.price, 2)
	rate = frappe.db.get_value("Item", item_code, "standard_rate") or 0.0
	return flt(rate, 2)


def _exceeds_tolerance(dip_row, company_settings) -> bool:
	variance_l = flt(dip_row.variance_l, 3)
	variance_pct = flt(dip_row.variance_pct, 4)
	tol_l = flt(getattr(company_settings, "tank_tolerance_l", 20.0) or 20.0, 3)
	tol_pct = flt(getattr(company_settings, "tank_tolerance_pct", 0.5) or 0.5, 4) / 100.0
	return abs(variance_l) > tol_l or abs(variance_pct) > tol_pct
