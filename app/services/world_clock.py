"""Canonical Gregorian display clock for the game's 12 two-hour shijin."""

from datetime import datetime, timedelta

from app.domain.models import GameState
from app.services.npc_autonomy import advance_world_time

START_DATETIME = datetime(900, 1, 1, 23, 0)
SHIJIN_NAMES = (
    "자시", "축시", "인시", "묘시", "진시", "사시",
    "오시", "미시", "신시", "유시", "술시", "해시",
)


def _require_tick(tick: int) -> int:
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
        raise ValueError("world tick must be a non-negative integer")
    return tick


def calendar_datetime_for_tick(tick: int) -> datetime:
    """Map world tick 0 (900-01-01 23:00, 子時) forward in two-hour steps."""
    return START_DATETIME + timedelta(hours=2 * _require_tick(tick))


def shijin_for_hour(hour: int) -> str:
    if isinstance(hour, bool) or not isinstance(hour, int) or not 0 <= hour <= 23:
        raise ValueError("hour must be an integer from 0 to 23")
    if hour in (23, 0):
        index = 0
    else:
        index = (hour - 1) // 2 + 1
    return SHIJIN_NAMES[index]


def format_world_datetime(tick: int) -> str:
    current = calendar_datetime_for_tick(tick)
    return f"서기 {current.year}년 {current.month}월 {current.day}일 {shijin_for_hour(current.hour)}"


def advance_world_time_on_canonical_calendar(
    state: GameState,
    *,
    elapsed_shijin: int,
    world_preconditions_by_tick: dict[int, dict[str, bool]],
) -> GameState:
    """Advance NPC/world systems using timestamps derived from the canonical start."""
    if isinstance(elapsed_shijin, bool) or not isinstance(elapsed_shijin, int) or elapsed_shijin < 0:
        raise ValueError("elapsed_shijin must be a non-negative integer")
    timestamps = {
        tick: format_world_datetime(tick)
        for tick in range(state.world_tick_shijin + 1, state.world_tick_shijin + elapsed_shijin + 1)
    }
    updated = advance_world_time(
        state,
        elapsed_shijin=elapsed_shijin,
        occurred_at_by_tick=timestamps,
        world_preconditions_by_tick=world_preconditions_by_tick,
    )
    if elapsed_shijin == 0:
        return updated
    latest_tick = updated.world_tick_shijin
    world_state = {
        **updated.world_state,
        "last_known_datetime": format_world_datetime(latest_tick),
        "last_known_shijin": latest_tick,
    }
    return GameState.model_validate({
        **updated.model_dump(),
        "world_state": world_state,
    })


__all__ = [
    "START_DATETIME",
    "SHIJIN_NAMES",
    "calendar_datetime_for_tick",
    "shijin_for_hour",
    "format_world_datetime",
    "advance_world_time_on_canonical_calendar",
]
