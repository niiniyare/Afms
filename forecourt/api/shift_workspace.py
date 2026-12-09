"""Shift Workspace API — unified data for all tabs (Status, Meters, Dips, Collections, Credit, Cashiers, Close).

One call loads the shift once and returns all section data. Write operations still go to their
existing endpoints (operations.py and sales_cash.py); only reads are consolidated here.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt

from forecourt.api.operations import (
	SHIFT_LIST_LIMIT,
	_default_shift,
	_deliveries,
	_dips,
	_incidents,
	_is_editable,
	_load_shift,
	_meters,
	_own_use,
	_reconciliation,
)
from forecourt.api.overview import _route, shift_progress
from forecourt.api.sales_cash import (
	_cashiers,
	_collections,
	_credit_sales,
	_payments,
	_receipts_and_floats,
	_service_invoices,
	_shift_entry,
	_shift_row,
	_state,
	_summary,
)
from forecourt.api.scope import resolve_stations


@frappe.whitelist()
def get_shift_workspace(
	station: str | None = None, shift: str | None = None, documents: int | str = 1
) -> dict:
	"""Unified data for all Shift Workspace tabs. Loads the shift once.

	``documents=0`` leaves out the lists of other documents (spot dips, deliveries, own use and
	incidents). Each needs its own read permission, which not every shift role has.
	"""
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
	out: dict = {
		"needs_station": False,
		"station": {
			"name": st.name,
			"station_name": st.station_name,
			"company": st.company,
			"dip_entry_mode": st.dip_entry_mode,
		},
		"shifts": [],
		"shift": None,
		"currency": None,
		"links": {
			"new_shift": _route(["List", "Forecourt Shift", "List"], {"station": st.name}),
		},
	}
	if not chosen:
		return out

	doc = _load_shift(chosen, st.name)
	if doc.name not in {s.name for s in shifts}:
		shifts.append(frappe._dict(_shift_row(doc)))
	out["shifts"] = [_shift_entry(s) for s in shifts]

	currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	state = _state(doc)
	progress = shift_progress(doc)
	editable = _is_editable(doc)

	out["currency"] = currency
	out["shift"] = {
		"name": doc.name,
		"status": doc.status,
		"docstatus": doc.docstatus,
		"shift_date": str(doc.shift_date),
		"shift_start": str(doc.shift_start),
		"shift_end": str(doc.shift_end),
		"editable": editable,
		"sales_basis": doc.sales_basis,
		**state,
		"incomplete": state["provisional"] and bool(progress["missing"]),
		"missing": progress["missing"],
		"missing_count": len(progress["missing"]) if state["provisional"] else 0,
		"progress_done": progress["done"],
		"progress_total": progress["total"],
		"progress_percent": progress["percent"],
	}
	out["links"] = {
		"form": _route(["Form", "Forecourt Shift", doc.name]),
		"sales_by_shift": _route(["query-report", "Sales by Shift"], {"station": doc.station}),
		"expense_report": _route(
			["query-report", "Station Expense Register"],
			{"station": doc.station, "company": doc.company},
		),
		"new_shift": _route(["List", "Forecourt Shift", "List"], {"station": st.name}),
	}

	# Operations data: Meters tab + Dips tab
	out["meters"] = _meters(doc)
	out["products"] = _products(doc)
	out["reconciliation"] = _reconciliation(doc, st.name)
	if cint(documents):
		out["dips"] = _dips(doc, st.name)
		out["deliveries"] = _deliveries(doc)
		out["own_use"] = _own_use(doc)
		out["incidents"] = _incidents(st.name, doc.name)

	# Sales & Cash data: Collections, Credit, Cashiers tabs
	out["summary"] = {**_summary(doc), "provisional": state["provisional"]}
	out["service_invoices"] = _service_invoices(doc)
	out["credit_sales"] = _credit_sales(doc)
	out["collections"] = _collections(doc)
	out["receipts_floats"] = _receipts_and_floats(doc)
	out["payments"] = {**_payments(doc), "expense_report": out["links"]["expense_report"]}
	out["cashiers"] = _cashiers(doc)

	return out


def _products(doc) -> list[dict]:
	"""Stored net litres and amount of the meter rows, per product and price segment."""
	rows: dict[tuple, dict] = {}
	for m in doc.meter_readings:
		row = rows.setdefault(
			(m.item, m.segment_no),
			{"item": m.item, "segment_no": m.segment_no, "price": flt(m.price), "litres": 0.0, "amount": 0.0},
		)
		row["litres"] = flt(row["litres"] + flt(m.net_volume_l), 3)
		row["amount"] = flt(row["amount"] + flt(m.amount), 2)
	return list(rows.values())
