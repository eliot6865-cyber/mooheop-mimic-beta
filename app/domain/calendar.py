"""Canonical Gregorian date mapping for two-hour shijin ticks."""

from datetime import datetime, timedelta

START_DATETIME = datetime(900, 1, 1, 23, 0)
SHIJIN_NAMES = (
    "자시", "축시", "인시", "묘시", "진시", "사시",
    "오시", "미시", "신시", "유시", "술시", "해시",
)


def calendar_datetime_for_tick(tick: int) -> datetime:
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
        raise ValueError("world tick must be a non-negative integer")
    return START_DATETIME + timedelta(hours=2 * tick)


def shijin_for_hour(hour: int) -> str:
    if isinstance(hour, bool) or not isinstance(hour, int) or not 0 <= hour <= 23:
        raise ValueError("hour must be an integer from 0 to 23")
    index = 0 if hour in (23, 0) else (hour - 1) // 2 + 1
    return SHIJIN_NAMES[index]


def format_world_datetime(tick: int) -> str:
    current = calendar_datetime_for_tick(tick)
    return f"서기 {current.year}년 {current.month}월 {current.day}일 {shijin_for_hour(current.hour)}"
