"""Forecourt Shift controller.

F01: DocType structure.
F02: before_insert pre-fill.
F03: validate calculations.
F04: meter modes/drift gate.
F05: pull GRN receipts and own use into tank dip rows; chart-mode dip.
F06: pull own use into meter reading rows; FMS-S113 draft own-use gate.
F07: FMS-S112 gate: every price segment must have meter readings.
F08: credit sale rates, over-limit flags, FMS-S107 gate.
F09: POS pull-in into item_sales.
F10: collection reference uniqueness, expense limits, FMS-S114 gate.
F11: resolution lines; FMS-S105 (cashier resolved) and FMS-S106 (tank variance approved) gates.
F12: remaining before_submit gates (S101-S104, S108-S111, S115); errors collected and thrown together.
F13: on_submit posts Sales Invoices and Payment Entries via posting/sales.py and posting/payments.py.
F14: on_submit also posts JE (expenses + differences) and Stock Reconciliation via posting/journals.py and posting/stock.py.
F15: on_submit writes four FMS ledgers and updates Nozzle last_* readings via posting/ledgers.py.
F16: background close via forecourt_shift/close.py; before_submit blocks accidental Submit on "Closing" shifts.
F17: validate builds posting_summary HTML (Review tab); Shift Report print format at print_format/shift_report/.
"""

from __future__ import annotations

from collections import defaultdict

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime

from forecourt.calc import calibration as calc_calibration
from forecourt.calc import cashier as calc_cashier
from forecourt.calc import drift as calc_drift
from forecourt.calc import meters as calc_meters
from forecourt.calc import reconciliation as calc_reconciliation
from forecourt.errors import (
	FMS_S101,
	FMS_S102,
	FMS_S103,
	FMS_S104,
	FMS_S105,
	FMS_S106,
	FMS_S107,
	FMS_S108,
	FMS_S109,
	FMS_S110,
	FMS_S111,
	FMS_S112,
	FMS_S113,
	FMS_S114,
	FMS_S115,
	FMS_S116,
	FMS_S122,
	FMS_W103,
	FMS_W104,
)
from forecourt.forecourt_shift import openings as shift_openings
from forecourt.forecourt_shift import row_guard
from forecourt.forecourt_shift.service_invoice import service_totals


def _overlapping_submitted_shift(doc) -> str | None:
	"""Name of a submitted shift at this station whose window overlaps this one, if any."""
	if not (doc.station and doc.shift_start and doc.shift_end):
		return None
	if doc.company and frappe.db.exists("DocType", "Forecourt Company Settings"):
		if frappe.db.get_value("Forecourt Company Settings", doc.company, "allow_overlapping_shifts"):
			return None
	rows = frappe.get_all(
		"Forecourt Shift",
		filters={
			"station": doc.station,
			"docstatus": 1,
			"name": ["!=", doc.name or ""],
			"shift_start": ["<", doc.shift_end],
			"shift_end": [">", doc.shift_start],
		},
		pluck="name",
		limit=1,
	)
	return rows[0] if rows else None


class ForecourtShift(Document):
	# ------------------------------------------------------------------ F04 / F06 / F07 / F08 / F10 / F11 / F12 / F13 / F16
	def before_submit(self) -> None:
		"""Collect all gate failures then throw together (FMS-S101 to S116, W103)."""
		if self.status == "Closing" and not frappe.flags.fms_background_close:
			frappe.throw(
				_("[FMS-F16] Shift {0} is being closed in background. Please wait.").format(self.name)
			)
		items: list[dict] = []
		self._gate_nozzle_readings(items)
		self._gate_reading_continuity(items)
		self._gate_tank_dips_required(items)
		self._gate_nozzle_cashier(items)
		self._gate_drift_reason(items)
		self._gate_no_draft_own_use(items)
		self._gate_segment_readings(items)
		self._gate_credit_over_limit(items)
		self._gate_credit_volume(items)
		self._gate_expenses(items)
		self._gate_no_overlap(items)
		self._gate_feed_entries(items)
		self._gate_collection_refs(items)
		self._gate_cashier_resolved(items)
		self._gate_tank_variance_approved(items)
		self._gate_shift_approval(items)
		self._gate_test_volume(items)
		if items:
			frappe.throw(
				"<br>".join(f"{i['message']} {i['fix']}" for i in items),
				title=_("Shift Cannot Be Closed"),
			)

	# ------------------------------------------------------------------ I04
	def after_insert(self) -> None:
		"""Pull matching feed entries into this new shift (J04)."""
		from forecourt.forecourt_integrations.feed_matcher import match_feeds_to_shift

		created = match_feeds_to_shift(self)
		if created:
			self.flags.ignore_validate = True
			self.save()

	@frappe.whitelist()
	def refresh_feeds(self) -> dict:
		"""Pull new Unmatched feed entries into this shift on demand (J04)."""
		from forecourt.forecourt_integrations.feed_matcher import match_feeds_to_shift

		frappe.has_permission("Forecourt Shift", "write", self, throw=True)
		created = match_feeds_to_shift(self)
		if created:
			self.flags.ignore_validate = True
			self.save()
		return {"created": created}

	def on_update(self) -> None:
		from forecourt.notifications import on_forecourt_shift_update

		on_forecourt_shift_update(self)

	# ------------------------------------------------------------------ F13 / F14
	def on_submit(self) -> None:
		"""Post all shift documents: invoices, payments, journals, stock and ledgers."""
		from forecourt.posting import journals as posting_journals
		from forecourt.posting import ledgers as posting_ledgers
		from forecourt.posting import payments as posting_payments
		from forecourt.posting import preflight as posting_preflight
		from forecourt.posting import sales as posting_sales
		from forecourt.posting import stock as posting_stock

		posting_preflight.run(self)

		# F13: invoices first (stock consumption before tank adjustment)
		credit_invoices = posting_sales.post_credit_invoices(self)
		walkin_invoice = posting_sales.post_walkin_invoice(self)
		posting_payments.post_payment_entries(self, walkin_invoice, credit_invoices)

		# F14: JE for expenses + differences, then stock
		posting_journals.post_expense_and_difference_je(self)
		posting_stock.post_stock_reconciliations(self)
		posting_stock.post_drop_entries(self)
		posting_stock.post_float_returns(self)

		# F15: FMS ledgers and nozzle last readings
		posting_ledgers.write_shift_wetstock_ledger(self)
		posting_ledgers.write_shift_nozzle_ledger(self)
		# MVP: SLE writing deferred — write_shift_sales_ledger not called
		posting_ledgers.write_shift_cashier_ledger(self)
		posting_ledgers.update_nozzle_last_readings(self)

		frappe.db.set_value(self.doctype, self.name, "status", "Closed", update_modified=False)

	# ------------------------------------------------------------------ F12 / U06 gates (emit structured readiness items)
	#
	# Each gate appends to `items: list[dict]` with keys:
	#   code, severity ("blocking"|"waiting"|"attention"), area, message, fix, tab, table
	#
	# before_submit and get_reconcile_blockers call these and format the output.
	# get_close_readiness (U06) returns the full structured list.

	def _gate_nozzle_readings(self, items: list[dict]) -> None:
		"""FMS-S101: every active nozzle has a closing reading >= opening, or rollover ticked."""
		problems = []
		for row in self.meter_readings:
			if not row.nozzle:
				continue
			if row.rec_elec_cash:
				if flt(row.closing_elec_cash) == 0 and flt(row.opening_elec_cash) > 0:
					problems.append(_("nozzle {0} e-cash (missing closing)").format(row.nozzle))
				elif flt(row.closing_elec_cash) < flt(row.opening_elec_cash) and not row.rollover_elec_cash:
					problems.append(_("nozzle {0} e-cash").format(row.nozzle))
			if row.rec_elec_meter:
				if flt(row.closing_elec_meter) == 0 and flt(row.opening_elec_meter) > 0:
					problems.append(_("nozzle {0} e-vol (missing closing)").format(row.nozzle))
				elif (
					flt(row.closing_elec_meter) < flt(row.opening_elec_meter) and not row.rollover_elec_meter
				):
					problems.append(_("nozzle {0} e-vol").format(row.nozzle))
			if row.rec_man_meter:
				if flt(row.closing_man_meter) == 0 and flt(row.opening_man_meter) > 0:
					problems.append(_("nozzle {0} m-vol (missing closing)").format(row.nozzle))
				elif flt(row.closing_man_meter) < flt(row.opening_man_meter) and not row.rollover_man_meter:
					problems.append(_("nozzle {0} m-vol").format(row.nozzle))
		if problems:
			items.append(
				{
					"code": FMS_S101,
					"severity": "blocking",
					"area": _("Meters"),
					"message": _("[{0}] Closing reading below opening on {1}.").format(
						FMS_S101, ", ".join(problems)
					),
					"fix": _("Correct the reading or tick Rollover."),
					"tab": "tab_meters",
					"table": "meter_readings",
				}
			)

	def _gate_reading_continuity(self, items: list[dict]) -> None:
		"""FMS-S102: opening readings must match previous shift's closing readings."""
		if not self.previous_shift:
			return
		prev_readings = frappe.get_all(
			"Shift Meter Reading",
			filters={"parent": self.previous_shift},
			fields=["nozzle", "closing_elec_cash", "closing_elec_meter", "closing_man_meter", "segment_no"],
			order_by="segment_no desc",
		)
		prev_closing: dict[str, object] = {}
		for r in prev_readings:
			if r.nozzle not in prev_closing:
				prev_closing[r.nozzle] = r
		problems = []
		for row in self.meter_readings:
			if int(row.segment_no or 1) != 1 or not row.nozzle:
				continue
			prev = prev_closing.get(row.nozzle)
			if not prev:
				continue
			if row.rec_elec_cash and flt(row.opening_elec_cash, 3) != flt(prev.closing_elec_cash, 3):
				problems.append(_("nozzle {0} e-cash").format(row.nozzle))
			if row.rec_elec_meter and flt(row.opening_elec_meter, 3) != flt(prev.closing_elec_meter, 3):
				problems.append(_("nozzle {0} e-vol").format(row.nozzle))
			if row.rec_man_meter and flt(row.opening_man_meter, 3) != flt(prev.closing_man_meter, 3):
				problems.append(_("nozzle {0} m-vol").format(row.nozzle))
		if problems:
			items.append(
				{
					"code": FMS_S102,
					"severity": "blocking",
					"area": _("Meters"),
					"message": _("[{0}] Opening reading does not match previous closing on {1}.").format(
						FMS_S102, ", ".join(problems)
					),
					"fix": _("Re-fetch openings or check the previous shift."),
					"tab": "tab_meters",
					"table": "meter_readings",
				}
			)

	def _gate_tank_dips_required(self, items: list[dict]) -> None:
		"""FMS-S103: every tank requiring a dip has one."""
		if not self.shift_template:
			return
		dips_required = bool(
			frappe.db.get_value("Forecourt Shift Template", self.shift_template, "dips_required")
		)
		if not dips_required:
			return
		missing = [row.tank for row in self.tank_dips if not flt(row.dip_l) and not flt(row.dip_mm)]
		if missing:
			items.append(
				{
					"code": FMS_S103,
					"severity": "blocking",
					"area": _("Tanks"),
					"message": _("[{0}] Tanks have no closing dip: {1}.").format(
						FMS_S103, ", ".join(missing)
					),
					"fix": _("Enter the closing dip."),
					"tab": "tab_tanks",
					"table": "tank_dips",
				}
			)

	def _gate_nozzle_cashier(self, items: list[dict]) -> None:
		"""FMS-S104: every nozzle reading row must have a cashier assigned."""
		missing = [row.nozzle for row in self.meter_readings if not row.cashier]
		if missing:
			items.append(
				{
					"code": FMS_S104,
					"severity": "blocking",
					"area": _("Meters"),
					"message": _("[{0}] Nozzle reading rows have no cashier: {1}.").format(
						FMS_S104, ", ".join(missing)
					),
					"fix": _("Assign each reading row to a cashier."),
					"tab": "tab_meters",
					"table": "meter_readings",
				}
			)

	def _gate_credit_volume(self, items: list[dict]) -> None:
		"""FMS-S108: credit litres per product must not exceed metered litres."""
		credit_by_item: dict[str, float] = defaultdict(float)
		for row in self.credit_sales:
			if row.item:
				credit_by_item[row.item] += flt(row.qty)
		metered_by_item: dict[str, float] = defaultdict(float)
		for row in self.meter_readings:
			if row.item:
				metered_by_item[row.item] += flt(row.net_volume_l)
		problems = []
		for item, credit_qty in credit_by_item.items():
			metered = metered_by_item.get(item, 0.0)
			if flt(credit_qty, 3) > flt(metered, 3):
				problems.append(
					_("{0} (credit {1} L, metered {2} L)").format(item, flt(credit_qty, 3), flt(metered, 3))
				)
		if problems:
			items.append(
				{
					"code": FMS_S108,
					"severity": "blocking",
					"area": _("Credit"),
					"message": _("[{0}] Credit litres exceed metered litres for {1}.").format(
						FMS_S108, "; ".join(problems)
					),
					"fix": _("Check slips and meter readings."),
					"tab": "tab_credit",
					"table": "credit_sales",
				}
			)

	def _gate_expenses(self, items: list[dict]) -> None:
		"""FMS-S109: expense collections need a type and must be within the per-expense limit."""
		problems = []
		for row in self.collections:
			if row.collection_type != "Expense":
				continue
			if not row.expense_type:
				problems.append(_("Row {0}: missing expense type.").format(row.idx))
				continue
			et = frappe.get_cached_doc("Expense Type", row.expense_type)
			max_per_line = flt(et.max_per_line or 0)
			if max_per_line and flt(row.amount) > max_per_line:
				problems.append(
					_("Row {0}: amount {1} exceeds the {2} limit of {3}.").format(
						row.idx, flt(row.amount, 2), row.expense_type, max_per_line
					)
				)
		if problems:
			items.append(
				{
					"code": FMS_S109,
					"severity": "blocking",
					"area": _("Cash"),
					"message": _("[{0}] {1}").format(FMS_S109, " ".join(problems)),
					"fix": _("Add expense type or reduce amount to within the limit."),
					"tab": "tab_cashiers",
					"table": "collections",
				}
			)

	def _gate_no_overlap(self, items: list[dict]) -> None:
		"""FMS-S110: shift window must not overlap another submitted shift at this station."""
		if not self.station or not self.shift_start or not self.shift_end:
			return
		overlapping = _overlapping_submitted_shift(self)
		if overlapping:
			items.append(
				{
					"code": FMS_S110,
					"severity": "blocking",
					"area": _("Shift"),
					"message": _("[{0}] Shift window overlaps shift {1} at this station.").format(
						FMS_S110, overlapping
					),
					"fix": _("Fix the date or template."),
					"tab": None,
					"table": None,
				}
			)

	def _gate_feed_entries(self, items: list[dict]) -> None:
		"""FMS-S111: all payment feed entries in the shift window must be matched (J04)."""
		if not frappe.db.exists("DocType", "Payment Feed Entry"):
			return
		if not (self.station and self.shift_start and self.shift_end):
			return
		unmatched = frappe.db.count(
			"Payment Feed Entry",
			{
				"station": self.station,
				"status": "Unmatched",
				"transaction_time": ["between", [self.shift_start, self.shift_end]],
			},
		)
		if unmatched:
			items.append(
				{
					"code": FMS_S111,
					"severity": "blocking",
					"area": _("Collections"),
					"message": _("[{0}] {1} payment feed entries in the shift window are Unmatched.").format(
						FMS_S111, unmatched
					),
					"fix": _("Assign or ignore them before closing."),
					"tab": "tab_cashiers",
					"table": "collections",
				}
			)

	def _gate_test_volume(self, items: list[dict]) -> None:
		"""FMS-S115: test volume per nozzle must not exceed the nozzle's per-shift limit (D29)."""
		problems = []
		for row in self.meter_readings:
			if not row.nozzle or not flt(row.test_volume_l):
				continue
			max_test = flt(frappe.db.get_value("Nozzle", row.nozzle, "max_test_volume_l") or 0)
			if max_test and flt(row.test_volume_l, 3) > max_test:
				problems.append(
					_("nozzle {0} ({1} L > limit {2} L)").format(
						row.nozzle, flt(row.test_volume_l, 3), max_test
					)
				)
		if problems:
			items.append(
				{
					"code": FMS_S115,
					"severity": "blocking",
					"area": _("Meters"),
					"message": _("[{0}] Test volume exceeds nozzle limit on {1}.").format(
						FMS_S115, "; ".join(problems)
					),
					"fix": _("Correct the test volume."),
					"tab": "tab_meters",
					"table": "meter_readings",
				}
			)

	# ------------------------------------------------------------------ F04 / F06 / F07 / F10 / F11 existing gates (structured)

	def _gate_drift_reason(self, items: list[dict]) -> None:
		settings = frappe.get_cached_doc("Forecourt Settings")
		if not getattr(settings, "drift_requires_reason", True):
			return
		missing = [row.nozzle for row in self.meter_readings if row.drift_breach and not row.drift_reason]
		if missing:
			items.append(
				{
					"code": FMS_W103,
					"severity": "attention",
					"area": _("Meters"),
					"message": _("[{0}] Drift beyond tolerance on {1}.").format(FMS_W103, ", ".join(missing)),
					"fix": _("Record the drift reason before closing."),
					"tab": "tab_meters",
					"table": "meter_readings",
				}
			)

	def _gate_no_draft_own_use(self, items: list[dict]) -> None:
		"""FMS-S113: no draft Fuel Own Use entry may exist inside the shift window."""
		if not (self.station and self.shift_start and self.shift_end):
			return
		start_dt = get_datetime(self.shift_start)
		end_dt = get_datetime(self.shift_end)
		start_date = start_dt.date() if hasattr(start_dt, "date") else start_dt
		end_date = end_dt.date() if hasattr(end_dt, "date") else end_dt
		drafts = frappe.get_all(
			"Stock Entry",
			filters={
				"station": self.station,
				"stock_entry_type": "Fuel Own Use",
				"docstatus": 0,
				"posting_date": ["between", [str(start_date), str(end_date)]],
			},
			fields=["name", "posting_date", "posting_time"],
		)
		blocking = [
			e.name
			for e in drafts
			if start_dt <= get_datetime(f"{e.posting_date} {e.posting_time or '00:00:00'}") < end_dt
		]
		if blocking:
			items.append(
				{
					"code": FMS_S113,
					"severity": "blocking",
					"area": _("Tanks"),
					"message": _("[{0}] Draft Fuel Own Use entries in the shift window: {1}.").format(
						FMS_S113, ", ".join(blocking)
					),
					"fix": _("Submit or delete them."),
					"tab": "tab_tanks",
					"table": None,
				}
			)

	def _gate_segment_readings(self, items: list[dict]) -> None:
		"""FMS-S112: every price segment must have closing meter readings."""
		missing = []
		for price_row in self.prices:
			item = price_row.item
			seg = int(price_row.segment_no or 1)
			has_reading = any(
				r.item == item
				and int(r.segment_no or 1) == seg
				and (r.closing_elec_cash or r.closing_elec_meter or r.closing_man_meter)
				for r in self.meter_readings
			)
			if not has_reading:
				missing.append(f"{item} seg {seg}")
		if missing:
			items.append(
				{
					"code": FMS_S112,
					"severity": "blocking",
					"area": _("Meters"),
					"message": _("[{0}] Missing meter readings for {1}.").format(
						FMS_S112, ", ".join(missing)
					),
					"fix": _("Enter readings for all price segments."),
					"tab": "tab_meters",
					"table": "meter_readings",
				}
			)

	def _gate_credit_over_limit(self, items: list[dict]) -> None:
		"""FMS-S107: over-limit credit sales must be approved."""
		blocking = [
			f"{r.customer} slip {r.slip_no}"
			for r in self.credit_sales
			if r.over_limit and not r.over_limit_approved_by
		]
		if blocking:
			items.append(
				{
					"code": FMS_S107,
					"severity": "blocking",
					"area": _("Credit"),
					"message": _("[{0}] Over-limit credit sales require approval: {1}.").format(
						FMS_S107, ", ".join(blocking)
					),
					"fix": _("Get over-limit approval."),
					"tab": "tab_credit",
					"table": "credit_sales",
				}
			)

	def _gate_collection_refs(self, items: list[dict]) -> None:
		"""FMS-S114: mobile money and card collections require unique references per provider (site-wide)."""
		seen: dict[str, str] = {}
		mobile_card: list[tuple[str, str, int]] = []  # (provider, reference, idx)
		problems = []
		for row in self.collections:
			if row.collection_type not in ("Mobile Money", "Card"):
				continue
			if not row.reference:
				problems.append(
					_("Row {0}: {1} collection missing reference.").format(row.idx, row.collection_type)
				)
				continue
			key = f"{row.provider or ''}:{row.reference}"
			if key in seen:
				problems.append(
					_("Row {0}: reference {1} already used in row {2}.").format(
						row.idx, row.reference, seen[key]
					)
				)
			else:
				seen[key] = str(row.idx)
				mobile_card.append((row.provider or "", row.reference, row.idx))

		# Cross-shift check: reference must be unique per provider across the site
		if mobile_card:
			ref_list = [r for _, r, _ in mobile_card]
			existing = frappe.get_all(
				"Shift Collection",
				filters={"parent": ["!=", self.name or ""], "reference": ["in", ref_list]},
				fields=["parent", "reference", "provider"],
			)
			existing_map: dict[tuple, str] = {(e.provider, e.reference): e.parent for e in existing}
			for provider, ref, idx in mobile_card:
				other_shift = existing_map.get((provider, ref))
				if other_shift:
					problems.append(
						_("Row {0}: reference {1} is already used in shift {2}.").format(
							idx, ref, other_shift
						)
					)

		if problems:
			items.append(
				{
					"code": FMS_S114,
					"severity": "blocking",
					"area": _("Collections"),
					"message": _("[{0}] {1}").format(FMS_S114, " ".join(problems)),
					"fix": _("Remove duplicate references."),
					"tab": "tab_cashiers",
					"table": "collections",
				}
			)

	def _gate_cashier_resolved(self, items: list[dict]) -> None:
		"""FMS-S105: every cashier with a non-zero difference must have a resolution line."""
		unresolved = [
			row.cashier for row in self.cashiers if flt(row.difference, 2) != 0 and not row.resolved
		]
		if unresolved:
			items.append(
				{
					"code": FMS_S105,
					"severity": "blocking",
					"area": _("Cashiers"),
					"message": _("[{0}] Unresolved cashier differences for {1}.").format(
						FMS_S105, ", ".join(unresolved)
					),
					"fix": _("Add a resolution line before closing."),
					"tab": "tab_cashiers",
					"table": "cashiers",
				}
			)

	def _gate_tank_variance_approved(self, items: list[dict]) -> None:
		"""FMS-S106: tank variances outside tolerance need a reason; above approval threshold, approval."""
		problems = []
		for row in self.tank_dips:
			if row.within_tolerance:
				continue
			if not row.reason:
				problems.append(_("Tank {0}: variance outside tolerance has no reason.").format(row.tank))
			elif row.needs_approval and not row.approved_by:
				problems.append(
					_("Tank {0}: variance above approval threshold is not approved.").format(row.tank)
				)
		if problems:
			items.append(
				{
					"code": FMS_S106,
					"severity": "blocking",
					"area": _("Tanks"),
					"message": _("[{0}] {1}").format(FMS_S106, " ".join(problems)),
					"fix": _("Add a resolution line or get approval."),
					"tab": "tab_tanks",
					"table": "tank_dips",
				}
			)

	# ------------------------------------------------------------------ F08 helpers

	def _compute_credit_sale_rates(self) -> None:
		"""Set rate and amount on credit sale rows from the shift's price segments.

		When sold_at is not recorded, fall back to shift_start so the row always
		gets a rate instead of silently leaving rate = 0.
		"""
		for row in self.credit_sales:
			if not row.item:
				continue
			# Use sold_at when available; fall back to shift_start for walk-up entries
			at_dt = get_datetime(row.sold_at) if row.sold_at else get_datetime(self.shift_start)
			if not at_dt:
				continue
			rate = self._get_segment_price(row.item, at_dt)
			if rate:
				row.rate = flt(rate)
				row.amount = flt(flt(row.qty) * row.rate, 2)

	def _get_segment_price(self, item: str, at_dt) -> float | None:
		for price_row in self.prices:
			if price_row.item != item:
				continue
			eff_from = get_datetime(price_row.effective_from) if price_row.effective_from else None
			eff_to = get_datetime(price_row.effective_to) if price_row.effective_to else None
			if eff_from and at_dt < eff_from:
				continue
			if eff_to and at_dt >= eff_to:
				continue
			return flt(price_row.price)
		return None

	def _flag_credit_over_limit(self) -> None:
		"""Flag credit sale rows where vehicle monthly litre limit would be exceeded."""
		if not self.shift_date:
			return
		# Sum litres per vehicle per item for this shift
		shift_vol: dict[tuple, float] = defaultdict(float)
		for row in self.credit_sales:
			if row.vehicle and row.item:
				shift_vol[(row.vehicle, row.item)] += flt(row.qty)

		for row in self.credit_sales:
			if not row.vehicle:
				row.over_limit = 0
				continue
			vehicle = frappe.get_cached_doc("Customer Vehicle", row.vehicle)
			monthly_limit = flt(getattr(vehicle, "monthly_limit_l", 0))
			if not monthly_limit:
				row.over_limit = 0
				continue
			# Sum all credit sales for this vehicle and item this calendar month
			from frappe.utils import get_first_day, get_last_day

			month_start = get_first_day(self.shift_date)
			month_end = get_last_day(self.shift_date)
			prev_qty = flt(
				frappe.db.sql(
					"""
					SELECT SUM(cs.qty)
					FROM `tabShift Credit Sale` cs
					JOIN `tabForecourt Shift` sh ON sh.name = cs.parent
					WHERE cs.vehicle = %s AND cs.item = %s
					  AND sh.shift_date BETWEEN %s AND %s
					  AND sh.docstatus = 1 AND sh.name != %s
					""",
					(row.vehicle, row.item, month_start, month_end, self.name or ""),
				)[0][0]
				or 0
			)
			total = prev_qty + shift_vol.get((row.vehicle, row.item), 0.0)
			row.over_limit = int(total > monthly_limit)

	# ------------------------------------------------------------------ F09 helpers

	def _pull_pos_items(self) -> None:
		"""Pull submitted POS Invoices/POS Sales Invoices in the window as read-only item_sales rows."""
		if not (self.station and self.shift_start and self.shift_end):
			return
		# Build cashier → employee map (Employee.user_id → Employee.name)
		cashier_employees = {row.cashier for row in self.cashiers if row.cashier}
		if not cashier_employees:
			return
		user_to_employee: dict[str, str] = {}
		for emp in frappe.get_all(
			"Employee",
			filters={"name": ["in", list(cashier_employees)]},
			fields=["name", "user_id"],
		):
			if emp.user_id:
				user_to_employee[emp.user_id] = emp.name

		start_dt = get_datetime(self.shift_start)
		end_dt = get_datetime(self.shift_end)
		start_date = start_dt.date() if hasattr(start_dt, "date") else start_dt
		end_date = end_dt.date() if hasattr(end_dt, "date") else end_dt

		# Remove previously pulled POS rows so we can re-pull cleanly
		self.item_sales = [r for r in self.item_sales if not r.pos_invoice]

		for doctype in ("POS Invoice", "Sales Invoice"):
			filters = {
				"docstatus": 1,
				"posting_date": ["between", [str(start_date), str(end_date)]],
			}
			if doctype == "Sales Invoice":
				filters["is_pos"] = 1
			invoices = frappe.get_all(
				doctype,
				filters=filters,
				fields=["name", "owner", "posting_date", "posting_time"],
			)
			for inv in invoices:
				posting_dt = get_datetime(f"{inv.posting_date} {inv.posting_time or '00:00:00'}")
				if not (start_dt <= posting_dt < end_dt):
					continue
				cashier = user_to_employee.get(inv.owner)
				if not cashier:
					continue
				# Pull non-fuel items
				items = frappe.get_all(
					f"{doctype} Item",
					filters={"parent": inv.name, "fms_is_fuel": 0}
					if doctype == "POS Invoice"
					else {"parent": inv.name},
					fields=["item_code", "qty", "rate", "amount"],
				)
				for item_row in items:
					self.append(
						"item_sales",
						{
							"cashier": cashier,
							"item": item_row.item_code,
							"qty": flt(item_row.qty),
							"rate": flt(item_row.rate),
							"amount": flt(item_row.amount),
							"pos_doctype": doctype,
							"pos_invoice": inv.name,
						},
					)

	# ------------------------------------------------------------------ F03 / F05 / F06 / F08 / F09 / F10 / F11 / F17
	def validate(self) -> None:
		self._guard_abandoned()  # FMS-S122
		self._protect_child_rows()  # FMS-S121/S123/S124
		self._compute_item_sale_amounts()
		self._pull_own_use_for_nozzles()  # F06
		self._compute_meter_rows()
		self._compute_credit_sale_rates()  # F08
		self._flag_credit_over_limit()  # F08
		self._pull_pos_items()  # F09
		self._compute_dip_volumes()  # F05
		self._pull_grn_receipts()  # F05
		self._pull_own_use_for_tanks()  # F05
		self._compute_tank_dip_rows()
		self._propagate_tank_resolution_reasons()  # BUG-05
		self._sync_cashier_rows()  # BUG-03
		self._compute_cashier_rows()
		self._compute_resolution_approval()  # F11
		self._set_approval_state()  # I03
		self._update_cashier_resolved()  # F11
		self._update_status()  # F-REC
		self._compute_parent_totals()
		self._build_posting_summary()  # F17

	# ------------------------------------------------------------------ F11 helpers

	def _compute_resolution_approval(self) -> None:
		"""Set needs_approval on resolution rows based on write-off and variance thresholds."""
		settings = frappe.get_cached_doc("Forecourt Company Settings", self.company)
		small_pct = flt(getattr(settings, "small_difference_pct", 0.1) or 0.1) / 100.0
		small_amt = flt(getattr(settings, "small_difference_amount", 0.0) or 0.0)
		tol_pct = flt(getattr(settings, "tank_tolerance_pct", 0.5) or 0.5) / 100.0
		approval_mult = flt(getattr(settings, "approval_multiplier", 2.0) or 2.0)

		cashier_expected: dict[str, float] = {c.cashier: flt(c.expected) for c in self.cashiers}
		tank_sales: dict[str, float] = {t.tank: flt(t.sales_l) for t in self.tank_dips}

		for row in self.resolutions:
			row.needs_approval = 0
			if row.action == "Write off" and flt(row.amount):
				expected = cashier_expected.get(row.cashier or "", 0.0)
				limit = max(small_pct * expected, small_amt) if expected else small_amt
				if flt(row.amount) > limit:
					row.needs_approval = 1
			elif row.action == "Accept variance" and row.tank:
				sales_l = tank_sales.get(row.tank, 0.0)
				approval_threshold = tol_pct * approval_mult * sales_l
				if sales_l and abs(flt(row.volume_l)) > approval_threshold:
					row.needs_approval = 1

	def _update_cashier_resolved(self) -> None:
		"""Set resolved=1 on cashier rows whose difference is fully covered by resolution lines."""
		resolved_amount: dict[str, float] = defaultdict(float)
		for row in self.resolutions:
			if row.resolution_for == "Cashier" and row.cashier and flt(row.amount):
				resolved_amount[row.cashier] += flt(row.amount)

		for row in self.cashiers:
			diff = flt(row.difference, 2)
			if diff == 0.0:
				row.resolved = 1
			elif flt(resolved_amount.get(row.cashier, 0.0), 2) >= abs(diff):
				row.resolved = 1
			else:
				row.resolved = 0

	# ------------------------------------------------------------------ I03

	def _set_approval_state(self) -> None:
		"""Drive approval_state from resolution rows (design guide 6.2, D19).

		'Not Required' when no resolution needs approval.
		'Pending Approval' when any does, unless already Approved — in which case reset
		only if the approval-relevant data changed since last save.
		"""
		needs = any(flt(r.needs_approval) for r in self.resolutions)
		if not needs:
			self.approval_state = "Not Required"
			return
		if self.approval_state == "Approved":
			old = self.get_doc_before_save()
			if old and self._approval_data_changed(old):
				self.approval_state = "Pending Approval"
		elif self.approval_state not in ("Pending Approval", "Rejected"):
			self.approval_state = "Pending Approval"

	def _approval_data_changed(self, old: "ForecourtShift") -> bool:
		"""True if any approval-relevant resolution field changed since last save."""
		old_rows = {r.name: r for r in old.resolutions}
		if len(self.resolutions) != len(old.resolutions):
			return True
		for row in self.resolutions:
			o = old_rows.get(row.name)
			if not o:
				return True
			if (
				flt(row.amount, 2) != flt(o.amount, 2)
				or flt(row.volume_l, 3) != flt(o.volume_l, 3)
				or (row.reason or "") != (o.reason or "")
				or (row.action or "") != (o.action or "")
			):
				return True
		return False

	# ------------------------------------------------------------------ F-REC: reconcile lifecycle

	def _update_status(self) -> None:
		"""Auto-advance Open → Counting once closing meters and a cash count row exist."""
		if self.status != "Open":
			return
		has_closing = any(
			(row.closing_elec_cash or row.closing_elec_meter or row.closing_man_meter)
			for row in self.meter_readings
		)
		if has_closing and self.cash_counts:
			self.status = "Counting"

	def _gate_tank_dips_explained(self, items: list[dict]) -> None:
		"""Reconcile gate: tank variances outside tolerance need a reason. Approval pending is OK."""
		missing = [row.tank for row in self.tank_dips if not row.within_tolerance and not row.reason]
		if missing:
			items.append(
				{
					"code": FMS_S106,
					"severity": "blocking",
					"area": _("Tanks"),
					"message": _("[{0}] Tank {1} has variance outside tolerance with no reason.").format(
						FMS_S106, ", ".join(missing)
					),
					"fix": _("Add a resolution line."),
					"tab": "tab_tanks",
					"table": "tank_dips",
				}
			)

	def get_reconcile_blockers(self) -> list[str]:
		"""Return blocker list for reconcile. Approval-pending resolutions are NOT blockers here."""
		items: list[dict] = []
		self._gate_nozzle_readings(items)
		self._gate_cashier_resolved(items)
		self._gate_tank_dips_required(items)
		self._gate_drift_reason(items)
		self._gate_credit_over_limit(items)
		self._gate_credit_volume(items)
		self._gate_tank_dips_explained(items)
		return [f"{i['message']} {i['fix']}".strip() for i in items]

	def get_close_readiness(self) -> dict:
		"""Return structured close-readiness (FMS-U06).

		Returns::

		    {
		        "state": "Blocked" | "Waiting" | "Attention" | "Ready",
		        "items": [
		            {
		                "code": str,  # e.g. "FMS-S101"
		                "severity": str,  # "blocking" | "waiting" | "attention"
		                "area": str,  # translated area label
		                "message": str,  # human-readable with code prefix
		                "fix": str,  # actionable instruction
		                "tab": str | None,  # fieldname of the tab to navigate to
		                "table": str | None,  # fieldname of the child table
		            },
		            ...,
		        ],
		    }
		"""
		items: list[dict] = []
		self._gate_nozzle_readings(items)
		self._gate_reading_continuity(items)
		self._gate_tank_dips_required(items)
		self._gate_nozzle_cashier(items)
		self._gate_drift_reason(items)
		self._gate_no_draft_own_use(items)
		self._gate_segment_readings(items)
		self._gate_credit_over_limit(items)
		self._gate_credit_volume(items)
		self._gate_expenses(items)
		self._gate_no_overlap(items)
		self._gate_feed_entries(items)
		self._gate_collection_refs(items)
		self._gate_cashier_resolved(items)
		self._gate_tank_variance_approved(items)
		self._gate_shift_approval(items)
		self._gate_test_volume(items)
		self._gate_previous_shift_open(items)  # BUG-06

		state = "Ready"
		for item in items:
			sev = item["severity"]
			if sev == "blocking":
				state = "Blocked"
				break
			if sev == "waiting" and state != "Blocked":
				state = "Waiting"
			if sev == "attention" and state not in ("Blocked", "Waiting"):
				state = "Attention"

		return {"state": state, "items": items}

	def _gate_previous_shift_open(self, items: list[dict]) -> None:
		"""Attention: previous shift at station is still a draft (BUG-06 / FMS-W104)."""
		if not self.previous_shift:
			return
		ps_docstatus = frappe.db.get_value("Forecourt Shift", self.previous_shift, "docstatus")
		if ps_docstatus == 0:
			items.append(
				{
					"code": FMS_W104,
					"severity": "attention",
					"area": _("Previous Shift"),
					"message": _(
						"[{0}] Previous shift {1} has not been submitted yet. "
						"Opening values for this shift may be provisional."
					).format(FMS_W104, self.previous_shift),
					"fix": _("Submit or discard the previous shift first."),
					"tab": None,
					"table": None,
				}
			)

	def reconcile(self) -> str:
		"""Run reconcile checks; set status to Reconciled or Pending Approval.

		Returns the new status string.  Called by the module-level
		``reconcile()`` whitelisted function so the JS can reach it via a
		full dotted path instead of the unreliable frm.call dict form.
		"""
		frappe.has_permission("Forecourt Shift", "write", self, throw=True)
		if self.docstatus != 0 or self.status not in ("Open", "Counting"):
			frappe.throw(_("Shift cannot be reconciled from status {0}.").format(self.status))
		blockers = self.get_reconcile_blockers()
		if blockers:
			frappe.throw(
				_("Cannot reconcile:") + "<br>" + "<br>".join(blockers),
				title=_("Reconcile Blocked"),
			)
		needs_approval = any(flt(r.needs_approval) and not r.approved_by for r in self.resolutions) or any(
			not row.within_tolerance and row.needs_approval and not row.approved_by for row in self.tank_dips
		)
		self.status = "Pending Approval" if needs_approval else "Reconciled"
		if needs_approval:
			self.approval_state = "Pending Approval"
		self.save()
		return self.status

	def _gate_shift_approval(self, items: list[dict]) -> None:
		"""FMS-S116: shift cannot close while approval_state is Pending Approval or Rejected."""
		if self.approval_state in ("Pending Approval", "Rejected"):
			items.append(
				{
					"code": FMS_S116,
					"severity": "waiting",
					"area": _("Approvals"),
					"message": _(
						"[{0}] Shift has write-offs or variances requiring area manager approval."
					).format(FMS_S116),
					"fix": _("Get approval before closing."),
					"tab": "tab_review",
					"table": "resolutions",
				}
			)

	# ------------------------------------------------------------------ F17

	def _build_posting_summary(self) -> None:
		"""Generate HTML for the posting_summary field on the Review tab."""
		from frappe.utils import fmt_money

		currency = frappe.db.get_value("Company", self.company, "default_currency") if self.company else ""

		def money(v: float) -> str:
			return fmt_money(v or 0, currency=currency)

		def vol(v: float, p: int = 3) -> str:
			return f"{flt(v or 0, p):,.{p}f}"

		parts: list[str] = []

		# Cashier balances
		parts.append(
			'<h6 style="margin:4px 0 2px;font-weight:bold">Cashier Balances</h6>'
			'<table class="table table-condensed" style="font-size:0.82em;margin:0 0 6px">'
			"<thead><tr><th>Cashier</th>"
			'<th class="text-right">Expected</th>'
			'<th class="text-right">Accounted</th>'
			'<th class="text-right">Difference</th></tr></thead><tbody>'
		)
		for c in self.cashiers:
			diff = flt(c.difference, 2)
			if diff < 0:
				dcell = f'<b style="color:#c00">{money(diff)}</b>'
			elif diff > 0:
				dcell = f'<b style="color:#c47800">{money(diff)}</b>'
			else:
				dcell = money(diff)
			parts.append(
				f"<tr><td>{frappe.utils.escape_html(c.cashier or '')}</td>"
				f'<td class="text-right">{money(c.expected)}</td>'
				f'<td class="text-right">{money(c.accounted)}</td>'
				f'<td class="text-right">{dcell}</td></tr>'
			)
		parts.append("</tbody></table>")

		# Tank reconciliation
		parts.append(
			'<h6 style="margin:4px 0 2px;font-weight:bold">Tank Reconciliation</h6>'
			'<table class="table table-condensed" style="font-size:0.82em;margin:0 0 6px">'
			"<thead><tr><th>Tank</th>"
			'<th class="text-right">Expected L</th>'
			'<th class="text-right">Dip L</th>'
			'<th class="text-right">Var L</th>'
			'<th class="text-right">Var%</th>'
			"<th>Status</th></tr></thead><tbody>"
		)
		for t in self.tank_dips:
			if t.within_tolerance:
				badge = (
					'<span style="background:#5cb85c;color:#fff;padding:1px 5px;border-radius:3px">OK</span>'
				)
			elif t.reason:
				badge = '<span style="background:#f0ad4e;color:#fff;padding:1px 5px;border-radius:3px">Explained</span>'
			else:
				badge = '<span style="background:#d9534f;color:#fff;padding:1px 5px;border-radius:3px">Review</span>'
			parts.append(
				f"<tr><td>{frappe.utils.escape_html(t.tank or '')}</td>"
				f'<td class="text-right">{vol(t.expected_l)}</td>'
				f'<td class="text-right">{vol(t.dip_l)}</td>'
				f'<td class="text-right">{vol(t.variance_l)}</td>'
				f'<td class="text-right">{flt(t.variance_pct, 2):.2f}%</td>'
				f"<td>{badge}</td></tr>"
			)
		parts.append("</tbody></table>")

		# Grand totals line
		parts.append(
			f'<p style="font-size:0.82em;margin:4px 0;line-height:1.8">'
			f"<b>Fuel:</b> {vol(self.total_fuel_volume)} L / {money(self.total_fuel_amount)}&emsp;"
			f"<b>Items:</b> {money(self.total_item_amount)}&emsp;"
			f"<b>Credit:</b> {money(self.total_credit)}&emsp;"
			f"<b>Mobile:</b> {money(self.total_mobile)}&emsp;"
			f"<b>Card:</b> {money(self.total_card)}&emsp;"
			f"<b>Cash:</b> {money(self.total_cash)}&emsp;"
			f"<b>Expenses:</b> {money(self.total_expenses)}&emsp;"
			f"<b>Total Difference:</b> {money(self.total_difference)}"
			f"</p>"
		)

		self.posting_summary = "\n".join(parts)

	# ------------------------------------------------------------------ F02
	def before_insert(self) -> None:
		"""Pre-fill the shift from the template and previous shift."""
		# Enforce one-draft-per-station.  create_shift() checks this via S116, but
		# a user can also click the standard Frappe + button — this gate catches that.
		if self.station:
			drafts = shift_openings.open_drafts(self.station)
			if drafts:
				frappe.throw(
					shift_openings.draft_conflict_message(self.station, drafts),
					title=_("Cannot Create Shift"),
				)
		self._find_previous_shift()
		self._snapshot_station_settings()
		self._compute_shift_window()
		overlapping = _overlapping_submitted_shift(self)
		if overlapping:
			frappe.throw(
				_("[{0}] Shift window overlaps shift {1} at this station. Fix the date or template.").format(
					FMS_S110, overlapping
				),
				title=_("Cannot Create Shift"),
			)
		self._create_price_rows()
		self._create_reading_rows()
		self._create_cashier_rows()
		self._create_tank_rows()
		self._apply_opening_balances()
		self._set_title()

	# ------------------------------------------------------------------ F03 helpers

	def _compute_item_sale_amounts(self) -> None:
		"""Amount is what the customer pays: tax-exclusive shop items are grossed up like the invoice."""
		from forecourt.posting.tax import invoice_rate

		on_date = str(get_datetime(self.shift_end).date()) if self.shift_end else None
		for row in self.item_sales:
			if row.pos_invoice or not row.item:
				row.amount = flt(flt(row.qty) * flt(row.rate), 2)
				continue
			rate = invoice_rate(row.item, flt(row.rate), self.company, on_date)
			row.amount = flt(flt(row.qty) * rate, 2)

	def _compute_meter_rows(self) -> None:
		for row in self.meter_readings:
			price = flt(row.price)
			if price <= 0:
				continue

			ecash = (
				calc_meters.MeterReading(
					opening=flt(row.opening_elec_cash),
					closing=flt(row.closing_elec_cash),
					rollover=bool(row.rollover_elec_cash),
					rollover_max=flt(frappe.db.get_value("Nozzle", row.nozzle, "ecash_max") or 0),
				)
				if row.rec_elec_cash and row.closing_elec_cash
				else None
			)
			evol = (
				calc_meters.MeterReading(
					opening=flt(row.opening_elec_meter),
					closing=flt(row.closing_elec_meter),
					rollover=bool(row.rollover_elec_meter),
					rollover_max=flt(frappe.db.get_value("Nozzle", row.nozzle, "evol_max") or 0),
				)
				if row.rec_elec_meter and row.closing_elec_meter
				else None
			)
			mvol = (
				calc_meters.MeterReading(
					opening=flt(row.opening_man_meter),
					closing=flt(row.closing_man_meter),
					rollover=bool(row.rollover_man_meter),
					rollover_max=flt(frappe.db.get_value("Nozzle", row.nozzle, "mvol_max") or 0),
				)
				if row.rec_man_meter and row.closing_man_meter
				else None
			)

			if not (ecash or evol or mvol):
				continue

			try:
				result = calc_meters.segment_sales(
					ecash=ecash,
					evol=evol,
					mvol=mvol,
					price=price,
					sales_basis=row.row_sales_basis or "Elec Cash",
				)
			except ValueError:
				continue

			row.basis_meter = result.basis
			row.basis_volume_l = flt(result.basis_litres, 3)
			test_l = flt(row.test_volume_l)
			own_use_l = flt(row.own_use_l)
			row.net_volume_l = flt(result.basis_litres - test_l - own_use_l, 3)
			row.amount = flt(row.net_volume_l * price, 2)

			# drift — only meaningful when both meters in a pair were recorded
			ecash_l = result.ecash_litres
			evol_l = result.evol_litres
			mvol_l = result.mvol_litres
			row.drift_ecash_evol_l = (
				flt(calc_drift.ecash_vs_evol(ecash_l, evol_l), 3)
				if (ecash is not None and evol is not None)
				else 0.0
			)
			row.drift_ecash_mvol_l = (
				flt(calc_drift.ecash_vs_mvol(ecash_l, mvol_l), 3)
				if (ecash is not None and mvol is not None)
				else 0.0
			)
			row.drift_evol_mvol_l = (
				flt(calc_drift.evol_vs_mvol(evol_l, mvol_l), 3)
				if (evol is not None and mvol is not None)
				else 0.0
			)

			max_drift = max(
				abs(row.drift_ecash_evol_l),
				abs(row.drift_ecash_mvol_l),
				abs(row.drift_evol_mvol_l),
			)
			settings = frappe.get_cached_doc("Forecourt Settings")
			tol_pct = flt(getattr(settings, "drift_tolerance_pct", 0.5) or 0.5)
			tol_l = flt(getattr(settings, "drift_tolerance_l", 2.0) or 2.0)
			row.drift_breach = int(
				not calc_drift.within_tolerance(max_drift, result.basis_litres, tol_pct, tol_l)
			)

	# ------------------------------------------------------------------ F06 helpers

	def _pull_own_use_for_nozzles(self) -> None:
		"""Pull submitted Fuel Own Use entries in shift window into meter_reading.own_use_l."""
		if not (self.station and self.shift_start and self.shift_end):
			return
		nozzles = {row.nozzle for row in self.meter_readings if row.nozzle}
		if not nozzles:
			return
		start_dt = get_datetime(self.shift_start)
		end_dt = get_datetime(self.shift_end)
		start_date = start_dt.date() if hasattr(start_dt, "date") else start_dt
		end_date = end_dt.date() if hasattr(end_dt, "date") else end_dt

		entries = frappe.get_all(
			"Stock Entry",
			filters={
				"station": self.station,
				"stock_entry_type": "Fuel Own Use",
				"docstatus": 1,
				"posting_date": ["between", [str(start_date), str(end_date)]],
			},
			fields=["name", "posting_date", "posting_time", "fms_nozzle"],
		)
		own_use: dict[str, float] = defaultdict(float)
		for entry in entries:
			if not entry.fms_nozzle or entry.fms_nozzle not in nozzles:
				continue
			posting_dt = get_datetime(f"{entry.posting_date} {entry.posting_time or '00:00:00'}")
			if not (start_dt <= posting_dt < end_dt):
				continue
			qty = flt(
				frappe.db.get_value(
					"Stock Entry Detail",
					{"parent": entry.name},
					"qty",
					order_by="idx asc",
				)
				or 0
			)
			own_use[entry.fms_nozzle] += qty

		for row in self.meter_readings:
			if row.nozzle in own_use:
				row.own_use_l = flt(own_use[row.nozzle], 3)

	# ------------------------------------------------------------------ F05 helpers

	def _compute_dip_volumes(self) -> None:
		"""Convert dip_mm to dip_l via calibration chart when dip_entry_mode is Chart."""
		for row in self.tank_dips:
			if row.dip_entry_mode != "Depth via calibration chart":
				continue
			chart = frappe.db.get_value(
				"Tank Calibration Chart",
				{"tank": row.tank, "valid_from": ["<=", self.shift_date or frappe.utils.today()]},
				fieldname=["name", "max_depth_mm", "max_volume_l"],
				order_by="valid_from desc",
				as_dict=True,
			)
			if not chart:
				continue
			rows_raw = frappe.get_all(
				"Tank Calibration Row",
				filters={"parent": chart.name, "parentfield": "rows"},
				fields=["depth_mm", "volume_l"],
				order_by="depth_mm asc",
			)
			water_rows_raw = frappe.get_all(
				"Tank Calibration Row",
				filters={"parent": chart.name, "parentfield": "water_rows"},
				fields=["depth_mm", "volume_l"],
				order_by="depth_mm asc",
			)
			chart_rows = [(flt(r.depth_mm), flt(r.volume_l)) for r in rows_raw]
			water_chart = [(flt(r.depth_mm), flt(r.volume_l)) for r in water_rows_raw]
			if chart_rows and row.dip_mm:
				try:
					row.dip_l = flt(calc_calibration.interpolate(flt(row.dip_mm), chart_rows), 3)
				except ValueError:
					pass
			if water_chart and row.water_mm:
				try:
					row.water_l = flt(calc_calibration.interpolate(flt(row.water_mm), water_chart), 3)
				except ValueError:
					pass

	def _pull_grn_receipts(self) -> None:
		"""Pull received_l from submitted GRNs in the shift window per tank."""
		if not (self.station and self.shift_start and self.shift_end):
			return
		tanks = {row.tank for row in self.tank_dips}
		if not tanks:
			return
		from datetime import date

		start_dt = get_datetime(self.shift_start)
		end_dt = get_datetime(self.shift_end)
		start_date = start_dt.date() if not isinstance(start_dt, date) else start_dt
		end_date = end_dt.date() if not isinstance(end_dt, date) else end_dt
		if hasattr(start_dt, "date"):
			start_date = start_dt.date()
		if hasattr(end_dt, "date"):
			end_date = end_dt.date()

		grns = frappe.get_all(
			"Purchase Receipt",
			filters={
				"station": self.station,
				"docstatus": 1,
				"posting_date": ["between", [str(start_date), str(end_date)]],
			},
			fields=["name", "posting_date", "posting_time"],
		)
		receipts: dict[str, float] = defaultdict(float)
		for grn in grns:
			posting_dt = get_datetime(f"{grn.posting_date} {grn.posting_time or '00:00:00'}")
			if start_dt <= posting_dt < end_dt:
				dip_rows = frappe.get_all(
					"GRN Delivery Dip",
					filters={"parent": grn.name, "tank": ["in", list(tanks)]},
					fields=["tank", "received_l"],
				)
				for dr in dip_rows:
					receipts[dr.tank] += flt(dr.received_l)
		for row in self.tank_dips:
			row.receipts_l = flt(receipts.get(row.tank, 0.0), 3)

	def _pull_own_use_for_tanks(self) -> None:
		"""Pull Fuel Own Use stock entries into tank_dip.own_use_l."""
		if not (self.station and self.shift_start and self.shift_end):
			return
		# Map warehouse → tank for this shift's tanks
		tank_to_warehouse: dict[str, str] = {}
		wh_to_tank: dict[str, str] = {}
		for row in self.tank_dips:
			wh = frappe.db.get_value("Fuel Tank", row.tank, "warehouse")
			if wh:
				tank_to_warehouse[row.tank] = wh
				wh_to_tank[wh] = row.tank
		if not wh_to_tank:
			return
		from datetime import date

		start_dt = get_datetime(self.shift_start)
		end_dt = get_datetime(self.shift_end)
		start_date = start_dt.date() if hasattr(start_dt, "date") else start_dt
		end_date = end_dt.date() if hasattr(end_dt, "date") else end_dt

		entries = frappe.get_all(
			"Stock Entry",
			filters={
				"station": self.station,
				"stock_entry_type": "Fuel Own Use",
				"docstatus": 1,
				"posting_date": ["between", [str(start_date), str(end_date)]],
			},
			fields=["name", "posting_date", "posting_time"],
		)
		own_use: dict[str, float] = defaultdict(float)
		for entry in entries:
			posting_dt = get_datetime(f"{entry.posting_date} {entry.posting_time or '00:00:00'}")
			if start_dt <= posting_dt < end_dt:
				items = frappe.get_all(
					"Stock Entry Detail",
					filters={"parent": entry.name, "s_warehouse": ["in", list(wh_to_tank.keys())]},
					fields=["s_warehouse", "qty"],
				)
				for item in items:
					tank = wh_to_tank.get(item.s_warehouse)
					if tank:
						own_use[tank] += flt(item.qty)
		for row in self.tank_dips:
			if row.tank in own_use:
				row.own_use_l = flt(own_use[row.tank], 3)

	def _compute_tank_dip_rows(self) -> None:
		# sum net_volume_l per tank from meter readings
		tank_sales: dict[str, float] = defaultdict(float)
		for row in self.meter_readings:
			if row.tank:
				tank_sales[row.tank] += flt(row.net_volume_l)

		for row in self.tank_dips:
			row.sales_l = flt(tank_sales.get(row.tank, 0.0), 3)

			rec = calc_reconciliation.TankReconciliation(
				opening_volume=flt(row.opening_l),
				receipts=flt(row.receipts_l),
				net_sales=flt(row.sales_l),
				own_use=flt(row.own_use_l),
				transfers=flt(row.transfers_l),
				closing_dip=flt(row.dip_l) if row.dip_l else None,
			)
			calc_reconciliation.reconcile(rec)
			row.expected_l = flt(rec.expected_closing, 3)
			if rec.variance is not None:
				row.variance_l = flt(rec.variance, 3)
				row.variance_pct = flt(rec.variance_pct or 0.0, 4)
				in_tol = calc_reconciliation.within_tolerance(rec.variance, flt(row.sales_l))
				row.within_tolerance = int(in_tol)
				row.needs_approval = int(not in_tol)
			# Set flag server-side so it is consistent after save/reload (BUG-05)
			if row.dip_l:
				if row.needs_approval:
					row.flag = "Approval"
				elif row.within_tolerance:
					row.flag = "Within"
				else:
					row.flag = "Outside"
			else:
				row.flag = ""

	def _compute_cashier_rows(self) -> None:
		# fuel_amount per cashier from meter readings
		fuel_amount: dict[str, float] = defaultdict(float)
		for row in self.meter_readings:
			if row.cashier:
				fuel_amount[row.cashier] += flt(row.amount)

		# item_amount per cashier from item_sales
		item_amount: dict[str, float] = defaultdict(float)
		for row in self.item_sales:
			if row.cashier:
				item_amount[row.cashier] += flt(row.amount)

		service_amount = service_totals(self.name)

		# credit per cashier from credit_sales
		credit: dict[str, float] = defaultdict(float)
		for row in self.credit_sales:
			if row.cashier:
				credit[row.cashier] += flt(row.amount)

		# cash per cashier from cash_counts
		cash_counted: dict[str, float] = defaultdict(float)
		for row in self.cash_counts:
			if row.cashier:
				cash_counted[row.cashier] += flt(row.base_amount or row.amount)

		# collections per cashier by type
		mobile: dict[str, float] = defaultdict(float)
		card: dict[str, float] = defaultdict(float)
		voucher: dict[str, float] = defaultdict(float)
		expenses: dict[str, float] = defaultdict(float)
		drops: dict[str, float] = defaultdict(float)
		debt_receipts: dict[str, float] = defaultdict(float)
		for row in self.collections:
			if not row.cashier:
				continue
			t = row.collection_type
			if t == "Mobile Money":
				mobile[row.cashier] += flt(row.amount)
			elif t == "Card":
				card[row.cashier] += flt(row.amount)
			elif t == "Voucher":
				voucher[row.cashier] += flt(row.amount)
			elif t == "Expense":
				expenses[row.cashier] += flt(row.amount)
			elif t == "Drop":
				drops[row.cashier] += flt(row.amount)
			elif t == "Debt Receipt":
				debt_receipts[row.cashier] += flt(row.amount)

		for row in self.cashiers:
			c = row.cashier
			row.fuel_amount = flt(fuel_amount.get(c, 0.0), 2)
			row.item_amount = flt(item_amount.get(c, 0.0), 2)
			row.service_amount = flt(service_amount.get(c, 0.0), 2)
			row.debt_receipts = flt(debt_receipts.get(c, 0.0), 2)
			row.cash_counted = flt(cash_counted.get(c, 0.0), 2)
			row.mobile = flt(mobile.get(c, 0.0), 2)
			row.card = flt(card.get(c, 0.0), 2)
			row.credit = flt(credit.get(c, 0.0), 2)
			row.voucher = flt(voucher.get(c, 0.0), 2)
			row.expenses = flt(expenses.get(c, 0.0), 2)
			row.drops = flt(drops.get(c, 0.0), 2)

			cb = calc_cashier.CashierBalance(
				fuel_amount=row.fuel_amount,
				item_amount=row.item_amount,
				service_amount=row.service_amount,
				debt_receipts=row.debt_receipts,
				cash=row.cash_counted,
				mobile=row.mobile,
				card=row.card,
				credit=row.credit,
				voucher=row.voucher,
				expenses=row.expenses,
				drops=row.drops,
				opening_float=flt(row.float_amount),
			)
			calc_cashier.balance(cb)
			row.expected = flt(cb.expected, 2)
			row.accounted = flt(cb.accounted, 2)
			row.difference = flt(cb.difference, 2)

	def _compute_parent_totals(self) -> None:
		self.total_fuel_volume = flt(sum(flt(r.net_volume_l) for r in self.meter_readings), 3)
		self.total_fuel_amount = flt(sum(flt(r.amount) for r in self.meter_readings), 2)
		self.total_item_amount = flt(sum(flt(r.amount) for r in self.item_sales), 2)
		self.total_service_amount = flt(sum(service_totals(self.name).values()), 2)
		self.total_credit = flt(sum(flt(r.amount) for r in self.credit_sales), 2)

		col_mobile = col_card = col_voucher = col_exp = col_drop = 0.0
		for row in self.collections:
			t = row.collection_type
			if t == "Mobile Money":
				col_mobile += flt(row.amount)
			elif t == "Card":
				col_card += flt(row.amount)
			elif t == "Voucher":
				col_voucher += flt(row.amount)
			elif t == "Expense":
				col_exp += flt(row.amount)
			elif t == "Drop":
				col_drop += flt(row.amount)

		self.total_mobile = flt(col_mobile, 2)
		self.total_card = flt(col_card, 2)
		self.total_cash = flt(sum(flt(r.cash_counted) for r in self.cashiers), 2)
		self.total_expenses = flt(col_exp, 2)
		self.total_difference = flt(sum(flt(r.difference) for r in self.cashiers), 2)
		self.total_tank_variance_l = flt(
			sum(flt(r.variance_l) for r in self.tank_dips if r.variance_l is not None), 3
		)

	# ------------------------------------------------------------------ F02 helpers

	def _find_previous_shift(self) -> None:
		self.previous_shift = shift_openings.latest_submitted_shift(self.station)

	def _create_cashier_rows(self) -> None:
		"""Create Shift Cashier rows from the template roster (BUG-03)."""
		if not self.shift_template:
			return
		if self.cashiers:
			return  # already populated (e.g. partial save before insert)
		tpl = frappe.get_cached_doc("Forecourt Shift Template", self.shift_template)
		for cashier_row in tpl.cashiers:
			if not cashier_row.cashier:
				continue
			self.append(
				"cashiers",
				{
					"cashier": cashier_row.cashier,
					"float_amount": flt(cashier_row.float_amount),
				},
			)

	def _sync_cashier_rows(self) -> None:
		"""Ensure every cashier referenced in meter_readings/collections/credit_sales
		has a Shift Cashier row (BUG-03).  Adds missing rows with zero float.
		"""
		present = {row.cashier for row in self.cashiers if row.cashier}
		referenced: set[str] = set()
		for row in self.meter_readings:
			if row.cashier:
				referenced.add(row.cashier)
		for row in self.collections:
			if row.cashier:
				referenced.add(row.cashier)
		for row in self.credit_sales:
			if row.cashier:
				referenced.add(row.cashier)
		for cashier in sorted(referenced - present):
			self.append("cashiers", {"cashier": cashier, "float_amount": 0.0})

	def _propagate_tank_resolution_reasons(self) -> None:
		"""Copy resolution reasons from Shift Resolution rows to Shift Tank Dip rows
		so the reconcile gate (_gate_tank_dips_explained) finds them (BUG-05).
		"""
		tank_reasons: dict[str, str] = {}
		for res in self.resolutions:
			if res.resolution_for == "Tank" and res.tank and res.reason:
				tank_reasons[res.tank] = res.reason
		for row in self.tank_dips:
			if row.tank in tank_reasons:
				row.reason = tank_reasons[row.tank]

	def _snapshot_station_settings(self) -> None:
		if not self.station:
			return
		station = frappe.get_cached_doc("Station", self.station)
		self.dip_entry_mode = getattr(station, "dip_entry_mode", None) or "Litres entered directly"
		self.sales_basis = getattr(station, "sales_basis", None) or "Elec Cash"
		self.price_change_mode = getattr(station, "price_change_mode", None) or "Latest price"
		self.record_elec_cash = int(getattr(station, "record_elec_cash", 1) or 1)
		self.record_elec_meter = int(getattr(station, "record_elec_meter", 0) or 0)
		self.record_man_meter = int(getattr(station, "record_man_meter", 0) or 0)

	def _compute_shift_window(self) -> None:
		if not self.shift_template or not self.shift_date:
			return
		tpl = frappe.get_cached_doc("Forecourt Shift Template", self.shift_template)
		from datetime import date, datetime, time, timedelta

		def _combine(d, t) -> datetime:
			if isinstance(d, str):
				d = date.fromisoformat(d)
			if isinstance(t, str):
				h, m, s = [*t.split(":"), "0"][:3]
				t = time(int(h), int(m), int(float(s)))
			elif isinstance(t, timedelta):
				total = int(t.total_seconds())
				t = time(total // 3600, (total % 3600) // 60, total % 60)
			return datetime(d.year, d.month, d.day, t.hour, t.minute, t.second)

		if not self.shift_start:
			self.shift_start = _combine(self.shift_date, tpl.start_time)
		end_dt = _combine(self.shift_date, tpl.end_time)
		start_dt = get_datetime(self.shift_start)
		# overnight: end <= start means end is the next day
		if end_dt <= start_dt:
			end_dt = end_dt + timedelta(days=1)
		if not self.shift_end:
			self.shift_end = end_dt

	def _create_price_rows(self) -> None:
		if not self.station:
			return
		station = frappe.get_cached_doc("Station", self.station)
		price_list = getattr(station, "price_list", None)
		if not price_list:
			return

		fuel_items = frappe.get_all(
			"Item",
			filters={"fms_is_fuel": 1},
			fields=["name"],
		)
		from frappe.query_builder import DocType as QBDocType

		ItemPrice = QBDocType("Item Price")
		ref_date = self.shift_date or frappe.utils.today()
		for fuel in fuel_items:
			rows = (
				frappe.qb.from_(ItemPrice)
				.select(ItemPrice.price_list_rate)
				.where(ItemPrice.item_code == fuel.name)
				.where(ItemPrice.price_list == price_list)
				.where(ItemPrice.selling == 1)
				.where((ItemPrice.valid_from.isnull()) | (ItemPrice.valid_from <= ref_date))
				.orderby(ItemPrice.valid_from, order=frappe.qb.desc)
				.limit(1)
				.run(as_dict=True)
			)
			price = flt(rows[0].price_list_rate) if rows else 0.0
			if price:
				self.append(
					"prices",
					{
						"item": fuel.name,
						"segment_no": 1,
						"price": flt(price),
						"effective_from": self.shift_start,
						"effective_to": None,
					},
				)

	def _meter_defaults(self, nozzle_name: str, station=None) -> dict:
		"""Recorded meters and sales basis for a nozzle: pump setting, then station, then defaults."""
		nozzle = frappe.get_cached_doc("Nozzle", nozzle_name)
		pump = frappe.get_cached_doc("Pump", nozzle.pump) if nozzle.pump else None
		# Pump meter settings count only when the pump overrides the station; a stored
		# default "Elec Cash" on a non-overriding pump must not mask the station basis.
		if pump and not pump.meters_override:
			pump = None
		if station is None and self.station:
			station = frappe.get_cached_doc("Station", self.station)

		def flag(field: str, default: int) -> int:
			return int(
				(getattr(pump, field, None) if pump else None)
				or (getattr(station, field, default) or default)
			)

		return {
			"rec_elec_cash": flag("record_elec_cash", 1) or 1,
			"rec_elec_meter": flag("record_elec_meter", 0),
			"rec_man_meter": flag("record_man_meter", 0),
			"row_sales_basis": (
				(getattr(pump, "sales_basis", None) if pump else None)
				or (getattr(station, "sales_basis", None) if station else None)
				or "Elec Cash"
			),
		}

	def _complete_supplied_meter_rows(self) -> None:
		"""Insert only: give rows supplied by an API caller their segment and sales basis."""
		for row in self.meter_readings:
			if not row.nozzle:
				continue
			defaults = self._meter_defaults(row.nozzle)
			nozzle = frappe.get_cached_doc("Nozzle", row.nozzle)
			row.tank = row.tank or nozzle.tank
			row.item = row.item or nozzle.item
			if not row.segment_no:
				row.segment_no = 1
			if not flt(row.price) and row.item:
				row.price = flt(self._get_price_for_item(row.item))
			if not row.row_sales_basis:
				row.row_sales_basis = defaults["row_sales_basis"]
			if not (row.rec_elec_cash or row.rec_elec_meter or row.rec_man_meter):
				for key in ("rec_elec_cash", "rec_elec_meter", "rec_man_meter"):
					row.set(key, defaults[key])

	def _create_reading_rows(self) -> None:
		"""Create one Shift Meter Reading row per nozzle from the template."""
		self._complete_supplied_meter_rows()
		if not self.shift_template:
			return
		tpl = frappe.get_cached_doc("Forecourt Shift Template", self.shift_template)
		station = frappe.get_cached_doc("Station", self.station) if self.station else None
		supplied = {r.nozzle for r in self.meter_readings if r.nozzle and (r.segment_no or 1) == 1}

		for nozzle_row in tpl.nozzle_assignments:
			if nozzle_row.nozzle in supplied:
				continue
			nozzle = frappe.get_cached_doc("Nozzle", nozzle_row.nozzle)
			defaults = self._meter_defaults(nozzle_row.nozzle, station)
			rec_ecash = defaults["rec_elec_cash"]
			rec_evol = defaults["rec_elec_meter"]
			rec_mvol = defaults["rec_man_meter"]
			sales_basis = defaults["row_sales_basis"]

			price = self._get_price_for_item(nozzle.item) if nozzle.item else None
			opening = shift_openings.nozzle_openings(nozzle_row.nozzle, self.previous_shift)

			self.append(
				"meter_readings",
				{
					"nozzle": nozzle_row.nozzle,
					"tank": nozzle.tank,
					"item": nozzle.item,
					"cashier": nozzle_row.cashier,
					"attendant": nozzle_row.attendant,
					"segment_no": 1,
					"price": flt(price) if price else 0.0,
					"rec_elec_cash": rec_ecash,
					"rec_elec_meter": rec_evol,
					"rec_man_meter": rec_mvol,
					"row_sales_basis": sales_basis,
					**opening,
					# Pre-fill closing = opening so a nozzle with no sales this shift
					# needs no data entry; clerk only changes if something was dispensed.
					"closing_elec_cash": opening["opening_elec_cash"],
					"closing_elec_meter": opening["opening_elec_meter"],
					"closing_man_meter": opening["opening_man_meter"],
					"source": "Manual",
				},
			)

	def _create_tank_rows(self) -> None:
		"""Create one Shift Tank Dip row per active tank at the station."""
		if not self.station:
			return
		tanks = frappe.get_all(
			"Fuel Tank",
			filters={"station": self.station, "status": "Active"},
			fields=["name", "item", "dip_entry_mode", "opening_dip_l"],
			order_by="name asc",
		)
		station = frappe.get_cached_doc("Station", self.station)
		station_dip_mode = (
			getattr(station, "dip_entry_mode", "Litres entered directly") or "Litres entered directly"
		)

		for tank in tanks:
			dip_mode = tank.dip_entry_mode or station_dip_mode
			opening_l = shift_openings.tank_opening(tank.name, self.previous_shift)

			self.append(
				"tank_dips",
				{
					"tank": tank.name,
					"item": tank.item,
					"dip_entry_mode": dip_mode,
					"opening_l": flt(opening_l),
					# Pre-fill closing dip = opening so an idle tank (no receipts, no
					# sales) validates without manual entry; clerk replaces with actual
					# measured dip when activity occurred.
					"dip_l": flt(opening_l),
					"source": "Manual",
				},
			)

	def _apply_opening_balances(self) -> None:
		"""Force every segment-1 meter opening and every tank opening to the authoritative source.

		Runs on insert only, so rows supplied by an API caller cannot carry arbitrary openings.
		"""
		for row in self.meter_readings:
			if row.nozzle and (row.segment_no or 1) == 1:
				for key, value in shift_openings.nozzle_openings(row.nozzle, self.previous_shift).items():
					setattr(row, key, value)
		for row in self.tank_dips:
			if row.tank:
				row.opening_l = shift_openings.tank_opening(row.tank, self.previous_shift)

	def _guard_abandoned(self) -> None:
		"""FMS-S122: an abandoned draft is frozen; Abandoned can only be set by abandon_draft()."""
		before = None if self.is_new() else self.get_doc_before_save()
		if before and before.status == "Abandoned":
			frappe.throw(
				_("[{0}] Shift {1} was abandoned and is locked. It cannot be edited or submitted.").format(
					FMS_S122, self.name
				),
				title=_("Shift Abandoned"),
			)
		if self.status == "Abandoned":
			frappe.throw(
				_("[{0}] A shift can only be abandoned with Abandon Draft.").format(FMS_S122),
				title=_("Shift Abandoned"),
			)

	def _protect_child_rows(self) -> None:
		"""FMS-S121/S123/S124: meter and tank rows are fixed when the shift is created."""
		if self.docstatus != 0:
			return
		before = None if self.is_new() else self.get_doc_before_save()
		row_guard.check_shift_rows(self, before)

	def _get_price_for_item(self, item: str) -> float | None:
		for row in self.prices:
			if row.item == item:
				return flt(row.price)
		return None

	def _set_title(self) -> None:
		if self.station and self.shift_template and self.shift_date:
			station_label = frappe.db.get_value("Station", self.station, "station_name") or self.station
			self.shift_title = f"{station_label} · {self.shift_template} · {self.shift_date}"


_ABANDON_ROLES = {
	"Station Manager",
	"Area Manager",
	"Forecourt Director",
	"Forecourt Administrator",
	"System Manager",
}
_ABANDON_MIN_REASON = 10
_SHIFT_LINK_DOCTYPES = (
	"Sales Invoice",
	"POS Invoice",
	"Delivery Note",
	"Payment Entry",
	"Journal Entry",
	"Stock Entry",
	"Stock Reconciliation",
	"Purchase Receipt",
)


@frappe.whitelist()
def abandon_draft(shift_name: str, reason: str) -> dict:
	"""Mark a stale draft shift Abandoned so it stops blocking new shifts (FMS-S116).

	Nothing is deleted or cancelled: the shift keeps all its rows, is locked against
	edits and submission, and carries who/when/why. Refused when the shift is not a
	plain draft, or when any non-cancelled native document is linked to it.
	"""
	roles = set(frappe.get_roles())
	if not roles & _ABANDON_ROLES:
		frappe.throw(
			_(
				"[{0}] Only a Station Manager, Area Manager, Forecourt Director or Administrator can abandon a draft shift."
			).format(FMS_S122),
			frappe.PermissionError,
		)
	shift = frappe.get_doc("Forecourt Shift", shift_name)
	frappe.has_permission("Forecourt Shift", "write", shift, throw=True)

	reason = (reason or "").strip()
	if len(reason) < _ABANDON_MIN_REASON:
		frappe.throw(
			_("[{0}] Give a reason of at least {1} characters for abandoning the shift.").format(
				FMS_S122, _ABANDON_MIN_REASON
			)
		)
	if shift.docstatus != 0:
		frappe.throw(
			_(
				"[{0}] Only a draft shift can be abandoned. Use a Shift Correction for submitted shifts."
			).format(FMS_S122)
		)
	if shift.status == "Abandoned":
		frappe.throw(_("[{0}] Shift {1} is already abandoned.").format(FMS_S122, shift.name))
	if shift.status == "Closing":
		frappe.throw(
			_("[{0}] Shift {1} is being closed in the background and cannot be abandoned.").format(
				FMS_S122, shift.name
			)
		)

	linked: list[str] = []
	for dt in _SHIFT_LINK_DOCTYPES:
		if not frappe.get_meta(dt).has_field("fms_forecourt_shift"):
			continue
		for row in frappe.get_all(
			dt, filters={"fms_forecourt_shift": shift.name, "docstatus": ["<", 2]}, pluck="name", limit=5
		):
			linked.append(f"{dt} {row}")
	if linked:
		frappe.throw(
			_(
				"[{0}] Shift {1} has linked documents ({2}). Cancel or delete them first, then abandon the shift."
			).format(FMS_S122, shift.name, ", ".join(linked))
		)

	now = frappe.utils.now_datetime()
	frappe.db.set_value(
		"Forecourt Shift",
		shift.name,
		{
			"status": "Abandoned",
			"abandoned_by": frappe.session.user,
			"abandoned_at": now,
			"abandon_reason": reason,
		},
	)
	released = frappe.get_all(
		"Payment Feed Entry", filters={"forecourt_shift": shift.name, "status": "Matched"}, pluck="name"
	)
	for feed in released:
		frappe.db.set_value(
			"Payment Feed Entry",
			feed,
			{"status": "Unmatched", "forecourt_shift": None},
			update_modified=False,
		)
	shift.add_comment(
		"Info",
		_("Draft abandoned by {0}: {1}. {2} payment feed entr(ies) released to Unmatched.").format(
			frappe.session.user, reason, len(released)
		),
	)
	return {"shift": shift.name, "status": "Abandoned", "feeds_released": len(released)}


@frappe.whitelist()
def reconcile(shift_name: str) -> str:
	"""Module-level entry point for the Reconcile button.

	frm.call({method: "..."}) looks up module attributes, not class methods,
	so the class method is called here via a full dotted path.
	"""
	shift = frappe.get_doc("Forecourt Shift", shift_name)
	return shift.reconcile()


@frappe.whitelist()
def add_resolution(shift_name: str, resolution_for: str, ref: str) -> dict:
	"""Append a pre-filled resolution row to the shift and save.

	Called by the Resolve button on cashier and tank grid rows.
	Returns the new row's name so the client can navigate to it.
	"""
	shift = frappe.get_doc("Forecourt Shift", shift_name)
	frappe.has_permission("Forecourt Shift", doc=shift, throw=True)

	cashier = None
	tank = None
	action = "Charge to cashier"
	amount = 0.0
	volume_l = 0.0

	if resolution_for == "Cashier":
		cashier_row = next((c for c in shift.cashiers if c.cashier == ref), None)
		if not cashier_row:
			frappe.throw(_("Cashier {0} not found in this shift.").format(ref))
		diff = flt(cashier_row.difference, 2)
		cashier = ref
		if diff < 0:
			action = "Charge to cashier"
			amount = abs(diff)
		else:
			action = "Record excess"
			amount = diff
	elif resolution_for == "Tank":
		tank_row = next((t for t in shift.tank_dips if t.tank == ref), None)
		if not tank_row:
			frappe.throw(_("Tank {0} not found in this shift.").format(ref))
		tank = ref
		action = "Accept variance"
		volume_l = flt(tank_row.variance_l, 3)
	else:
		frappe.throw(_("Unknown resolution_for value: {0}").format(resolution_for))

	row = shift.append(
		"resolutions",
		{
			"resolution_for": resolution_for,
			"cashier": cashier,
			"tank": tank,
			"action": action,
			"amount": amount,
			"volume_l": volume_l,
		},
	)
	shift.flags.ignore_validate = True
	shift.save(ignore_permissions=True)
	return {"name": row.name, "action": action, "amount": amount, "volume_l": volume_l}


_PREVIEW_TOTALS = (
	"total_fuel_volume",
	"total_fuel_amount",
	"total_item_amount",
	"total_credit",
	"total_mobile",
	"total_card",
	"total_cash",
	"total_expenses",
	"total_difference",
	"total_tank_variance_l",
)
_PREVIEW_ROW_FIELDS = {
	"meter_readings": (
		"basis_meter",
		"basis_volume_l",
		"own_use_l",
		"net_volume_l",
		"amount",
		"flag",
		"drift_evol_mvol_l",
		"drift_ecash_evol_l",
		"drift_ecash_mvol_l",
		"drift_breach",
	),
	"tank_dips": (
		"opening_l",
		"receipts_l",
		"sales_l",
		"own_use_l",
		"transfers_l",
		"expected_l",
		"variance_l",
		"variance_pct",
		"within_tolerance",
		"needs_approval",
		"flag",
	),
	"cashiers": (
		"fuel_amount",
		"item_amount",
		"debt_receipts",
		"expected",
		"cash_counted",
		"mobile",
		"card",
		"credit",
		"voucher",
		"expenses",
		"drops",
		"accounted",
		"difference",
		"resolved",
	),
}


def _drain_message_log() -> list:
	log = [frappe.parse_json(m) if isinstance(m, str) else m for m in frappe.local.message_log]
	frappe.local.message_log = []
	return log


@frappe.whitelist()
def preview(shift_name: str, doc: str | None = None) -> dict:
	"""Return a live calculation summary without saving.

	When ``doc`` (the form's JSON) is given the figures are computed from the
	unsaved edits; otherwise from the saved shift. Nothing is written.
	Returns totals, per-row computed values and the close-readiness list.
	"""
	saved = frappe.get_doc("Forecourt Shift", shift_name)
	if doc:
		saved.check_permission("write")
		data = frappe.parse_json(doc)
		if not isinstance(data, dict) or data.get("name") != shift_name:
			frappe.throw(_("Preview document does not match shift {0}.").format(shift_name))
		data["doctype"] = "Forecourt Shift"
		shift = frappe.get_doc(data)
		shift._doc_before_save = saved
	else:
		saved.check_permission("read")
		shift = saved
	if shift.docstatus != 0 or shift.status in ("Abandoned", "Closing", "Closed"):
		return {}
	if saved.docstatus != 0 or saved.status in ("Abandoned", "Closing", "Closed"):
		return {}
	try:
		shift.validate()
	except frappe.ValidationError:
		messages = [m.get("message") if isinstance(m, dict) else str(m) for m in _drain_message_log()]
		return {"errors": messages}
	out: dict = {f: shift.get(f) for f in _PREVIEW_TOTALS}
	out["status"] = shift.status
	out["rows"] = {
		table: {row.name: {f: row.get(f) for f in fields} for row in shift.get(table) if row.name}
		for table, fields in _PREVIEW_ROW_FIELDS.items()
	}
	out["cashiers"] = [
		{
			"cashier": r.cashier,
			"expected": r.expected,
			"accounted": r.accounted,
			"difference": r.difference,
		}
		for r in shift.cashiers
	]
	out["tank_dips"] = [
		{
			"tank": r.tank,
			"expected_l": r.expected_l,
			"variance_l": r.variance_l,
			"variance_pct": r.variance_pct,
			"within_tolerance": r.within_tolerance,
		}
		for r in shift.tank_dips
	]
	out["readiness"] = shift.get_close_readiness()
	return out
