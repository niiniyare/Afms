"""Tax arithmetic for tax-exclusive prices — pure Python, no frappe imports.

Item Tax Templates list one rate per tax account. Shift prices are what the customer pays,
so a tax-exclusive product is grossed up to a tax-inclusive rate before it is invoiced
(every tax row on the Sales Invoice is "included in print rate"). All rows are
"On Net Total", so the gross-up multiplier is 1 + the sum of the rates.
"""

from __future__ import annotations


def multiplier(rates: list[float]) -> float:
	"""1 + sum of percentage rates, e.g. [16.0] -> 1.16, [8.0, 16.0] -> 1.24."""
	return 1.0 + sum(rates) / 100.0


def gross_rate(net_rate: float, rates: list[float], precision: int = 2) -> float:
	"""Tax-inclusive unit rate for a tax-exclusive net rate."""
	return round(net_rate * multiplier(rates), precision)


def split_inclusive(gross: float, rates: list[float], precision: int = 2) -> dict[str, float]:
	"""Net and tax of a tax-inclusive amount (tax = gross - net)."""
	net = round(gross / multiplier(rates), precision)
	return {"net": net, "tax": round(gross - net, precision)}
