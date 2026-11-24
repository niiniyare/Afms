"""Item Tax Template lookups for shift posting.

The Sales Invoice carries one tax row per tax account, all "included in print rate". Each line's
rates come from the item's Item Tax Template. A tax-exclusive shop item is grossed up here, by
the same rule the shift uses for its expected amounts, so net, tax, total and GL agree.
"""

from __future__ import annotations

import frappe
from frappe.utils import cint, flt, getdate

from forecourt.calc import tax as calc_tax


def item_tax_template(item_code: str, company: str, on_date: str | None = None) -> str | None:
	"""First enabled Item Tax Template on the item that is valid on the date and has no tax category."""
	on = getdate(on_date) if on_date else None
	for row in frappe.get_cached_doc("Item", item_code).get("taxes") or []:
		if row.get("tax_category"):
			continue
		if on and row.get("valid_from") and getdate(row.valid_from) > on:
			continue
		template = frappe.db.get_value(
			"Item Tax Template", row.item_tax_template, ["disabled", "company"], as_dict=True
		)
		if not template or template.disabled or template.company != company:
			continue
		return row.item_tax_template
	return None


def item_tax_rates(item_code: str, company: str, on_date: str | None = None) -> dict[str, float]:
	"""{tax account: rate %} from the item's Item Tax Template; empty when the item has none."""
	template = item_tax_template(item_code, company, on_date)
	if not template:
		return {}
	return {
		row.tax_type: flt(row.tax_rate)
		for row in frappe.get_all(
			"Item Tax Template Detail", filters={"parent": template}, fields=["tax_type", "tax_rate"]
		)
	}


def price_includes_tax(item_code: str) -> bool:
	"""Fuel prices are what the customer pays; shop items follow Item.fms_price_includes_tax."""
	values = frappe.get_cached_value("Item", item_code, ["fms_is_fuel", "fms_price_includes_tax"])
	is_fuel, includes = values if values else (0, 1)
	return bool(cint(is_fuel)) or includes is None or bool(cint(includes))


def invoice_rate(item_code: str, rate: float, company: str, on_date: str | None = None) -> float:
	"""Tax-inclusive rate for the invoice line (the rate itself when the price already includes tax)."""
	if price_includes_tax(item_code):
		return flt(rate, 2)
	rates = list(item_tax_rates(item_code, company, on_date).values())
	return calc_tax.gross_rate(flt(rate), rates)
