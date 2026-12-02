"""Sales & Cash page data for one station and shift.

Read-only over the shift and the native documents it links. Writes:
- create_service_invoice  — one native Sales Invoice, paid at the till, posted once.
- add_collection          — appends a collection row (Mobile Money / Card / Voucher / Debt Receipt /
                             Expense / Drop) and saves the shift; validate() recalculates cashier rows.
- save_cash_count         — enters total counted cash for one cashier (replaces any prior count row).
- add_resolution          — appends a cashier-resolution row and saves the shift.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from forecourt.api.operations import SHIFT_LIST_LIMIT, _default_shift, _is_editable, _load_shift, _names
from forecourt.api.overview import _route, shift_progress
from forecourt.api.scope import resolve_stations
from forecourt.errors import fms_error_wrapper
from forecourt.forecourt_shift.service_invoice import service_invoices, service_totals

COLLECTION_TYPES = ("Mobile Money", "Card", "Voucher", "Debt Receipt")
ENTRY_COLLECTION_TYPES = ("Mobile Money", "Card", "Voucher", "Debt Receipt", "Expense", "Drop")
SERVICE_ITEM_LIMIT = 200
_COLLECTION_ALLOWED_FIELDS = frozenset(
	{
		"cashier",
		"collection_type",
		"paid_by",
		"provider",
		"mode_of_payment",
		"reference",
		"customer",
		"expense_type",
		"amount",
	}
)
_RESOLUTION_ALLOWED_FIELDS = frozenset({"resolution_for", "cashier", "action", "amount", "reason", "note"})


@frappe.whitelist()
def get_sales_cash(station: str | None = None, shift: str | None = None) -> dict:
	"""Sales summary, service invoices, collections, receipts, payments and cashier reconciliation."""
	stations = resolve_stations(station)
	if len(stations) > 1:
		return {"needs_station": True, "stations": [s.name for s in stations]}
	st = stations[0]

	shifts = frappe.get_list(
		"Forecourt Shift",
		filters={"station": st.name, "status": ["!=", "Abandoned"]},
		fields=["name", "status", "shift_date", "shift_template", "docstatus"],
		order_by="shift_start desc",
		limit_page_length=SHIFT_LIST_LIMIT,
	)
	chosen = shift or _default_shift(shifts)
	out = {
		"needs_station": False,
		"station": {"name": st.name, "station_name": st.station_name, "company": st.company},
		"shifts": [],
		"shift": None,
	}
	if not chosen:
		return out

	doc = _load_shift(chosen, st.name)
	if doc.name not in {s.name for s in shifts}:
		shifts.append(frappe._dict(_shift_row(doc)))
	out["shifts"] = [_shift_entry(s) for s in shifts]
	currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	out["currency"] = currency
	state = _state(doc)
	progress = shift_progress(doc)
	out["shift"] = {
		"name": doc.name,
		"status": doc.status,
		"docstatus": doc.docstatus,
		"shift_date": str(doc.shift_date),
		"editable": _is_editable(doc),
		**state,
		"incomplete": state["provisional"] and bool(progress["missing"]),
		"missing": progress["missing"][:5] if state["provisional"] else [],
		"missing_count": len(progress["missing"]) if state["provisional"] else 0,
	}
	out["summary"] = {**_summary(doc), "provisional": state["provisional"]}
	out["service_invoices"] = _service_invoices(doc)
	out["credit_sales"] = _credit_sales(doc)
	out["collections"] = _collections(doc)
	out["receipts_floats"] = _receipts_and_floats(doc)
	out["payments"] = _payments(doc)
	out["cashiers"] = _cashiers(doc)
	out["links"] = {
		"sales_by_shift": _route(["query-report", "Sales by Shift"], {"station": doc.station}),
		"form": _route(["Form", "Forecourt Shift", doc.name]),
	}
	return out


def _state(doc) -> dict:
	"""Posted only once the shift is submitted. A draft's figures are working numbers, not results."""
	if doc.docstatus == 1:
		return {"state": "Posted", "state_label": _("Posted"), "posted": True, "provisional": False}
	if doc.docstatus == 2:
		return {"state": "Cancelled", "state_label": _("Cancelled"), "posted": False, "provisional": False}
	return {"state": "Draft", "state_label": _("Draft"), "posted": False, "provisional": True}


def _shift_row(doc) -> dict:
	return {
		"name": doc.name,
		"status": doc.status,
		"shift_date": doc.shift_date,
		"shift_template": doc.shift_template,
		"docstatus": doc.docstatus,
	}


def _shift_entry(row) -> dict:
	state = _state(row)
	label = f"{row.name} · {state['state_label']}"
	if state["provisional"]:
		label += f" ({_(row.status)})"
	return {
		"name": row.name,
		"status": row.status,
		"shift_date": str(row.shift_date),
		"shift_template": row.shift_template,
		"docstatus": row.docstatus,
		"state": state["state"],
		"label": label,
	}


@frappe.whitelist()
def get_service_form(shift: str) -> dict:
	"""Cashiers on the shift and sellable service items for the service-invoice dialog."""
	doc = _load_shift(shift)
	employees = _names("Employee", {c.cashier for c in doc.cashiers}, "employee_name")
	items = frappe.get_list(
		"Item",
		filters={"disabled": 0, "is_sales_item": 1, "is_stock_item": 0, "fms_is_fuel": 0},
		fields=["name", "item_name", "standard_rate"],
		order_by="item_name asc",
		limit_page_length=SERVICE_ITEM_LIMIT,
	)
	return {
		"cashiers": [
			{"value": c.cashier, "label": employees.get(c.cashier) or c.cashier} for c in doc.cashiers
		],
		"items": items,
		"can_create": _is_editable(doc),
	}


def _summary(doc) -> dict:
	"""Sales totals as the shift already computes them. Pitstop shop sales are not part of the shift."""
	fuel = flt(doc.total_fuel_amount, 2)
	items = flt(doc.total_item_amount, 2)
	# The shift total is refreshed on save; an open shift reads the same source live.
	services = flt(
		sum(service_totals(doc.name).values()) if _is_editable(doc) else doc.total_service_amount, 2
	)
	return {
		"fuel": fuel,
		"items": items,
		"services": services,
		"credit": flt(doc.total_credit, 2),
		"total": flt(fuel + items + services, 2),
	}


def _service_invoices(doc) -> dict:
	employees = _names("Employee", {c.cashier for c in doc.cashiers}, "employee_name")
	rows = [
		{
			"name": r.name,
			"posting_date": str(r.posting_date),
			"cashier": r.cashier,
			"cashier_name": employees.get(r.cashier),
			"vehicle": r.vehicle,
			"driver": r.driver,
			"total": flt(r.rounded_total or r.grand_total, 2),
		}
		for r in service_invoices(doc.name)
	]
	return {"rows": rows, "total": flt(sum(r["total"] for r in rows), 2)}


def _credit_sales(doc) -> dict:
	"""Fuel sold on credit from the Shift Credit Sale child table."""
	employees = _names("Employee", {c.cashier for c in doc.cashiers}, "employee_name")
	rows = [
		{
			"cashier": r.cashier,
			"cashier_name": employees.get(r.cashier),
			"customer": r.customer,
			"vehicle": r.vehicle,
			"qty": flt(r.qty, 3),
			"rate": flt(r.rate, 2),
			"amount": flt(r.amount, 2),
			"slip_no": r.slip_no,
			"sales_invoice": r.sales_invoice,
		}
		for r in doc.credit_sales
	]
	return {"rows": rows, "total": flt(sum(r["amount"] for r in rows), 2)}


def _collections(doc) -> dict:
	employees = _names("Employee", {c.cashier for c in doc.collections}, "employee_name")
	by_type = {t: 0.0 for t in COLLECTION_TYPES}
	rows = []
	for c in doc.collections:
		if c.collection_type not in COLLECTION_TYPES:
			continue
		by_type[c.collection_type] += flt(c.amount)
		rows.append(
			{
				"type": c.collection_type,
				"cashier": c.cashier,
				"cashier_name": employees.get(c.cashier),
				"provider": c.provider,
				"mode_of_payment": c.mode_of_payment,
				"reference": c.reference,
				"customer": c.customer,
				"amount": flt(c.amount, 2),
				"payment_entry": c.payment_entry,
			}
		)
	return {"rows": rows, "totals": {t: flt(v, 2) for t, v in by_type.items()}}


def _receipts_and_floats(doc) -> dict:
	employees = _names("Employee", {c.cashier for c in doc.cashiers}, "employee_name")
	return {
		"floats": [
			{
				"cashier": c.cashier,
				"cashier_name": employees.get(c.cashier),
				"float_amount": flt(c.float_amount, 2),
			}
			for c in doc.cashiers
		],
		"debt_receipts": [
			{
				"customer": c.customer,
				"cashier": c.cashier,
				"paid_by": c.paid_by or "Cash",
				"reference": c.reference,
				"amount": flt(c.amount, 2),
			}
			for c in doc.collections
			if c.collection_type == "Debt Receipt"
		],
	}


def _payments(doc) -> dict:
	"""Cash leaving the till: authorised expenses and drops to the safe."""
	employees = _names("Employee", {c.cashier for c in doc.collections}, "employee_name")
	expenses, drops = [], []
	for c in doc.collections:
		if c.collection_type not in ("Expense", "Drop"):
			continue
		row = {
			"cashier": c.cashier,
			"cashier_name": employees.get(c.cashier),
			"expense_type": c.expense_type,
			"reference": c.reference,
			"amount": flt(c.amount, 2),
		}
		(expenses if c.collection_type == "Expense" else drops).append(row)
	return {
		"expenses": expenses,
		"expenses_total": flt(sum(r["amount"] for r in expenses), 2),
		"drops": drops,
		"drops_total": flt(sum(r["amount"] for r in drops), 2),
		"expense_report": _route(
			["query-report", "Station Expense Register"], {"station": doc.station, "company": doc.company}
		),
	}


def _cashiers(doc) -> list[dict]:
	employees = _names("Employee", {c.cashier for c in doc.cashiers}, "employee_name")
	# Build set of cashiers who have an explicit cash_count row (D-5: zero is a valid submitted count).
	counted_cashiers = {r.cashier for r in doc.cash_counts if r.cashier}
	rows = []
	for c in doc.cashiers:
		resolutions = [
			{
				"action": r.action,
				"amount": flt(r.amount, 2),
				"reason": r.reason,
				"needs_approval": r.needs_approval,
				"approved_by": r.approved_by,
				"journal_entry": r.journal_entry,
			}
			for r in doc.resolutions
			if r.resolution_for == "Cashier" and r.cashier == c.cashier
		]
		rows.append(
			{
				"cashier": c.cashier,
				"cashier_name": employees.get(c.cashier),
				"expected": flt(c.expected, 2),
				"fuel": flt(c.fuel_amount, 2),
				"items": flt(c.item_amount, 2),
				"services": flt(c.service_amount, 2),
				"float_amount": flt(c.float_amount, 2),
				"cash_counted": flt(c.cash_counted, 2),
				# True only when the cashier has submitted a count row (even if the amount is 0.00).
				# JS must use this flag, not test cash_counted != 0, to distinguish "not counted" from
				# "explicitly counted as zero".
				"count_submitted": c.cashier in counted_cashiers,
				"mobile": flt(c.mobile, 2),
				"card": flt(c.card, 2),
				"credit_slips": flt(c.credit, 2),
				"voucher": flt(c.voucher, 2),
				"receipts": flt(c.debt_receipts, 2),
				"drops": flt(c.drops, 2),
				"authorised_payments": flt(c.expenses, 2),
				"accounted": flt(c.accounted, 2),
				"difference": flt(c.difference, 2),
				"resolved": bool(c.resolved),
				"resolutions": resolutions,
			}
		)
	return rows


# ---------------------------------------------------------------------------
# Data-entry write methods
# ---------------------------------------------------------------------------


@frappe.whitelist()
def add_collection(shift: str, values: str | dict) -> dict:
	"""Append one collection row to the shift collections child table and save.

	Allowed types: Mobile Money, Card, Voucher, Debt Receipt, Expense, Drop.
	The shift's validate() recalculates all cashier rows, so the returned
	cashiers list reflects the new totals immediately.
	"""
	with fms_error_wrapper("add_collection"):
		data = frappe.parse_json(values) if isinstance(values, str) else (values or {})
		doc = _load_shift(shift)
		if not _is_editable(doc):
			frappe.throw(_("Shift {0} is not open for new entries.").format(doc.name))
		ctype = data.get("collection_type")
		if ctype not in ENTRY_COLLECTION_TYPES:
			frappe.throw(_("Invalid collection type: {0}.").format(ctype))
		cashier = data.get("cashier")
		if cashier and not any(c.cashier == cashier for c in doc.cashiers):
			frappe.throw(_("Cashier {0} is not on shift {1}.").format(cashier, doc.name))
		row_data = {k: v for k, v in data.items() if k in _COLLECTION_ALLOWED_FIELDS}
		doc.append("collections", row_data)
		doc.save()
		return {
			"saved": True,
			"collections": _collections(doc),
			"payments": _payments(doc),
			"cashiers": _cashiers(doc),
		}


@frappe.whitelist()
def save_cash_count(shift: str, cashier: str, cash_counted: float | str) -> dict:
	"""Enter total counted cash for one cashier.

	Replaces any existing Shift Cash Count rows for that cashier with a single
	summary row, then saves the shift.  validate() aggregates cash_counts into
	cashier_row.cash_counted and recomputes the difference.
	"""
	with fms_error_wrapper("save_cash_count"):
		doc = _load_shift(shift)
		if not _is_editable(doc):
			frappe.throw(_("Shift {0} is not open for cash count entry.").format(doc.name))
		if not any(c.cashier == cashier for c in doc.cashiers):
			frappe.throw(_("Cashier {0} is not on shift {1}.").format(cashier, doc.name))
		# Replace prior count rows for this cashier (manager may revise their entry).
		doc.set("cash_counts", [row for row in doc.cash_counts if row.cashier != cashier])
		amount = flt(cash_counted, 2)
		currency = frappe.get_cached_value(
			"Company", doc.company, "default_currency"
		) or frappe.db.get_default("currency")
		if not currency:
			frappe.throw(
				_("No currency configured for company {0}. Set Default Currency in Company Settings.").format(
					doc.company
				)
			)
		doc.append("cash_counts", {"cashier": cashier, "currency": currency, "amount": amount})
		doc.save()
		return {"saved": True, "cashiers": _cashiers(doc)}


@frappe.whitelist()
def add_resolution(shift: str, values: str | dict) -> dict:
	"""Append one cashier-resolution row and save the shift.

	validate() recomputes needs_approval, resolved flags and approval_state.
	"""
	with fms_error_wrapper("add_resolution"):
		data = frappe.parse_json(values) if isinstance(values, str) else (values or {})
		doc = _load_shift(shift)
		if not _is_editable(doc):
			frappe.throw(_("Shift {0} is not open for new resolutions.").format(doc.name))
		row_data = {k: v for k, v in data.items() if k in _RESOLUTION_ALLOWED_FIELDS}
		row_data.setdefault("resolution_for", "Cashier")
		doc.append("resolutions", row_data)
		doc.save()
		return {"saved": True, "cashiers": _cashiers(doc)}
