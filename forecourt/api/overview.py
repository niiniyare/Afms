"""Overview page data: one server call, scoped to the stations the user may see.

Money is grouped per company so two legal entities are never added together. Every figure that
the page shows as a link carries the route and filters of the list or report that proves it.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfoNotFoundError

import frappe
from frappe import _
from frappe.query_builder.functions import Count, Sum
from frappe.utils import (
	cint,
	flt,
	get_first_day,
	get_first_day_of_week,
	get_last_day,
	getdate,
	today,
)

from forecourt.api.scope import resolve_stations
from forecourt.calc.station_time import station_local_now

PERIODS = ("Today", "This week", "This month", "Custom")
OPEN_STATUSES = ("Open", "Counting", "Reconciled", "Pending Approval", "Closing")
NON_OPERATING_ACCOUNT_TYPES = ("Cost of Goods Sold", "Stock Adjustment")


def period_range(
	period: str | None, from_date: str | None = None, to_date: str | None = None
) -> tuple[str, str]:
	period = period or "Today"
	if period not in PERIODS:
		frappe.throw(_("Unknown period {0}.").format(period))
	now = getdate(today())
	if period == "Today":
		return str(now), str(now)
	if period == "This week":
		return str(get_first_day_of_week(now)), str(now)
	if period == "This month":
		return str(get_first_day(now)), str(now)
	if not from_date or not to_date:
		frappe.throw(_("Choose both dates for a custom range."))
	start, end = getdate(from_date), getdate(to_date)
	if start > end:
		frappe.throw(_("The start date is after the end date."))
	return str(start), str(end)


@frappe.whitelist()
def get_overview(
	station: str | None = None,
	period: str = "Today",
	from_date: str | None = None,
	to_date: str | None = None,
) -> dict:
	stations = resolve_stations(station)
	start, end = period_range(period, from_date, to_date)
	by_company: dict[str, list[str]] = defaultdict(list)
	for row in stations:
		by_company[row.company].append(row.name)
	names = [s.name for s in stations]

	companies = []
	for company, company_stations in by_company.items():
		companies.append(
			{
				"company": company,
				"currency": frappe.get_cached_value("Company", company, "default_currency"),
				"stations": company_stations,
				"kpis": _kpis(company, company_stations, start, end),
				"balances": _balances(company, company_stations, end),
				"obligations": _obligations(company, company_stations),
			}
		)

	shifts = _current_shifts(stations)
	return {
		"period": period,
		"from_date": start,
		"to_date": end,
		"station": station if station and station != "All" else "All",
		"stations": [s.name for s in stations],
		"companies": companies,
		"shifts": shifts,
		"fuel_loss": _fuel_loss(names),
		"alerts": _alerts(stations, companies),
	}


def _route(route: list[str], options: dict | None = None) -> dict:
	return {"route": route, "options": options or {}}


def _kpis(company: str, stations: list[str], start: str, end: str) -> dict:
	si = frappe.qb.DocType("Sales Invoice")
	sales = (
		frappe.qb.from_(si)
		.select(Sum(si.base_grand_total))
		.where(si.docstatus == 1)
		.where(si.company == company)
		.where(si.station.isin(stations))
		.where(si.posting_date.between(start, end))
	).run()[0][0]

	gl = frappe.qb.DocType("GL Entry")
	acc = frappe.qb.DocType("Account")
	expenses = (
		frappe.qb.from_(gl)
		.join(acc)
		.on(acc.name == gl.account)
		.select(Sum(gl.debit - gl.credit))
		.where(gl.is_cancelled == 0)
		.where(gl.company == company)
		.where(gl.station.isin(stations))
		.where(gl.posting_date.between(start, end))
		.where(acc.root_type == "Expense")
		.where(acc.account_type.notin(NON_OPERATING_ACCOUNT_TYPES) | acc.account_type.isnull())
	).run()[0][0]

	station_filter = stations[0] if len(stations) == 1 else None
	return {
		"sales": {
			"value": flt(sales, 2),
			"link": _route(
				["List", "Sales Invoice", "List"],
				{
					"company": company,
					"docstatus": 1,
					"posting_date": ["between", [start, end]],
					**_one(station_filter),
				},
			),
		},
		"expenses": {
			"value": flt(expenses, 2),
			"link": _route(
				["query-report", "Station Expense Register"],
				{"company": company, "from_date": start, "to_date": end, **_one(station_filter)},
			),
		},
	}


def _one(station: str | None) -> dict:
	return {"station": station} if station else {}


def _obligations(company: str, stations: list[str]) -> dict:
	now = today()
	out = {}
	for key, doctype, route in (
		("receivable", "Sales Invoice", ["List", "Sales Invoice", "List"]),
		("payable", "Purchase Invoice", ["List", "Purchase Invoice", "List"]),
	):
		table = frappe.qb.DocType(doctype)
		base = (
			frappe.qb.from_(table)
			.where(table.docstatus == 1)
			.where(table.company == company)
			.where(table.station.isin(stations))
			.where(table.outstanding_amount > 0)
		)
		total = base.select(Sum(table.outstanding_amount)).run()[0][0]
		overdue = base.select(Count(table.name)).where(table.due_date < now).run()[0][0]
		open_count = base.select(Count(table.name)).run()[0][0]
		station_filter = _one(stations[0] if len(stations) == 1 else None)
		out[key] = {
			"value": flt(total, 2),
			"open_count": cint(open_count),
			"overdue_count": cint(overdue),
			"link": _route(
				route, {"company": company, "docstatus": 1, "outstanding_amount": [">", 0], **station_filter}
			),
			"overdue_link": _route(
				route,
				{
					"company": company,
					"docstatus": 1,
					"outstanding_amount": [">", 0],
					"due_date": ["<", now],
					**station_filter,
				},
			),
		}
	return out


def _balances(company: str, stations: list[str], as_of: str) -> dict:
	"""Available money (cash, bank) and unsettled clearing (card, mobile money), by account."""
	cash: list[str] = []
	for station in frappe.get_all("Station", filters={"name": ["in", stations]}, pluck="name"):
		doc = frappe.get_cached_doc("Station", station)
		cash += [r.account for r in doc.till_accounts if r.account]
		cash += [a for a in (doc.safe_account, doc.cash_in_transit_account) if a]

	clearing = {
		mode: frappe.db.get_value(
			"Mode of Payment Account", {"parent": mode, "company": company}, "default_account"
		)
		for mode in ("Card", "Mobile Money")
	}
	clearing_accounts = [a for a in clearing.values() if a]
	bank = frappe.get_all(
		"Account",
		filters={"company": company, "account_type": "Bank", "is_group": 0, "disabled": 0},
		pluck="name",
	)
	bank = [a for a in bank if a not in clearing_accounts and a not in cash]

	wanted = sorted(set(cash + bank + clearing_accounts))
	net = _gl_balances(company, stations, wanted, as_of)

	def rows(accounts: list[str]) -> list[dict]:
		return [{"account": a, "balance": net.get(a, 0.0)} for a in dict.fromkeys(accounts)]

	groups = {
		"cash": rows(cash),
		"bank": rows(bank),
		"card_clearing": rows([clearing["Card"]] if clearing["Card"] else []),
		"mobile_clearing": rows([clearing["Mobile Money"]] if clearing["Mobile Money"] else []),
	}
	available = sum(r["balance"] for key in ("cash", "bank") for r in groups[key])
	unsettled = sum(r["balance"] for key in ("card_clearing", "mobile_clearing") for r in groups[key])
	return {
		**groups,
		"available_total": flt(available, 2),
		"unsettled_total": flt(unsettled, 2),
		"link": _route(["query-report", "Cash Position by Station"], {"company": company, "to_date": as_of}),
	}


def _gl_balances(company: str, stations: list[str], accounts: list[str], as_of: str) -> dict[str, float]:
	if not accounts:
		return {}
	gl = frappe.qb.DocType("GL Entry")
	rows = (
		frappe.qb.from_(gl)
		.select(gl.account, Sum(gl.debit - gl.credit))
		.where(gl.is_cancelled == 0)
		.where(gl.company == company)
		.where(gl.station.isin(stations))
		.where(gl.account.isin(accounts))
		.where(gl.posting_date <= as_of)
		.groupby(gl.account)
	).run()
	return {account: flt(total, 2) for account, total in rows}


def _current_shifts(stations: list[dict]) -> list[dict]:
	"""The open shift of each station, or none so the page can offer a new one."""
	out = []
	for st in stations:
		shift = frappe.get_all(
			"Forecourt Shift",
			filters={"station": st.name, "docstatus": 0, "status": ["in", OPEN_STATUSES]},
			fields=[
				"name",
				"station",
				"shift_date",
				"shift_template",
				"shift_start",
				"shift_end",
				"status",
				"owner",
				"total_difference",
			],
			order_by="shift_start desc",
			limit=1,
		)
		if not shift:
			out.append({"station": st.name, "station_name": st.station_name, "shift": None})
			continue
		doc = shift[0]
		out.append({"station": st.name, "station_name": st.station_name, "shift": _shift_card(doc)})
	return out


def _shift_card(row) -> dict:
	from forecourt.forecourt_shift.readiness import get_close_readiness

	doc = frappe.get_doc("Forecourt Shift", row.name)
	progress = shift_progress(doc)
	try:
		readiness = get_close_readiness(doc.name)
	except frappe.PermissionError:
		readiness = {"state": "Hidden", "items": []}
	blocking = [i for i in readiness["items"] if i.get("severity") == "blocking"]
	return {
		"name": doc.name,
		"status": doc.status,
		"shift_date": str(doc.shift_date),
		"template": doc.shift_template,
		"shift_start": str(doc.shift_start),
		"shift_end": str(doc.shift_end),
		"responsible": frappe.utils.get_fullname(doc.owner),
		"cashiers": [
			frappe.db.get_value("Employee", c.cashier, "employee_name") or c.cashier for c in doc.cashiers
		],
		"progress": progress,
		"readiness_state": readiness["state"],
		"missing": progress["missing"],
		"errors": [{"code": i["code"], "message": i["message"], "fix": i.get("fix")} for i in blocking[:5]],
		"error_count": len(blocking),
	}


def shift_progress(doc) -> dict:
	"""Percent complete from what the shift really requires: closing meters, dips, cash counts, reconcile."""
	missing: list[str] = []
	done = total = 0

	def check(ok: bool, text: str) -> None:
		nonlocal done, total
		total += 1
		if ok:
			done += 1
		else:
			missing.append(text)

	for row in doc.meter_readings:
		entered = (
			(not row.rec_elec_cash or flt(row.closing_elec_cash) > 0)
			and (not row.rec_elec_meter or flt(row.closing_elec_meter) > 0)
			and (not row.rec_man_meter or flt(row.closing_man_meter) > 0)
		)
		check(entered, _("Closing reading for nozzle {0}").format(row.nozzle))
	for row in doc.tank_dips:
		check(flt(row.dip_l) > 0 or flt(row.dip_mm) > 0, _("Closing dip for tank {0}").format(row.tank))
	counted = {c.cashier for c in doc.cash_counts}
	for row in doc.cashiers:
		check(row.cashier in counted, _("Cash count for cashier {0}").format(row.cashier))
	check(doc.status in ("Reconciled", "Pending Approval", "Closing", "Closed"), _("Reconcile the shift"))
	return {
		"done": done,
		"total": total,
		"percent": round(100 * done / total) if total else 0,
		"missing": missing,
	}


def _fuel_loss(stations: list[str]) -> dict:
	"""Shortage and gain in litres per product this month, never netted and never in money."""
	month_start, month_end = str(get_first_day(today())), str(get_last_day(today()))
	dip = frappe.qb.DocType("Shift Tank Dip")
	shift = frappe.qb.DocType("Forecourt Shift")
	rows = (
		frappe.qb.from_(dip)
		.join(shift)
		.on(shift.name == dip.parent)
		.select(dip.item, dip.variance_l)
		.where(shift.docstatus == 1)
		.where(shift.status != "Abandoned")
		.where(shift.station.isin(stations))
		.where(shift.shift_date.between(month_start, month_end))
	).run(as_dict=True)
	totals: dict[str, dict[str, float]] = defaultdict(lambda: {"shortage_l": 0.0, "gain_l": 0.0})
	for row in rows:
		variance = flt(row.variance_l, 3)
		if variance < 0:
			totals[row.item]["shortage_l"] += -variance
		elif variance > 0:
			totals[row.item]["gain_l"] += variance
	products = [
		{
			"item": item,
			"item_name": frappe.get_cached_value("Item", item, "item_name") or item,
			"shortage_l": flt(v["shortage_l"], 3),
			"gain_l": flt(v["gain_l"], 3),
		}
		for item, v in sorted(totals.items())
	]
	station_filter = _one(stations[0] if len(stations) == 1 else None)
	return {
		"from_date": month_start,
		"to_date": month_end,
		"products": products,
		"link": _route(
			["query-report", "Wetstock Variance"],
			{"from_date": month_start, "to_date": month_end, "period": "Custom", **station_filter},
		),
	}


def _station_clock(names: list[str]):
	"""Return ``f(station)``: the current wall-clock time in that station's time zone.

	``shift_end`` is a naive datetime in station time, so it must be compared with station time.
	A station with a missing or unknown time zone falls back to the system time zone.
	"""
	zones = dict(
		frappe.get_all("Station", filters={"name": ["in", names]}, fields=["name", "timezone"], as_list=True)
	)
	fallback = frappe.utils.now_datetime()
	cache: dict[str, datetime] = {}

	def now_for(station: str) -> datetime:
		if station not in cache:
			try:
				cache[station] = station_local_now(zones.get(station) or "")
			except (ZoneInfoNotFoundError, ValueError):
				cache[station] = fallback
		return cache[station]

	return now_for


def _alerts(stations: list[dict], companies: list[dict]) -> list[dict]:
	names = [s.name for s in stations]
	alerts: list[dict] = []

	drafts = frappe.get_all(
		"Forecourt Shift",
		filters={"station": ["in", names], "docstatus": 0, "status": ["in", OPEN_STATUSES]},
		fields=["name", "station", "shift_end", "status"],
	)
	station_now = _station_clock(names)
	late = [
		d for d in drafts if d.shift_end and frappe.utils.get_datetime(d.shift_end) < station_now(d.station)
	]
	if late:
		alerts.append(
			{
				"key": "late_shifts",
				"level": "red",
				"text": _("{0} shift(s) have ended but are not posted.").format(len(late)),
				"link": _route(
					["List", "Forecourt Shift", "List"], {"docstatus": 0, "station": ["in", names]}
				),
			}
		)
	elif drafts:
		alerts.append(
			{
				"key": "open_shifts",
				"level": "blue",
				"text": _("{0} shift(s) open.").format(len(drafts)),
				"link": _route(
					["List", "Forecourt Shift", "List"], {"docstatus": 0, "station": ["in", names]}
				),
			}
		)

	if drafts:
		draft_names = [d.name for d in drafts]
		dip = frappe.qb.DocType("Shift Tank Dip")
		unresolved_dips = (
			frappe.qb.from_(dip)
			.select(Count(dip.name))
			.where(dip.parent.isin(draft_names))
			.where(dip.within_tolerance == 0)
			.where((dip.reason.isnull()) | (dip.reason == ""))
			.where(dip.dip_l > 0)
		).run()[0][0]
		if unresolved_dips:
			alerts.append(
				{
					"key": "tank_variance",
					"level": "orange",
					"text": _("{0} tank variance(s) outside tolerance have no reason.").format(
						unresolved_dips
					),
					"link": _route(["query-report", "Open Items"], {}),
				}
			)
		cashier = frappe.qb.DocType("Shift Cashier")
		unresolved_cash = (
			frappe.qb.from_(cashier)
			.select(Count(cashier.name))
			.where(cashier.parent.isin(draft_names))
			.where(cashier.difference != 0)
			.where(cashier.resolved == 0)
		).run()[0][0]
		if unresolved_cash:
			alerts.append(
				{
					"key": "cashier_difference",
					"level": "orange",
					"text": _("{0} cashier difference(s) are not resolved.").format(unresolved_cash),
					"link": _route(["query-report", "Open Items"], {}),
				}
			)

	for company in companies:
		for key, label in (("receivable", _("customer invoice(s)")), ("payable", _("supplier bill(s)"))):
			overdue = company["obligations"][key]["overdue_count"]
			if overdue:
				alerts.append(
					{
						"key": f"overdue_{key}_{company['company']}",
						"level": "orange",
						"text": _("{0} overdue {1} in {2}.").format(overdue, label, company["company"]),
						"link": company["obligations"][key]["overdue_link"],
					}
				)
	return alerts
