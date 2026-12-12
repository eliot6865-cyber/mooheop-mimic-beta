from datetime import datetime

import pytest

from app.domain.models import CharacterRecord, GameState
from app.services.world_clock import (
    advance_world_time_on_canonical_calendar,
    calendar_datetime_for_tick,
    format_world_datetime,
    shijin_for_hour,
)


def test_canonical_start_and_two_hour_shijin_boundaries():
    assert calendar_datetime_for_tick(0) == datetime(900, 1, 1, 23, 0)
    assert format_world_datetime(0) == "서기 900년 1월 1일 자시"
    assert calendar_datetime_for_tick(1) == datetime(900, 1, 2, 1, 0)
    assert format_world_datetime(1) == "서기 900년 1월 2일 축시"
    assert format_world_datetime(12) == "서기 900년 1월 2일 자시"


@pytest.mark.parametrize(
    ("hour", "expected"),
    [
        (23, "자시"), (0, "자시"), (1, "축시"), (2, "축시"),
        (3, "인시"), (5, "묘시"), (7, "진시"), (9, "사시"),
        (11, "오시"), (13, "미시"), (15, "신시"), (17, "유시"),
        (19, "술시"), (21, "해시"),
    ],
)
def test_shijin_name_matches_canonical_two_hour_ranges(hour, expected):
    assert shijin_for_hour(hour) == expected


@pytest.mark.parametrize("bad", [True, -1, 1.5, "1"])
def test_world_clock_rejects_invalid_ticks(bad):
    with pytest.raises(ValueError):
        calendar_datetime_for_tick(bad)


def test_world_time_advance_generates_canonical_timestamps_and_persists_last_clock():
    state = GameState(world_state={"weather": "맑음"})
    updated = advance_world_time_on_canonical_calendar(
        state,
        elapsed_shijin=2,
        world_preconditions_by_tick={},
    )
    assert updated.world_tick_shijin == 2
    assert updated.world_state["weather"] == "맑음"
    assert updated.world_state["last_known_datetime"] == "서기 900년 1월 2일 인시"
    assert updated.world_state["last_known_shijin"] == 2


def test_zero_elapsed_world_clock_does_not_mutate_state():
    state = GameState(world_state={"weather": "맑음"})
    assert advance_world_time_on_canonical_calendar(
        state, elapsed_shijin=0, world_preconditions_by_tick={}
    ) == state


@pytest.mark.parametrize(
    "preconditions",
    [
        {True: {"ready": True}},
        {0: {"ready": True}},
        {1: {"ready": 1}},
        {1: {"": True}},
        {1: ["ready"]},
    ],
)
def test_world_time_rejects_malformed_or_out_of_range_preconditions(preconditions):
    with pytest.raises(ValueError):
        advance_world_time_on_canonical_calendar(
            GameState(), elapsed_shijin=1, world_preconditions_by_tick=preconditions
        )


def test_world_time_rejects_preconditions_outside_requested_advance():
    with pytest.raises(ValueError, match="within the requested time advance"):
        advance_world_time_on_canonical_calendar(
            GameState(world_tick_shijin=4),
            elapsed_shijin=2,
            world_preconditions_by_tick={7: {"npc_ready": True}},
        )



def test_canonical_world_clock_advances_character_age_and_records_birthday():
    state = GameState(
        player=CharacterRecord(
            character_id="player", name="주인공", age=0, birth_tick=0,
        ),
        world_tick_shijin=4379,
    )
    updated = advance_world_time_on_canonical_calendar(
        state, elapsed_shijin=1, world_preconditions_by_tick={},
    )
    assert updated.player.age == 1
    assert any(
        event.event_type == "생일"
        and event.related_entities == ["player"]
        and event.result == "주인공 1세"
        for event in updated.events
    )
