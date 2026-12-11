import pytest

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
