"""Shared utilities for posting modules."""

from __future__ import annotations

import frappe


def till_account(station, company: str) -> str | None:
	"""Return the base-currency till account for the station.

	Matches the first till_accounts row whose currency is blank (currency-independent)
	or matches the company's default currency. Falls back to the first configured row
	when no currency match exists. Returns None when no till accounts are configured.
	"""
	currency = frappe.db.get_value("Company", company, "default_currency") or ""
	for row in station.till_accounts:
		if not row.currency or row.currency == currency:
			return row.account
	return station.till_accounts[0].account if station.till_accounts else None
