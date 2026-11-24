"""Unit tests for forecourt.calc.tax (no database)."""

from __future__ import annotations

import unittest

from forecourt.calc import tax


class TestCalcTax(unittest.TestCase):
	def test_multiplier(self) -> None:
		self.assertAlmostEqual(tax.multiplier([]), 1.0)
		self.assertAlmostEqual(tax.multiplier([16.0]), 1.16)
		self.assertAlmostEqual(tax.multiplier([8.0, 16.0]), 1.24)

	def test_gross_rate_spec_water(self) -> None:
		self.assertEqual(tax.gross_rate(50.0, [16.0]), 58.0)

	def test_gross_rate_zero_rated(self) -> None:
		self.assertEqual(tax.gross_rate(50.0, [0.0]), 50.0)
		self.assertEqual(tax.gross_rate(50.0, []), 50.0)

	def test_gross_rate_rounds_to_precision(self) -> None:
		self.assertEqual(tax.gross_rate(33.33, [16.0]), 38.66)

	def test_split_inclusive_spec_petrol(self) -> None:
		# 180.00 incl. 16% VAT -> net 155.17, tax 24.83
		self.assertEqual(tax.split_inclusive(180.0, [16.0]), {"net": 155.17, "tax": 24.83})

	def test_split_inclusive_two_taxes(self) -> None:
		# 170.00 incl. 8% excise + 16% VAT (both on net) -> net 137.10, tax 32.90
		self.assertEqual(tax.split_inclusive(170.0, [8.0, 16.0]), {"net": 137.1, "tax": 32.9})

	def test_split_round_trip(self) -> None:
		parts = tax.split_inclusive(58.0, [16.0])
		self.assertEqual(parts, {"net": 50.0, "tax": 8.0})
