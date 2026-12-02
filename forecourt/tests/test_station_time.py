"""Tests for station-local time: shift_end is a naive station wall-clock time."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime
from zoneinfo import ZoneInfoNotFoundError

from forecourt.calc.station_time import has_ended, station_local_now

NAIROBI = "Africa/Nairobi"  # UTC+3, no daylight saving
AUCKLAND = "Pacific/Auckland"  # UTC+13 in December
NEW_YORK = "America/New_York"  # UTC-5 in December


def utc(*args: int) -> datetime:
	return datetime(*args, tzinfo=UTC)


class TestStationLocalNow(unittest.TestCase):
	def test_nairobi_is_three_hours_ahead_of_utc(self) -> None:
		self.assertEqual(station_local_now(NAIROBI, utc(2026, 12, 1, 12, 0)), datetime(2026, 12, 1, 15, 0))

	def test_result_is_naive_so_it_compares_with_stored_shift_end(self) -> None:
		self.assertIsNone(station_local_now(NAIROBI, utc(2026, 12, 1, 12, 0)).tzinfo)

	def test_utc_midnight_is_already_morning_in_nairobi(self) -> None:
		self.assertEqual(station_local_now(NAIROBI, utc(2026, 12, 1, 0, 0)), datetime(2026, 12, 1, 3, 0))

	def test_nairobi_midnight_rolls_the_date(self) -> None:
		self.assertEqual(station_local_now(NAIROBI, utc(2026, 12, 1, 21, 0)), datetime(2026, 12, 2, 0, 0))

	def test_zone_behind_utc_keeps_the_earlier_date(self) -> None:
		self.assertEqual(station_local_now(NEW_YORK, utc(2026, 12, 1, 3, 0)), datetime(2026, 11, 30, 22, 0))

	def test_unknown_zone_raises(self) -> None:
		with self.assertRaises(ZoneInfoNotFoundError):
			station_local_now("Mars/Olympus", utc(2026, 12, 1))

	def test_empty_zone_raises_value_error(self) -> None:
		with self.assertRaises(ValueError):
			station_local_now("", utc(2026, 12, 1))


class TestHasEnded(unittest.TestCase):
	NOW = utc(2026, 12, 1, 20, 50)  # Nairobi 23:50 on 1 December

	def test_ended_before_now(self) -> None:
		self.assertTrue(has_ended(datetime(2026, 12, 1, 23, 30), NAIROBI, self.NOW))

	def test_not_ended_ten_minutes_ahead(self) -> None:
		self.assertFalse(has_ended(datetime(2026, 12, 1, 23, 55), NAIROBI, self.NOW))

	def test_boundary_second_either_side_of_midnight(self) -> None:
		midnight = utc(2026, 12, 1, 21, 0)  # Nairobi 00:00:00 on 2 December
		self.assertTrue(has_ended(datetime(2026, 12, 1, 23, 59, 59), NAIROBI, midnight))
		self.assertFalse(has_ended(datetime(2026, 12, 2, 0, 0, 0), NAIROBI, midnight))
		self.assertFalse(has_ended(datetime(2026, 12, 2, 0, 0, 1), NAIROBI, midnight))

	def test_overnight_shift_ending_after_midnight(self) -> None:
		end = datetime(2026, 12, 2, 6, 0)
		self.assertFalse(has_ended(end, NAIROBI, utc(2026, 12, 2, 2, 59)))  # 05:59 in Nairobi
		self.assertTrue(has_ended(end, NAIROBI, utc(2026, 12, 2, 3, 1)))  # 06:01 in Nairobi

	def test_station_ahead_of_server_zone_is_not_missed(self) -> None:
		# 10:00 UTC is 23:00 in Auckland, so a 22:00 end has passed even though it is only 10:00 in UTC.
		self.assertTrue(has_ended(datetime(2026, 12, 1, 22, 0), AUCKLAND, utc(2026, 12, 1, 10, 0)))

	def test_station_behind_server_zone_is_not_flagged_early(self) -> None:
		# 03:00 UTC is 22:00 the day before in New York; a 23:00 end on 30 November has not passed.
		self.assertFalse(has_ended(datetime(2026, 11, 30, 23, 0), NEW_YORK, utc(2026, 12, 1, 3, 0)))
