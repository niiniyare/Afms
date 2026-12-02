"""Station-local time helpers — pure Python, no frappe imports.

Shift windows are stored as naive wall-clock datetimes in the station's time zone, so "has this
shift ended" must be answered against the current time in that zone, not the server's.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo


def station_local_now(tz_name: str, now_utc: datetime | None = None) -> datetime:
	"""Current wall-clock time (naive) in ``tz_name``. Raises ZoneInfoNotFound for an unknown zone."""
	now_utc = now_utc or datetime.now(UTC)
	if now_utc.tzinfo is None:
		now_utc = now_utc.replace(tzinfo=UTC)
	return now_utc.astimezone(ZoneInfo(tz_name)).replace(tzinfo=None)


def has_ended(shift_end: datetime, tz_name: str, now_utc: datetime | None = None) -> bool:
	"""True when the naive station-local ``shift_end`` is before the current time in ``tz_name``."""
	return shift_end < station_local_now(tz_name, now_utc)
