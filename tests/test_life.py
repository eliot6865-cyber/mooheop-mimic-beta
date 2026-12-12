import pytest
from datetime import datetime

from app.domain.calendar import START_DATETIME
from app.domain.models import CharacterRecord, GameState
from app.services.life import advance_character_ages


def test_calendar_age_progression_uses_real_gregorian_anniversary():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        world_tick_shijin=4380,
    )
    updated = advance_character_ages(
        state, current_shijin=4380, occurred_at="서기 901년 1월 1일 자시",
    )
    assert updated.player.age == 1
    assert updated.events[0].event_type == "생일"
    assert updated.events[0].result == "주인공 1세"


def test_age_does_not_advance_before_birthday_and_unknown_birth_date_stays_unknown():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=4380),
        npcs=[CharacterRecord(character_id="npc-a", name="출생일 미상", age=30)],
        world_tick_shijin=4381,
    )
    updated = advance_character_ages(
        state, current_shijin=4381, occurred_at="서기 901년 1월 2일 축시",
    )
    assert updated.player.age == 0
    assert updated.npcs[0].age == 30
    assert updated.events == []


def test_birthday_event_requires_timestamp_and_original_state_is_unchanged():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        world_tick_shijin=4380,
    )
    with pytest.raises(ValueError, match="canonical timestamp"):
        advance_character_ages(state, current_shijin=4380, occurred_at=None)
    assert state.player.age == 0
    assert state.events == []


def test_february_29_birthday_uses_gregorian_leap_year_rules():
    birth_date = datetime(904, 2, 29, 23, 0)
    before_birthday = datetime(905, 2, 28, 23, 0)
    after_birthday = datetime(905, 3, 1, 1, 0)
    birth_tick = int((birth_date - START_DATETIME).total_seconds() // 7200)
    before_tick = int((before_birthday - START_DATETIME).total_seconds() // 7200)
    after_tick = int((after_birthday - START_DATETIME).total_seconds() // 7200)
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=birth_tick),
        world_tick_shijin=before_tick,
    )
    before = advance_character_ages(
        state, current_shijin=before_tick, occurred_at="서기 905년 2월 28일 자시",
    )
    assert before.player.age == 0
    after_state = GameState.model_validate({
        **before.model_dump(),
        "world_tick_shijin": after_tick,
    })
    after = advance_character_ages(
        after_state, current_shijin=after_tick, occurred_at="서기 905년 3월 1일 축시",
    )
    assert after.player.age == 1



def test_family_and_life_services_are_available_from_public_package():
    from app import services

    assert services.advance_character_ages is advance_character_ages
    assert callable(services.create_family)
    assert callable(services.record_marriage)
    assert callable(services.record_childbirth)
    assert callable(services.end_marriage)
    assert callable(services.record_succession)



@pytest.mark.parametrize("current_shijin", [True, -1, 1.5])
def test_age_progression_rejects_invalid_world_tick_values(current_shijin):
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        world_tick_shijin=0,
    )
    with pytest.raises(ValueError, match="current world tick"):
        advance_character_ages(
            state, current_shijin=current_shijin, occurred_at="서기 900년 1월 1일 자시",
        )


def test_age_progression_rejects_age_that_exceeds_calendar_derived_age():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=5, birth_tick=0),
        world_tick_shijin=4380,
    )
    with pytest.raises(ValueError, match="cannot move backwards"):
        advance_character_ages(
            state, current_shijin=4380, occurred_at="서기 901년 1월 1일 자시",
        )


def test_age_progression_rejects_duplicate_birthday_event_id():
    from app.domain.models import EventRecord

    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        events=[
            EventRecord(
                event_id="birthday:player:1",
                occurred_at="서기 901년 1월 1일 자시",
                event_type="생일",
                result="주인공 1세",
            )
        ],
        world_tick_shijin=4380,
    )
    with pytest.raises(ValueError, match="event ID already exists"):
        advance_character_ages(
            state, current_shijin=4380, occurred_at="서기 901년 1월 1일 자시",
        )
