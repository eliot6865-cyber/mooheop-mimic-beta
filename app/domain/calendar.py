"""Canonical Gregorian date mapping for two-hour shijin ticks."""

from datetime import datetime, timedelta

START_DATETIME = datetime(900, 1, 1, 23, 0)


def calendar_datetime_for_tick(tick: int) -> datetime:
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
        raise ValueError("world tick must be a non-negative integer")
    return START_DATETIME + timedelta(hours=2 * tick)
