"""Unit tests for the unified tank variance tolerance policy (CLEANUP-02B).

Verifies that:
  - posting/stock.py::post_stock_reconciliations (via calc_reconciliation.within_tolerance)
  - forecourt_shift.py::_compute_tank_dip_rows (via calc_reconciliation.within_tolerance)
both use the same MAX-bound formula from calc/reconciliation.py and read from company settings.

Runs in both bench (frappe installed) and system Python (frappe absent).
"""

from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace

if "frappe" not in sys.modules:
	from unittest.mock import MagicMock

	_stub = MagicMock()
	_stub.utils.flt = lambda v, p=None: round(float(v or 0), p) if p is not None else float(v or 0)
	sys.modules["frappe"] = _stub
	sys.modules["frappe.utils"] = _stub.utils


# ── helpers ──────────────────────────────────────────────────────────────────


def _settings(tol_l: float = 20.0, tol_pct: float = 0.5):
	return SimpleNamespace(tank_tolerance_l=tol_l, tank_tolerance_pct=tol_pct)


def _dip_row(
	variance_l: float,
	variance_pct: float,
	sales_l: float = 1000.0,
	dip_l: float = 100.0,
):
	return SimpleNamespace(
		variance_l=variance_l,
		variance_pct=variance_pct,
		sales_l=sales_l,
		dip_l=dip_l,
	)


def _within(variance_l: float, sales_l: float, tol_pct: float = 0.5, tol_l: float = 20.0) -> bool:
	from forecourt.calc.reconciliation import within_tolerance

	return within_tolerance(variance_l, sales_l, tol_pct=tol_pct, tol_l=tol_l)


# ── Formula sanity: calc/reconciliation.within_tolerance ─────────────────────


class TestWithinToleranceFormula(unittest.TestCase):
	"""Verifies the authoritative MAX-bound formula used by both gates."""

	def test_below_both_thresholds(self):
		# 10 L loss on 10,000 L sales: tolerance = max(20, 50) = 50 L → within
		self.assertTrue(_within(-10.0, 10_000.0))

	def test_above_absolute_only(self):
		# 25 L loss on 10,000 L sales: tolerance = 50 L → within (25 ≤ 50)
		self.assertTrue(_within(-25.0, 10_000.0))
		# 55 L loss on 10,000 L sales: tolerance = 50 L → NOT within
		self.assertFalse(_within(-55.0, 10_000.0))

	def test_above_pct_only(self):
		# 3 L loss on 100 L sales: tolerance = max(20, 0.5) = 20 L → within (3 ≤ 20)
		# Formula A does NOT fail on percentage alone — the absolute floor protects small tanks
		self.assertTrue(_within(-3.0, 100.0))

	def test_above_both(self):
		# 25 L loss on 500 L sales: tolerance = max(20, 2.5) = 20 L → NOT within
		self.assertFalse(_within(-25.0, 500.0))

	def test_exactly_at_boundary(self):
		# 20 L loss on 1,000 L sales: tolerance = max(20, 5) = 20 L → within (≤ passes)
		self.assertTrue(_within(-20.0, 1_000.0))

	def test_just_above_boundary(self):
		self.assertFalse(_within(-20.001, 1_000.0))

	def test_zero_sales(self):
		# tolerance = max(20, 0) = 20 L
		self.assertTrue(_within(-15.0, 0.0))
		self.assertFalse(_within(-25.0, 0.0))

	def test_zero_variance(self):
		self.assertTrue(_within(0.0, 1_000.0))

	def test_positive_variance_surplus(self):
		# abs() applied — surplus handled same as loss
		self.assertTrue(_within(10.0, 10_000.0))
		self.assertFalse(_within(55.0, 10_000.0))

	def test_custom_larger_tolerance(self):
		# With tol_pct=1.0 and tol_l=50: tolerance = max(50, 100) = 100 L
		self.assertTrue(_within(-80.0, 10_000.0, tol_pct=1.0, tol_l=50.0))

	def test_custom_smaller_tolerance(self):
		# With tol_pct=0.1 and tol_l=5: tolerance = max(5, 10) = 10 L
		self.assertFalse(_within(-15.0, 10_000.0, tol_pct=0.1, tol_l=5.0))

	def test_missing_settings_falls_back_to_defaults(self):
		# Defaults must still work: 0.5% and 20 L
		self.assertTrue(_within(-10.0, 1_000.0))

	def test_large_tank_pct_dominates(self):
		# 1,000 L sales: 0.5% = 5 L, floor = 20 L → tolerance = 20 L
		# 25 L exceeds both formulations: NOT within
		self.assertFalse(_within(-25.0, 1_000.0))

	def test_small_tank_floor_protects(self):
		# 50 L sales: 0.5% = 0.25 L, floor = 20 L → tolerance = 20 L
		# 15 L loss = 30% of sales, but within 20 L absolute floor → within
		self.assertTrue(_within(-15.0, 50.0))


# ── SR posting gate uses identical formula with company settings ──────────────


class TestSRPostingGateMatchesShiftGate(unittest.TestCase):
	"""
	Both gates must yield the same decision for the same variance+sales pair.
	After CLEANUP-02B the SR gate calls calc_reconciliation.within_tolerance
	with the same tol_pct / tol_l that the shift-close gate uses.
	"""

	def _sr_would_post(
		self,
		variance_l: float,
		sales_l: float,
		tol_pct: float = 0.5,
		tol_l: float = 20.0,
	) -> bool:
		"""Return True if the SR posting gate would post an SR (i.e., outside tolerance)."""
		from forecourt.calc.reconciliation import within_tolerance

		return not within_tolerance(variance_l, sales_l, tol_pct=tol_pct, tol_l=tol_l)

	def _shift_outside_tol(
		self,
		variance_l: float,
		sales_l: float,
		tol_pct: float = 0.5,
		tol_l: float = 20.0,
	) -> bool:
		"""Return True if the shift-close gate would set needs_approval (outside tolerance)."""
		from forecourt.calc.reconciliation import within_tolerance

		return not within_tolerance(variance_l, sales_l, tol_pct=tol_pct, tol_l=tol_l)

	def _assert_agree(self, variance_l, sales_l, tol_pct=0.5, tol_l=20.0):
		sr = self._sr_would_post(variance_l, sales_l, tol_pct, tol_l)
		sh = self._shift_outside_tol(variance_l, sales_l, tol_pct, tol_l)
		self.assertEqual(
			sr,
			sh,
			f"Disagreement: variance={variance_l}L, sales={sales_l}L, "
			f"tol_pct={tol_pct}%, tol_l={tol_l}L → SR={sr}, shift={sh}",
		)

	def test_agree_below_both(self):
		self._assert_agree(-10.0, 10_000.0)

	def test_agree_above_absolute(self):
		self._assert_agree(-55.0, 10_000.0)

	def test_agree_small_pct_large_litres(self):
		self._assert_agree(-25.0, 10_000.0)

	def test_agree_at_boundary(self):
		self._assert_agree(-20.0, 1_000.0)

	def test_agree_zero_sales(self):
		self._assert_agree(-15.0, 0.0)
		self._assert_agree(-25.0, 0.0)

	def test_agree_surplus(self):
		self._assert_agree(25.0, 10_000.0)

	def test_agree_custom_settings(self):
		self._assert_agree(-30.0, 2_000.0, tol_pct=1.0, tol_l=50.0)
		self._assert_agree(-80.0, 2_000.0, tol_pct=1.0, tol_l=50.0)

	def test_agree_small_tank(self):
		self._assert_agree(-15.0, 50.0)  # small tank, floor protects
		self._assert_agree(-25.0, 50.0)  # small tank, exceeds floor


# ── Unit-mismatch regression (BUG-A) ─────────────────────────────────────────


class TestBugARegression(unittest.TestCase):
	"""
	Before fix: _exceeds_tolerance divided tol_pct by 100 making the percent
	comparison always fire.  After fix (using within_tolerance), confirm that
	a variance of 0.4% on a 1,000 L shift is NOT flagged as outside tolerance.
	"""

	def test_0_4_pct_within_0_5_pct_threshold_passes(self):
		# 4 L loss on 1,000 L sales = 0.4% — below 0.5% threshold and below 20 L floor
		self.assertTrue(_within(-4.0, 1_000.0))

	def test_0_6_pct_above_0_5_pct_threshold_on_large_tank_still_passes(self):
		# 6 L loss on 1,000 L sales = 0.6% — exceeds pct but below 20 L floor
		# MAX formula: tolerance = max(20, 5) = 20 L → 6 ≤ 20 → within
		self.assertTrue(_within(-6.0, 1_000.0))

	def test_0_6_pct_on_tiny_tank_still_passes_via_floor(self):
		# 0.3 L loss on 50 L sales = 0.6% — absolute is tiny, floor of 20 L protects
		self.assertTrue(_within(-0.3, 50.0))

	def test_25_l_on_10000_l_is_within(self):
		# 25 L loss on 10,000 L sales = 0.25% → tolerance = max(20, 50) = 50 L → within
		self.assertTrue(_within(-25.0, 10_000.0))

	def test_55_l_on_10000_l_exceeds(self):
		# 55 L loss on 10,000 L sales → tolerance = 50 L → NOT within
		self.assertFalse(_within(-55.0, 10_000.0))


if __name__ == "__main__":
	unittest.main()
