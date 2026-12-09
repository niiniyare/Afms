"""Unit tests for forecourt.posting.utils — till_account() and the journals wrapper.

Runs both via bench run-tests (frappe installed) and system pytest (frappe absent).
A minimal frappe stub is injected into sys.modules before app imports when frappe
is not already present (system Python).  Mocking targets the module-local `frappe`
name via patch("forecourt.posting.utils.frappe") so the same technique works in
both environments.  Imports of forecourt modules are lazy (inside helpers) so the
test file can be collected before bench has set up the full app import path.
"""

from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

# Install a minimal frappe stub so forecourt imports succeed outside the bench
# virtualenv.  When running inside bench, frappe is already in sys.modules; this
# block is skipped entirely.
if "frappe" not in sys.modules:
	_stub = MagicMock()
	sys.modules["frappe"] = _stub
	sys.modules["frappe.utils"] = MagicMock()
	sys.modules["frappe.model"] = MagicMock()
	sys.modules["frappe.model.document"] = MagicMock()


def _make_station(rows: list[dict]):
	"""Build a minimal station-like object with till_accounts child rows."""
	till_accounts = [
		SimpleNamespace(currency=r.get("currency", ""), account=r.get("account", "")) for r in rows
	]
	return SimpleNamespace(till_accounts=till_accounts)


def _make_shift(station_name: str = "ST-001", company: str = "My Company"):
	return SimpleNamespace(station=station_name, company=company)


class TestTillAccount(unittest.TestCase):
	"""Tests for forecourt.posting.utils.till_account()."""

	def _run(self, station, company_currency: str) -> str | None:
		with patch("forecourt.posting.utils.frappe") as mock_frappe:
			mock_frappe.db.get_value.return_value = company_currency
			from forecourt.posting.utils import till_account

			return till_account(station, "My Company")

	def test_matching_company_currency_returned(self):
		"""Row whose currency matches the company default is returned."""
		station = _make_station(
			[
				{"currency": "USD", "account": "1100 - Till USD"},
				{"currency": "KES", "account": "1100 - Till KES"},
			]
		)
		self.assertEqual(self._run(station, "KES"), "1100 - Till KES")

	def test_currency_independent_row_matches_any_company(self):
		"""Row with blank currency matches regardless of company currency."""
		station = _make_station(
			[
				{"currency": "", "account": "1100 - Till"},
				{"currency": "USD", "account": "1100 - Till USD"},
			]
		)
		self.assertEqual(self._run(station, "KES"), "1100 - Till")

	def test_currency_independent_row_takes_priority_over_later_match(self):
		"""Blank-currency row appears first; returned before a later matching-currency row."""
		station = _make_station(
			[
				{"currency": "", "account": "1100 - Till Generic"},
				{"currency": "KES", "account": "1100 - Till KES"},
			]
		)
		self.assertEqual(self._run(station, "KES"), "1100 - Till Generic")

	def test_fallback_to_first_account_when_no_currency_match(self):
		"""No matching row; returns first configured till account."""
		station = _make_station(
			[
				{"currency": "USD", "account": "1100 - Till USD"},
				{"currency": "EUR", "account": "1100 - Till EUR"},
			]
		)
		self.assertEqual(self._run(station, "KES"), "1100 - Till USD")

	def test_no_configured_till_accounts_returns_none(self):
		"""Station with no till_accounts returns None."""
		station = _make_station([])
		self.assertIsNone(self._run(station, "KES"))

	def test_missing_company_currency_still_matches_blank_row(self):
		"""Company has no default_currency (lookup returns ''); blank-currency row still matches."""
		station = _make_station([{"currency": "", "account": "1100 - Till"}])
		self.assertEqual(self._run(station, ""), "1100 - Till")

	def test_single_non_matching_row_returned_as_fallback(self):
		"""Single row with different currency returned as first-row fallback."""
		station = _make_station([{"currency": "USD", "account": "1100 - Till USD"}])
		self.assertEqual(self._run(station, "KES"), "1100 - Till USD")

	def test_returns_account_string_not_row(self):
		"""Return value is the account field string, not the row object."""
		station = _make_station([{"currency": "KES", "account": "Cash - FMS"}])
		result = self._run(station, "KES")
		self.assertIsInstance(result, str)
		self.assertEqual(result, "Cash - FMS")


class TestJournalsTillAccountWrapper(unittest.TestCase):
	"""Tests for the _till_account(shift) wrapper in posting/journals.py."""

	def _run(self, station, company_currency: str) -> str:
		with (
			patch("forecourt.posting.journals.frappe") as mock_j,
			patch("forecourt.posting.utils.frappe") as mock_u,
		):
			mock_j.get_cached_doc.return_value = station
			mock_u.db.get_value.return_value = company_currency
			from forecourt.posting import journals

			return journals._till_account(_make_shift())

	def test_wrapper_accepts_shift_signature(self):
		"""journals._till_account(shift) accepts a shift and returns str."""
		station = _make_station([{"currency": "KES", "account": "Cash - FMS"}])
		result = self._run(station, "KES")
		self.assertIsInstance(result, str)
		self.assertEqual(result, "Cash - FMS")

	def test_wrapper_returns_empty_string_not_none_on_miss(self):
		"""No till accounts configured: wrapper returns '' (not None)."""
		station = _make_station([])
		result = self._run(station, "KES")
		self.assertEqual(result, "")
		self.assertIsNotNone(result)

	def test_wrapper_fallback_behavior_matches_original(self):
		"""Wrapper falls back to first account when currency does not match."""
		station = _make_station([{"currency": "USD", "account": "1100 - Till USD"}])
		result = self._run(station, "KES")
		self.assertEqual(result, "1100 - Till USD")


if __name__ == "__main__":
	unittest.main()
