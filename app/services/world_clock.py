"""Canonical Gregorian display clock for the game's 12 two-hour shijin."""

from app.domain.calendar import (
    START_DATETIME,
    SHIJIN_NAMES,
    calendar_datetime_for_tick,
    format_world_datetime,
    shijin_for_hour,
)
from app.domain.models import GameState
from app.services.npc_autonomy import advance_world_time


def _require_tick(tick: int) -> int:
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
        raise ValueError("world tick must be a non-negative integer")
    return tick


def _validate_world_preconditions(
    world_preconditions_by_tick: dict[int, dict[str, bool]],
    *,
    first_tick: int,
    last_tick: int,
) -> dict[int, dict[str, bool]]:
    if not isinstance(world_preconditions_by_tick, dict):
        raise ValueError("world_preconditions_by_tick must be a mapping")
    validated: dict[int, dict[str, bool]] = {}
    for tick, facts in world_preconditions_by_tick.items():
        if isinstance(tick, bool) or not isinstance(tick, int):
            raise ValueError("world precondition tick keys must be integers")
        if tick < first_tick or tick > last_tick:
            raise ValueError("world precondition tick must fall within the requested time advance")
        if not isinstance(facts, dict):
            raise ValueError("world preconditions for each tick must be a mapping")
        normalized: dict[str, bool] = {}
        for key, value in facts.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError("world precondition names must be non-empty strings")
            if type(value) is not bool:
                raise ValueError("world precondition values must be booleans")
            normalized[key] = value
        validated[tick] = normalized
    return validated


def advance_world_time_on_canonical_calendar(
    state: GameState,
    *,
    elapsed_shijin: int,
    world_preconditions_by_tick: dict[int, dict[str, bool]],
) -> GameState:
    """Advance NPC/world systems using timestamps derived from the canonical start."""
    if isinstance(elapsed_shijin, bool) or not isinstance(elapsed_shijin, int) or elapsed_shijin < 0:
        raise ValueError("elapsed_shijin must be a non-negative integer")
    first_tick = state.world_tick_shijin + 1
    last_tick = state.world_tick_shijin + elapsed_shijin
    validated_preconditions = _validate_world_preconditions(
        world_preconditions_by_tick,
        first_tick=first_tick,
        last_tick=last_tick,
    )
    timestamps = {
        tick: format_world_datetime(tick)
        for tick in range(state.world_tick_shijin + 1, state.world_tick_shijin + elapsed_shijin + 1)
    }
    updated = advance_world_time(
        state,
        elapsed_shijin=elapsed_shijin,
        occurred_at_by_tick=timestamps,
        world_preconditions_by_tick=validated_preconditions,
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
