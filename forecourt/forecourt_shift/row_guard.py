"""Server-side protection for Shift Meter Reading and Shift Tank Dip rows.

Meter and tank rows are created with the shift. After that only the entry fields
(closings, dips, test volume, reasons) may change. The same rules are enforced at
two levels, because REST and the form reach the rows differently:

* parent level: ``check_shift_rows`` runs inside Forecourt Shift.validate and covers
  parent saves, parent API updates that replace the child tables, and
  ``frappe.client`` helpers that go through the parent;
* child level: ``guard_direct_save`` / ``guard_direct_delete`` run in the child
  controllers and cover direct ``/api/resource/Shift Meter Reading/<name>`` calls,
  which never reach the parent's validate before the change is written.

Frappe does not call child controller hooks when the parent saves, so the child
hooks fire only for direct child operations.

Codes: S121 opening changed, S123 rows added/deleted/duplicated/replaced,
S124 row incomplete or fixed field changed.
"""

from __future__ import annotations

from collections import Counter

import frappe
from frappe import _
from frappe.utils import flt

from forecourt.errors import FMS_S121, FMS_S123, FMS_S124

PARENT = "Forecourt Shift"
SALES_BASES = ("Elec Cash", "Elec Mtr", "Man Mtr", "Highest")

METER_OPENING_KEYS = ("opening_elec_cash", "opening_elec_meter", "opening_man_meter")
METER_CLOSING_KEYS = ("closing_elec_cash", "closing_elec_meter", "closing_man_meter")
METER_FIXED = (
	"nozzle",
	"tank",
	"item",
	"segment_no",
	"price",
	"rec_elec_cash",
	"rec_elec_meter",
	"rec_man_meter",
	"row_sales_basis",
)
TANK_FIXED = ("tank", "item", "dip_entry_mode")
LINK_FIELDS = ("parent", "parenttype", "parentfield")

_BASIS_REQUIRES = {
	"Elec Cash": "rec_elec_cash",
	"Elec Mtr": "rec_elec_meter",
	"Man Mtr": "rec_man_meter",
}


def _norm(value):
	if value in (None, "", 0, 0.0, False):
		return None
	if isinstance(value, int | float):
		return round(float(value), 3)
	return str(value)


def _same(a, b) -> bool:
	return _norm(a) == _norm(b)


def meter_row_problems(row) -> list[str]:
	"""Reasons a meter row would silently give zero sales or cannot be priced."""
	problems: list[str] = []
	if not row.get("nozzle"):
		problems.append(_("no nozzle"))
	if int(row.get("segment_no") or 0) < 1:
		problems.append(_("no segment number"))
	if flt(row.get("price")) <= 0:
		problems.append(_("no price"))
	basis = row.get("row_sales_basis")
	if basis not in SALES_BASES:
		problems.append(_("sales basis is missing or unknown"))
	elif basis == "Highest":
		if not (row.get("rec_elec_cash") or row.get("rec_elec_meter") or row.get("rec_man_meter")):
			problems.append(_("no meter is recorded"))
	elif not row.get(_BASIS_REQUIRES[basis]):
		problems.append(_("the {0} meter that drives sales is not recorded").format(basis))
	return problems


def _label_meter(row) -> str:
	return _("Meter row {0} ({1}, segment {2})").format(
		row.get("idx") or "?", row.get("nozzle") or "-", row.get("segment_no") or "-"
	)


def _label_tank(row) -> str:
	return _("Tank row {0} ({1})").format(row.get("idx") or "?", row.get("tank") or "-")


def _throw(errors: dict[str, list[str]]) -> None:
	"""Raise one message that names every failed rule with its code."""
	errors = {code: msgs for code, msgs in errors.items() if msgs}
	if not errors:
		return
	parts = []
	for code in (FMS_S121, FMS_S123, FMS_S124):
		if code in errors:
			parts.append(f"[{code}] " + " ".join(errors[code]))
	fix = {
		FMS_S121: _("Correct the previous shift through a Shift Correction instead."),
		FMS_S123: _(
			"Enter readings in the existing rows. If a row is wrong, abandon the draft and create the shift again."
		),
		FMS_S124: _("These fields are set when the shift is created and cannot be changed or blanked."),
	}
	hints = " ".join(fix[c] for c in (FMS_S121, FMS_S123, FMS_S124) if c in errors)
	frappe.throw(
		"<br>".join(parts) + "<br>" + hints,
		title=_("Shift Rows Locked"),
	)


# --------------------------------------------------------------------- parent level


def check_shift_rows(doc, before) -> None:
	"""Validate the meter and tank tables of a draft Forecourt Shift.

	*before* is the stored document (None while inserting). New shifts are checked for
	duplicates and incomplete rows only; stored shifts are also checked for added,
	removed and altered rows.
	"""
	errors: dict[str, list[str]] = {FMS_S121: [], FMS_S123: [], FMS_S124: []}

	_check_duplicates(doc, errors)
	for row in doc.meter_readings:
		bad = meter_row_problems(row)
		if bad:
			errors[FMS_S124].append(_("{0} is incomplete: {1}.").format(_label_meter(row), ", ".join(bad)))
	for row in doc.tank_dips:
		if not row.get("tank"):
			errors[FMS_S124].append(_("{0} has no tank.").format(_label_tank(row)))

	if before is not None:
		if (before.previous_shift or None) != (doc.previous_shift or None):
			errors[FMS_S121].append(_("Previous Shift was changed."))
		_check_meter_rows(doc, before, errors)
		_check_tank_rows(doc, before, errors)
		_check_price_rows(doc, before, errors)

	_throw(errors)


def _check_duplicates(doc, errors) -> None:
	seen = Counter(
		(r.get("nozzle"), int(r.get("segment_no") or 1)) for r in doc.meter_readings if r.get("nozzle")
	)
	for (nozzle, seg), n in seen.items():
		if n > 1:
			errors[FMS_S123].append(_("Nozzle {0} segment {1} appears {2} times.").format(nozzle, seg, n))
	tanks = Counter(r.get("tank") for r in doc.tank_dips if r.get("tank"))
	for tank, n in tanks.items():
		if n > 1:
			errors[FMS_S123].append(_("Tank {0} appears {1} times.").format(tank, n))


def _split_allowed(doc) -> bool:
	return bool(doc.flags.get("fms_segment_split"))


def _check_meter_rows(doc, before, errors) -> None:
	old = {r.name: r for r in before.meter_readings}
	current = {r.name for r in doc.meter_readings if r.name}

	for name, row in old.items():
		if name not in current:
			errors[FMS_S123].append(_("{0} was deleted or replaced.").format(_label_meter(row)))

	by_key = {(r.get("nozzle"), int(r.get("segment_no") or 1)): r for r in doc.meter_readings}
	for row in doc.meter_readings:
		stored = old.get(row.name) if row.name else None
		if stored is None:
			known_nozzle = any(o.nozzle == row.get("nozzle") for o in old.values())
			if not (_split_allowed(doc) and int(row.get("segment_no") or 1) > 1 and known_nozzle):
				errors[FMS_S123].append(
					_("{0} was added after the shift was created.").format(_label_meter(row))
				)
			continue

		for key in METER_FIXED:
			if not _same(row.get(key), stored.get(key)):
				errors[FMS_S124].append(
					_("{0}: {1} was changed from {2} to {3}.").format(
						_label_meter(stored), key, stored.get(key), row.get(key)
					)
				)

		seg = int(stored.get("segment_no") or 1)
		derived = _derived_openings(by_key, row) if seg > 1 else {}
		opening_errors: list[str] = []
		for key in METER_OPENING_KEYS:
			got, kept = flt(row.get(key), 3), flt(stored.get(key), 3)
			if got == kept:
				continue
			if seg == 1:
				want = kept
			elif key in derived:
				want = flt(derived[key], 3)
			elif kept == 0:
				continue  # split row whose opening has not been set yet
			else:
				want = kept
			if got != want:
				opening_errors.append(
					_("{0}: {1} is {2}, must be {3}.").format(_label_meter(stored), key, got, want)
				)
		errors[FMS_S121].extend(opening_errors)
		if seg > 1 and not opening_errors:
			for key, value in derived.items():
				row.set(key, value)


def _derived_openings(by_key, row) -> dict[str, float]:
	"""Segment N opens at segment N-1's closing for the same nozzle, once that closing is entered."""
	prev = by_key.get((row.get("nozzle"), int(row.get("segment_no") or 1) - 1))
	if prev is None:
		return {}
	out: dict[str, float] = {}
	for rec, closing, opening in (
		("rec_elec_cash", "closing_elec_cash", "opening_elec_cash"),
		("rec_elec_meter", "closing_elec_meter", "opening_elec_meter"),
		("rec_man_meter", "closing_man_meter", "opening_man_meter"),
	):
		if prev.get(rec) and prev.get(closing) is not None:
			out[opening] = flt(prev.get(closing))
	return out


def _check_tank_rows(doc, before, errors) -> None:
	old = {r.name: r for r in before.tank_dips}
	current = {r.name for r in doc.tank_dips if r.name}

	for name, row in old.items():
		if name not in current:
			errors[FMS_S123].append(_("{0} was deleted or replaced.").format(_label_tank(row)))

	for row in doc.tank_dips:
		stored = old.get(row.name) if row.name else None
		if stored is None:
			errors[FMS_S123].append(_("{0} was added after the shift was created.").format(_label_tank(row)))
			continue
		for key in TANK_FIXED:
			if not _same(row.get(key), stored.get(key)):
				errors[FMS_S124].append(
					_("{0}: {1} was changed from {2} to {3}.").format(
						_label_tank(stored), key, stored.get(key), row.get(key)
					)
				)
		if flt(row.get("opening_l"), 3) != flt(stored.get("opening_l"), 3):
			errors[FMS_S121].append(
				_("{0}: Opening (L) is {1}, must be {2}.").format(
					_label_tank(stored), flt(row.get("opening_l"), 3), flt(stored.get("opening_l"), 3)
				)
			)


PRICE_FIXED = ("item", "segment_no", "price", "effective_from")


def _label_price(row) -> str:
	return _("Price row {0} ({1}, segment {2})").format(
		row.get("idx") or "?", row.get("item") or "-", row.get("segment_no") or "-"
	)


def _check_price_rows(doc, before, errors) -> None:
	"""Prices are locked when the shift is created; only a posted Fuel Price Change adds a segment."""
	old = {r.name: r for r in before.prices}
	current = {r.name for r in doc.prices if r.name}

	for name, row in old.items():
		if name not in current:
			errors[FMS_S123].append(_("{0} was deleted or replaced.").format(_label_price(row)))

	for row in doc.prices:
		stored = old.get(row.name) if row.name else None
		if stored is None:
			if not _split_allowed(doc):
				errors[FMS_S123].append(
					_("{0} was added after the shift was created.").format(_label_price(row))
				)
			continue
		for key in PRICE_FIXED:
			if not _same(row.get(key), stored.get(key)):
				errors[FMS_S124].append(
					_("{0}: {1} was changed from {2} to {3}.").format(
						_label_price(stored), key, stored.get(key), row.get(key)
					)
				)


# --------------------------------------------------------------------- child level


def _parent_state(row):
	if row.get("parenttype") != PARENT or not row.get("parent"):
		return None
	return frappe.db.get_value(PARENT, row.parent, ["docstatus", "status"], as_dict=True)


def _locked_reason(state) -> str | None:
	if state.docstatus != 0:
		return _("the shift is submitted or cancelled")
	if state.status == "Abandoned":
		return _("the shift was abandoned")
	return None


def guard_direct_save(row, is_meter: bool) -> None:
	"""Child controller ``validate``: runs only for direct saves of a stored or new child row."""
	state = _parent_state(row)
	if state is None or frappe.flags.get("fms_correction"):
		return
	label = _label_meter(row) if is_meter else _label_tank(row)
	locked = _locked_reason(state)
	if locked:
		_throw({FMS_S123: [_("{0} cannot be changed directly because {1}.").format(label, locked)]})
	if row.is_new():
		_throw({FMS_S123: [_("{0} cannot be added directly to shift {1}.").format(label, row.parent)]})

	fixed = METER_FIXED if is_meter else TANK_FIXED
	opening = METER_OPENING_KEYS if is_meter else ("opening_l",)
	stored = frappe.db.get_value(row.doctype, row.name, [*fixed, *opening, *LINK_FIELDS], as_dict=True)
	if not stored:
		return

	errors: dict[str, list[str]] = {FMS_S121: [], FMS_S123: [], FMS_S124: []}
	for key in LINK_FIELDS:
		if not _same(row.get(key), stored.get(key)):
			errors[FMS_S123].append(
				_("{0}: {1} was changed; a row cannot be moved to another shift.").format(label, key)
			)
	for key in fixed:
		if not _same(row.get(key), stored.get(key)):
			errors[FMS_S124].append(
				_("{0}: {1} was changed from {2} to {3}.").format(label, key, stored.get(key), row.get(key))
			)
	for key in opening:
		if flt(row.get(key), 3) != flt(stored.get(key), 3):
			errors[FMS_S121].append(
				_("{0}: {1} is {2}, must be {3}.").format(
					label, key, flt(row.get(key), 3), flt(stored.get(key), 3)
				)
			)
	if is_meter:
		bad = meter_row_problems(row)
		if bad:
			errors[FMS_S124].append(_("{0} is incomplete: {1}.").format(label, ", ".join(bad)))
	elif not row.get("tank"):
		errors[FMS_S124].append(_("{0} has no tank.").format(label))
	_throw(errors)


def guard_direct_delete(row, is_meter: bool) -> None:
	"""Child controller ``on_trash``: a direct delete of a child row is never allowed."""
	state = _parent_state(row)
	if state is None or frappe.flags.get("fms_correction"):
		return
	label = _label_meter(row) if is_meter else _label_tank(row)
	_throw({FMS_S123: [_("{0} cannot be deleted; rows are fixed when the shift is created.").format(label)]})
