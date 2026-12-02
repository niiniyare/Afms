"""Operations page data: meter readings, dips, tank reconciliation, deliveries, own use, expenses, incidents.

Everything is read from the shift and the documents that already exist. Entry goes through the
shift's own save, so the controller's calculations, gates and row guard (FMS-S121/S123/S124) apply
exactly as they do on the form. Nothing here writes ledgers, stock or accounting entries.
"""

from __future__ import annotations

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime

from forecourt.api.overview import _route
from forecourt.api.scope import resolve_stations
from forecourt.calc import reconciliation as calc_reconciliation
from forecourt.errors import fms_error_wrapper
from forecourt.forecourt_shift.openings import nozzle_openings

EDITABLE_STATUSES = ("Open", "Counting")
CHART_MODE = "Depth via calibration chart"
SHIFT_LIST_LIMIT = 30
METER_ENTRY_FIELDS = (
	"closing_elec_cash",
	"closing_elec_meter",
	"closing_man_meter",
	"rollover_elec_cash",
	"rollover_elec_meter",
	"rollover_man_meter",
	"test_volume_l",
	"cashier",
)
DIP_ENTRY_FIELDS = ("dip_mm", "water_mm", "dip_l", "water_l", "temperature_c", "reason")


@frappe.whitelist()
def get_operations(station: str | None = None, shift: str | None = None) -> dict:
	"""Everything the Operations page shows for one station and one shift."""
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
		"station": {
			"name": st.name,
			"station_name": st.station_name,
			"company": st.company,
			"dip_entry_mode": st.dip_entry_mode,
		},
		"shifts": [{**s, "shift_date": str(s.shift_date)} for s in shifts],
		"shift": None,
		"incidents": _incidents(st.name, None),
		"links": {"new_shift": _route(["List", "Forecourt Shift", "List"], {"station": st.name})},
	}
	if not chosen:
		return out

	doc = _load_shift(chosen, st.name)
	out["shift"] = {
		"name": doc.name,
		"status": doc.status,
		"docstatus": doc.docstatus,
		"shift_date": str(doc.shift_date),
		"shift_start": str(doc.shift_start),
		"shift_end": str(doc.shift_end),
		"editable": _is_editable(doc),
		"sales_basis": doc.sales_basis,
	}
	out["meters"] = _meters(doc)
	out["dips"] = _dips(doc, st.name)
	out["reconciliation"] = _reconciliation(doc, st.name)
	out["deliveries"] = _deliveries(doc)
	out["own_use"] = _own_use(doc)
	out["expenses"] = _expenses(doc)
	out["incidents"] = _incidents(st.name, doc.name)
	out["cashiers"] = _shift_cashiers(doc)
	return out


@frappe.whitelist()
def get_opening_source(shift: str) -> dict:
	"""Where each opening reading comes from and whether it still matches. Never rewrites an opening."""
	doc = _load_shift(shift)
	rows = []
	for row in doc.meter_readings:
		if cint(row.segment_no) > 1:
			continue
		expected = nozzle_openings(row.nozzle, doc.previous_shift)
		differences = [key for key, value in expected.items() if abs(flt(row.get(key)) - flt(value)) > 0.0005]
		rows.append({"nozzle": row.nozzle, "matches": not differences, "differences": differences})
	return {
		"previous_shift": doc.previous_shift,
		"source": (
			_("Closing readings of {0}").format(doc.previous_shift)
			if doc.previous_shift
			else _("Opening values on the nozzle master")
		),
		"all_match": all(r["matches"] for r in rows),
		"rows": rows,
	}


@frappe.whitelist()
def save_meter_reading(shift: str, row: str, values: str | dict) -> dict:
	"""Enter closing readings on one meter row through the shift's own save."""
	with fms_error_wrapper("save_meter_reading"):
		return _save_row(shift, "meter_readings", row, METER_ENTRY_FIELDS, values, _meters)


@frappe.whitelist()
def save_shift_dip(shift: str, row: str, values: str | dict) -> dict:
	"""Enter the closing dip of one tank through the shift's own save."""
	with fms_error_wrapper("save_shift_dip"):
		return _save_row(shift, "tank_dips", row, DIP_ENTRY_FIELDS, values, lambda d: _dips(d, d.station))


def _save_row(shift: str, table: str, row: str, allowed: tuple[str, ...], values, section) -> dict:
	data = frappe.parse_json(values) if isinstance(values, str) else (values or {})
	doc = _load_shift(shift)
	if not _is_editable(doc):
		frappe.throw(
			_("Shift {0} is {1}. Readings can only be entered while it is open.").format(doc.name, doc.status)
		)
	target = next((r for r in doc.get(table) if r.name == row), None)
	if not target:
		frappe.throw(_("Row {0} is not on shift {1}.").format(row, doc.name))
	unknown = set(data) - set(allowed)
	if unknown:
		frappe.throw(_("These fields cannot be entered here: {0}.").format(", ".join(sorted(unknown))))
	for key, value in data.items():
		target.set(key, None if value in ("", None) else value)
	doc.save()
	return {"saved": True, "section": section(doc)}


def _default_shift(shifts: list) -> str | None:
	for s in shifts:
		if s.docstatus == 0 and s.status in EDITABLE_STATUSES:
			return s.name
	return shifts[0].name if shifts else None


def _load_shift(name: str, station: str | None = None):
	doc = frappe.get_doc("Forecourt Shift", name)
	frappe.has_permission("Forecourt Shift", "read", doc=doc, throw=True)
	if station and doc.station != station:
		frappe.throw(
			_("Shift {0} does not belong to station {1}.").format(name, station), frappe.PermissionError
		)
	if not station:
		resolve_stations(doc.station)
	return doc


def _is_editable(doc) -> bool:
	return (
		doc.docstatus == 0
		and doc.status in EDITABLE_STATUSES
		and bool(frappe.has_permission("Forecourt Shift", "write", doc=doc))
	)


def _names(doctype: str, names: set, field: str) -> dict[str, str]:
	names = {n for n in names if n}
	if not names:
		return {}
	return {
		r.name: r[field] or r.name
		for r in frappe.get_all(doctype, filters={"name": ["in", list(names)]}, fields=["name", field])
	}


def _location(pump, nozzle) -> str:
	parts = [
		_("Pump {0}").format(pump.pump_code) if pump else "",
		str(nozzle.nozzle_label or nozzle.nozzle_no) if nozzle else "",
	]
	return " / ".join(p for p in parts if p)


def _meters(doc) -> dict:
	nozzles = {
		r.name: r
		for r in frappe.get_all(
			"Nozzle",
			filters={"name": ["in", list({m.nozzle for m in doc.meter_readings})]},
			fields=["name", "pump", "nozzle_no", "nozzle_label"],
		)
	}
	pumps = {
		r.name: r
		for r in frappe.get_all(
			"Pump",
			filters={"name": ["in", list({n.pump for n in nozzles.values()})]},
			fields=["name", "pump_code", "island"],
		)
	}
	islands = _names("Island", {p.island for p in pumps.values()}, "island_label")
	tanks = _names("Fuel Tank", {m.tank for m in doc.meter_readings}, "tank_label")
	employees = _names("Employee", {m.cashier for m in doc.meter_readings}, "employee_name")

	rows = []
	totals = {"basis_volume_l": 0.0, "test_volume_l": 0.0, "net_volume_l": 0.0, "amount": 0.0}
	for m in doc.meter_readings:
		nozzle = nozzles.get(m.nozzle)
		pump = pumps.get(nozzle.pump) if nozzle else None
		rows.append(
			{
				"row": m.name,
				"nozzle": m.nozzle,
				"island": islands.get(pump.island) if pump else None,
				"location": _location(pump, nozzle),
				"segment_no": m.segment_no,
				"price": flt(m.price),
				"elec_cash": _meter_cells(m, "elec_cash"),
				"elec_meter": _meter_cells(m, "elec_meter"),
				"man_meter": _meter_cells(m, "man_meter"),
				"rtt_l": flt(m.test_volume_l, 3),
				"basis_meter": m.basis_meter,
				"basis_volume_l": flt(m.basis_volume_l, 3),
				"sales_qty_l": flt(m.net_volume_l, 3),
				"amount": flt(m.amount, 2),
				"cashier": m.cashier,
				"cashier_name": employees.get(m.cashier),
				"tank": m.tank,
				"tank_name": tanks.get(m.tank),
				"flag": m.flag,
				"drift_breach": cint(m.drift_breach),
			}
		)
		for key in totals:
			totals[key] += flt(m.get(key))
	return {
		"rows": rows,
		"totals": {k: flt(v, 3 if k != "amount" else 2) for k, v in totals.items()},
		"show": {
			"elec_cash": any(m.rec_elec_cash for m in doc.meter_readings),
			"elec_meter": any(m.rec_elec_meter for m in doc.meter_readings),
			"man_meter": any(m.rec_man_meter for m in doc.meter_readings),
		},
		"opening_source": doc.previous_shift,
	}


def _meter_cells(row, key: str) -> dict | None:
	if not row.get(f"rec_{key}"):
		return None
	return {
		"opening": flt(row.get(f"opening_{key}")),
		"closing": flt(row.get(f"closing_{key}")),
		"rollover": cint(row.get(f"rollover_{key}")),
	}


def _dips(doc, station: str) -> dict:
	tanks = {
		r.name: r
		for r in frappe.get_all(
			"Fuel Tank",
			filters={"name": ["in", [d.tank for d in doc.tank_dips]]},
			fields=["name", "tank_label", "capacity_l"],
		)
	}
	rows = []
	for d in doc.tank_dips:
		chart = d.dip_entry_mode == CHART_MODE
		rows.append(
			{
				"row": d.name,
				"tank": d.tank,
				"tank_name": (tanks[d.tank].tank_label if d.tank in tanks else None) or d.tank,
				"item": d.item,
				"mode": d.dip_entry_mode,
				"by_chart": chart,
				"dip_mm": flt(d.dip_mm, 1) if chart else None,
				"water_mm": flt(d.water_mm, 1) if chart else None,
				"dip_l": flt(d.dip_l, 3),
				"water_l": flt(d.water_l, 3),
				"temperature_c": d.temperature_c,
				"reason": d.reason,
				"opening_l": flt(d.opening_l, 3),
				"expected_l": flt(d.expected_l, 3),
			}
		)
	return {"rows": rows, "spot": _spot_dips(doc, station)}


def _spot_dips(doc, station: str) -> list[dict]:
	"""Stand-alone Tank Dip records taken during the shift window; the shift dip is the closing dip."""
	if not (doc.shift_start and doc.shift_end):
		return []
	rows = frappe.get_list(
		"Tank Dip",
		filters={"station": station, "dipped_at": ["between", [doc.shift_start, doc.shift_end]]},
		fields=[
			"name",
			"tank",
			"dipped_at",
			"dip_entry_mode",
			"dip_mm",
			"water_mm",
			"volume_l",
			"water_l",
			"purpose",
			"dipped_by",
		],
		order_by="dipped_at asc",
	)
	return [{**r, "dipped_at": str(r.dipped_at)} for r in rows]


def _reconciliation(doc, station: str) -> dict:
	"""Read-only view of the shift's tank reconciliation; it never adjusts stock or accounts."""
	tank_names = _names("Fuel Tank", {d.tank for d in doc.tank_dips}, "tank_label")
	rows = []
	for d in doc.tank_dips:
		has_dip = bool(flt(d.dip_l))
		limit = calc_reconciliation.tolerance_limit(flt(d.sales_l))
		rows.append(
			{
				"tank": d.tank,
				"tank_name": tank_names.get(d.tank) or d.tank,
				"item": d.item,
				"opening_l": flt(d.opening_l, 3),
				"received_l": flt(d.receipts_l, 3),
				"meter_sales_l": flt(d.sales_l, 3),
				"own_use_l": flt(d.own_use_l, 3),
				"transfers_l": flt(d.transfers_l, 3),
				"expected_l": flt(d.expected_l, 3),
				"actual_dip_l": flt(d.dip_l, 3) if has_dip else None,
				"variance_l": flt(d.variance_l, 3) if has_dip else None,
				"tolerance_l": flt(limit, 3),
				"status": _reconciliation_status(d, has_dip),
				"reason": d.reason,
				"approved_by": d.approved_by,
				"link": _route(
					["query-report", "Wetstock Variance"],
					{
						"station": station,
						"tank": d.tank,
						"period": "Custom",
						"from_date": str(doc.shift_date),
						"to_date": str(doc.shift_date),
					},
				),
			}
		)
	return {"rows": rows}


def _reconciliation_status(row, has_dip: bool) -> str:
	if not has_dip:
		return "Awaiting dip"
	if row.within_tolerance:
		return "Within tolerance"
	if row.approved_by:
		return "Approved"
	if row.reason:
		return "Awaiting approval"
	return "Needs reason"


def _deliveries(doc) -> list[dict]:
	"""Submitted and draft GRNs for the station inside the shift window, with their delivery dips."""
	if not (doc.shift_start and doc.shift_end):
		return []
	start, end = get_datetime(doc.shift_start), get_datetime(doc.shift_end)
	grns = frappe.get_list(
		"Purchase Receipt",
		filters={
			"station": doc.station,
			"docstatus": ["<", 2],
			"posting_date": ["between", [str(start.date()), str(end.date())]],
		},
		fields=["name", "supplier", "posting_date", "posting_time", "docstatus", "fms_forecourt_shift"],
		order_by="posting_date asc, posting_time asc",
	)
	out = []
	for g in grns:
		at = get_datetime(f"{g.posting_date} {g.posting_time or '00:00:00'}")
		if not (start <= at < end or g.fms_forecourt_shift == doc.name):
			continue
		dips = frappe.get_all(
			"GRN Delivery Dip",
			filters={"parent": g.name},
			fields=[
				"tank",
				"item",
				"dip_before_mm",
				"volume_before_l",
				"dip_after_mm",
				"volume_after_l",
				"sales_during_drop_l",
				"received_l",
				"invoiced_l",
				"variance_l",
				"reason",
			],
		)
		out.append(
			{
				"name": g.name,
				"supplier": g.supplier,
				"posted_at": str(at),
				"docstatus": g.docstatus,
				"dips": dips,
			}
		)
	return out


def _own_use(doc) -> list[dict]:
	entries = frappe.get_list(
		"Stock Entry",
		filters={"fms_forecourt_shift": doc.name, "stock_entry_type": "Fuel Own Use", "docstatus": ["<", 2]},
		fields=[
			"name",
			"docstatus",
			"posting_date",
			"fms_nozzle",
			"fms_use_purpose",
			"fms_attendant",
			"remarks",
		],
		order_by="creation asc",
	)
	litres: dict[str, float] = defaultdict(float)
	if entries:
		for r in frappe.get_all(
			"Stock Entry Detail",
			filters={"parent": ["in", [e.name for e in entries]]},
			fields=["parent", "qty"],
		):
			litres[r.parent] += flt(r.qty)
	return [{**e, "posting_date": str(e.posting_date), "litres": flt(litres.get(e.name), 3)} for e in entries]


def _expenses(doc) -> dict:
	employees = _names(
		"Employee", {c.cashier for c in doc.collections if c.collection_type == "Expense"}, "employee_name"
	)
	rows = [
		{
			"cashier": c.cashier,
			"cashier_name": employees.get(c.cashier),
			"expense_type": c.expense_type,
			"reference": c.reference,
			"amount": flt(c.amount, 2),
			"has_attachment": bool(c.attachment),
		}
		for c in doc.collections
		if c.collection_type == "Expense"
	]
	return {
		"rows": rows,
		"total": flt(sum(r["amount"] for r in rows), 2),
		"link": _route(
			["query-report", "Station Expense Register"], {"station": doc.station, "company": doc.company}
		),
	}


def _shift_cashiers(doc) -> list[dict]:
	employees = _names("Employee", {c.cashier for c in doc.cashiers}, "employee_name")
	return [
		{"cashier": c.cashier, "cashier_name": employees.get(c.cashier) or c.cashier} for c in doc.cashiers
	]


def _incidents(station: str, shift: str | None) -> list[dict]:
	filters: dict = {"station": station}
	if shift:
		filters["shift"] = shift
	return frappe.get_list(
		"Forecourt Incident",
		filters=filters,
		fields=["name", "incident_time", "category", "severity", "status", "shift", "description"],
		order_by="incident_time desc",
		limit_page_length=20,
	)
