"""Sales & Cash page data for one station and shift.

Read-only over the shift and the native documents it links. The only write is creating a service
Sales Invoice, which goes through ``create_service_invoice`` (one native invoice, paid at the till,
posted once). The cashier reconciliation shows what the shift already computed and resolved; the
resolution rules and approvals stay on the shift.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from forecourt.api.operations import SHIFT_LIST_LIMIT, _default_shift, _is_editable, _load_shift, _names
from forecourt.api.overview import _route
from forecourt.api.scope import resolve_stations
from forecourt.forecourt_shift.service_invoice import service_invoices, service_totals

COLLECTION_TYPES = ("Mobile Money", "Card", "Voucher", "Debt Receipt")
SERVICE_ITEM_LIMIT = 200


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
		"shifts": [{**s, "shift_date": str(s.shift_date)} for s in shifts],
		"shift": None,
	}
	if not chosen:
		return out

	doc = _load_shift(chosen, st.name)
	currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	out["currency"] = currency
	out["shift"] = {
		"name": doc.name,
		"status": doc.status,
		"docstatus": doc.docstatus,
		"shift_date": str(doc.shift_date),
		"editable": _is_editable(doc),
	}
	out["summary"] = _summary(doc)
	out["service_invoices"] = _service_invoices(doc)
	out["collections"] = _collections(doc)
	out["receipts_floats"] = _receipts_and_floats(doc)
	out["payments"] = _payments(doc)
	out["cashiers"] = _cashiers(doc)
	out["links"] = {
		"sales_by_shift": _route(["query-report", "Sales by Shift"], {"station": doc.station}),
		"form": _route(["Form", "Forecourt Shift", doc.name]),
	}
	return out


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
