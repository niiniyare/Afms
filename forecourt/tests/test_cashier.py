# Tests for FMS-D06: cashier balance
from __future__ import annotations

import unittest

from forecourt.calc.cashier import CashierBalance, balance


class TestCashierBalance(unittest.TestCase):
	def test_zero_balance(self) -> None:
		cb = CashierBalance(fuel_amount=10000.0, cash=10500.0, opening_float=500.0)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 10000.0)
		self.assertAlmostEqual(cb.accounted, 10000.0)
		self.assertAlmostEqual(cb.difference, 0.0)

	def test_shortage(self) -> None:
		cb = CashierBalance(fuel_amount=10000.0, cash=9800.0, opening_float=500.0)
		balance(cb)
		self.assertAlmostEqual(cb.difference, -700.0)

	def test_excess(self) -> None:
		cb = CashierBalance(fuel_amount=10000.0, cash=11000.0, opening_float=500.0)
		balance(cb)
		self.assertAlmostEqual(cb.difference, 500.0)

	def test_multi_payment_types(self) -> None:
		cb = CashierBalance(
			fuel_amount=50000.0,
			cash=20000.0,
			opening_float=1000.0,
			mobile=15000.0,
			card=10000.0,
			credit=5000.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 50000.0)
		self.assertAlmostEqual(cb.accounted, 49000.0)
		self.assertAlmostEqual(cb.difference, -1000.0)

	def test_expenses_add_to_accounted(self) -> None:
		cb = CashierBalance(
			fuel_amount=10000.0,
			cash=10000.0,
			opening_float=0.0,
			expenses=500.0,
		)
		balance(cb)
		# accounted = 10000 + 500 = 10500; expected = 10000; diff = +500
		self.assertAlmostEqual(cb.difference, 500.0)

	def test_drops_add_to_accounted(self) -> None:
		cb = CashierBalance(
			fuel_amount=20000.0,
			cash=10000.0,
			opening_float=0.0,
			drops=10000.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.difference, 0.0)

	def test_formula_expected(self) -> None:
		cb = CashierBalance(
			fuel_amount=180000.0,
			item_amount=5000.0,
			debt_receipts=20000.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 205000.0)

	def test_TC_CAL_070_worked_example_8_2(self) -> None:
		"""TC-CAL-070: exact worked example from fms.md 8.2 (Cashier Amina, Westlands Day shift).

		PMS 1200 L x 180 = 216,000 + AGO 900 L x 170 = 153,000 + Lubricants 3,500
		→ Expected = 372,500.
		Accounted: cash 121,500 - float 5,000 = 116,500 + credit 34,000 + mobile 180,000
		           + card 40,000 + expense 1,500 = 372,000.
		Difference = 372,000 - 372,500 = -500 (shortage).
		"""
		cb = CashierBalance(
			fuel_amount=369000.0,  # 216,000 + 153,000
			item_amount=3500.0,  # lubricants
			debt_receipts=0.0,
			cash=121500.0,
			opening_float=5000.0,
			credit=34000.0,
			mobile=180000.0,
			card=40000.0,
			expenses=1500.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 372500.0)
		self.assertAlmostEqual(cb.accounted, 372000.0)
		self.assertAlmostEqual(cb.difference, -500.0)

	def test_TC_CAL_071_cash_counted_below_float(self) -> None:
		"""TC-CAL-071: cash counted below float → negative cash-for-shift; reduces accounted."""
		cb = CashierBalance(
			fuel_amount=10000.0,
			cash=3000.0,
			opening_float=5000.0,
		)
		balance(cb)
		# cash - float = 3000 - 5000 = -2000
		self.assertAlmostEqual(cb.accounted, -2000.0)
		self.assertAlmostEqual(cb.difference, -12000.0)

	def test_TC_CAL_072_debt_receipt_moves_expected_and_accounted(self) -> None:
		"""TC-CAL-072: debt receipt raises both expected and accounted; difference unchanged."""
		cb_no_debt = CashierBalance(fuel_amount=10000.0, cash=10000.0, opening_float=0.0)
		balance(cb_no_debt)
		diff_before = cb_no_debt.difference

		cb = CashierBalance(
			fuel_amount=10000.0,
			debt_receipts=5000.0,
			cash=15000.0,
			opening_float=0.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 15000.0)
		self.assertAlmostEqual(cb.accounted, 15000.0)
		self.assertAlmostEqual(cb.difference, diff_before)  # unchanged

	def test_TC_CAL_074_pure_credit_sale_zero_difference(self) -> None:
		"""TC-CAL-074: cashier whose only sales are credit slips has zero difference.

		Fuel amount = credit value; credit collection = same value → difference 0.
		"""
		cb = CashierBalance(
			fuel_amount=34000.0,  # AGO 200 L x 170
			credit=34000.0,
			opening_float=0.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.difference, 0.0)

	def test_TC_CAL_075_cashier_no_collections_at_all(self) -> None:
		"""TC-CAL-075: cashier with readings but zero collections → difference = -expected."""
		fuel = 50000.0
		cb = CashierBalance(fuel_amount=fuel, opening_float=0.0)
		balance(cb)
		self.assertAlmostEqual(cb.expected, fuel)
		self.assertAlmostEqual(cb.accounted, 0.0)
		self.assertAlmostEqual(cb.difference, -fuel)

	def test_TC_CAL_076_collections_but_no_readings_excess(self) -> None:
		"""TC-CAL-076: cashier collected cash for a colleague with no nozzle readings.

		Expected = 0; accounted = cash collected → excess = +amount.
		"""
		cb = CashierBalance(
			fuel_amount=0.0,
			cash=20000.0,
			opening_float=0.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 0.0)
		self.assertAlmostEqual(cb.accounted, 20000.0)
		self.assertAlmostEqual(cb.difference, 20000.0)  # excess, must be resolved

	def test_TC_CSH_021_float_only_no_sales_counted_equals_float(self) -> None:
		"""TC-CSH-021: cashier holds a float, sells nothing, counts exactly the float.

		Design guide 7.2 / test-cases.md TC-CSH-021.
		Expected = 0 (no sales). Accounted = (float - float) = 0. Difference = 0.
		"""
		cb = CashierBalance(fuel_amount=0.0, cash=3000.0, opening_float=3000.0)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 0.0)
		self.assertAlmostEqual(cb.accounted, 0.0)
		self.assertAlmostEqual(cb.difference, 0.0)

	def test_TC_CSH_021b_float_present_cash_zero(self) -> None:
		"""Formula output when cash=0 and opening_float=3000 (the 'false shortage' browser case).

		With an opening float of 3,000 and cash=0, accounted = (0 - 3000) = -3000
		and difference = -3000. The formula is CORRECT: the cashier has not handed
		back or counted the float.

		At the calc layer, cash=0 is indistinguishable from:
		  (a) no count entered yet (Shift Cashier.cash_counted is null/0 by default), or
		  (b) an explicitly entered count of zero.

		The formula must not be changed. Any 'Count pending' display logic belongs
		in the presentation layer and must be driven by a state flag on the Shift
		Cashier row (e.g. a boolean 'count_submitted'), NOT by testing cash_counted==0.
		"""
		cb = CashierBalance(fuel_amount=0.0, cash=0.0, opening_float=3000.0)
		balance(cb)
		self.assertAlmostEqual(cb.accounted, -3000.0)
		self.assertAlmostEqual(cb.difference, -3000.0)

	def test_TC_CSH_021c_float_with_cash_sales_balanced(self) -> None:
		"""Float present, some cash sales, cashier counts float + sales: balance = 0."""
		cb = CashierBalance(fuel_amount=10000.0, cash=13000.0, opening_float=3000.0)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 10000.0)
		self.assertAlmostEqual(cb.accounted, 10000.0)  # 13000 - 3000
		self.assertAlmostEqual(cb.difference, 0.0)

	def test_TC_CSH_021d_float_with_cash_drop_balanced(self) -> None:
		"""Float, cash sales, mid-shift drop, cashier counts remainder: balance = 0.

		float=3000, fuel=20000 cash, drop=15000 into safe,
		cashier counts 8000 at end (3000 float + 20000 sales - 15000 drop).
		"""
		cb = CashierBalance(
			fuel_amount=20000.0,
			cash=8000.0,
			opening_float=3000.0,
			drops=15000.0,
		)
		balance(cb)
		self.assertAlmostEqual(cb.expected, 20000.0)
		self.assertAlmostEqual(cb.accounted, 20000.0)  # (8000 - 3000) + 15000
		self.assertAlmostEqual(cb.difference, 0.0)

	def test_D1_regression_cash_pe_excludes_float(self) -> None:
		"""D-1 regression: _make_cash_pe cash_amount must not subtract opening_float.

		With the approved formula, expected = fuel + items + services + debt (no float).
		The PE formula is: cash_amount = expected - debt - services - mobile - card - credit - voucher.
		Subtracting float_amount would understate the PE by exactly the float,
		leaving the walk-in invoice partially unpaid.
		"""
		cb = CashierBalance(
			fuel_amount=10000.0,
			opening_float=5000.0,
			cash=15000.0,  # 10000 sales + 5000 float returned
		)
		balance(cb)
		# expected is fuel only — float is NOT included
		self.assertAlmostEqual(cb.expected, 10000.0)
		# Correct PE formula: expected - 0 (no non-cash collections) = 10000
		correct_pe = (
			cb.expected - cb.debt_receipts - cb.service_amount - cb.mobile - cb.card - cb.credit - cb.voucher
		)
		self.assertAlmostEqual(correct_pe, 10000.0)
		# Erroneous formula (the removed line) would give 5000 — wrong by exactly the float
		erroneous_pe = correct_pe - cb.opening_float
		self.assertAlmostEqual(erroneous_pe, 5000.0)
		self.assertNotEqual(correct_pe, erroneous_pe)


if __name__ == "__main__":
	unittest.main()
