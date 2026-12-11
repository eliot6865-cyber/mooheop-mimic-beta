import pytest

from app.domain.models import CharacterRecord, GameState, QuestRecord
from app.services.quests import (
    accept_quest,
    allocate_quest_shared_reward,
    record_quest_contribution,
    update_quest_participation,
)


def quest_state(mode="선점", grade="B"):
    return GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[
            CharacterRecord(character_id="npc-a", name="甲"),
            CharacterRecord(character_id="npc-b", name="乙"),
        ],
        quests=[QuestRecord(
            quest_id="quest-1",
            grade=grade,
            acceptance_mode=mode,
            status="모집중",
        )],
    )


def test_exclusive_quest_reserves_first_acceptor_then_reopens_by_grade():
    state = accept_quest(
        quest_state(), quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    quest = state.quests[0]
    assert quest.reserved_by == "npc-a"
    assert quest.reopen_at_shijin == 2
    state_at_one = GameState.model_validate({
        **state.model_dump(),
        "world_tick_shijin": 1,
    })
    with pytest.raises(ValueError, match="still reserved"):
        accept_quest(
            state_at_one, quest_id="quest-1", character_id="npc-b", current_shijin=1
        )
    state = GameState.model_validate({
        **state.model_dump(),
        "world_tick_shijin": 2,
    })
    joined = accept_quest(
        state, quest_id="quest-1", character_id="npc-b", current_shijin=2
    )
    assert {p.character_id for p in joined.quest_participations} == {"npc-a", "npc-b"}
    assert joined.quests[0].reserved_by == "npc-a"


def test_larger_grade_has_a_longer_exclusive_reopening_window():
    low = accept_quest(
        quest_state(grade="D"), quest_id="quest-1",
        character_id="npc-a", current_shijin=0,
    )
    high = accept_quest(
        quest_state(grade="SS"), quest_id="quest-1",
        character_id="npc-a", current_shijin=0,
    )
    assert low.quests[0].reopen_at_shijin == 1
    assert high.quests[0].reopen_at_shijin == 4


def test_reservation_owner_abandonment_releases_exclusive_quest_immediately():
    state = accept_quest(
        quest_state(), quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    state = update_quest_participation(
        state, quest_id="quest-1", character_id="npc-a",
        status="포기", current_shijin=0,
    )
    assert state.quests[0].reserved_by is None
    assert state.quests[0].reopen_at_shijin == 0
    joined = accept_quest(
        state, quest_id="quest-1", character_id="npc-b", current_shijin=0
    )
    assert joined.quests[0].reserved_by == "npc-b"


def test_cooperative_quest_accepts_multiple_participants_immediately():
    state = quest_state(mode="협력")
    state = accept_quest(
        state, quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    state = accept_quest(
        state, quest_id="quest-1", character_id="npc-b", current_shijin=0
    )
    assert len(state.quest_participations) == 2
    assert state.quests[0].reserved_by is None


def test_contribution_recording_and_shared_reward_allocation():
    state = quest_state(mode="협력")
    for character_id in ("npc-a", "npc-b"):
        state = accept_quest(
            state, quest_id="quest-1", character_id=character_id, current_shijin=0
        )
    for component in (
        "damage", "kills", "ally_protection", "suppression",
        "dangerous_engagement", "outcome_impact",
    ):
        state = record_quest_contribution(
            state, quest_id="quest-1", character_id="npc-a",
            category=f"combat.{component}", rating=100,
        )
    state = record_quest_contribution(
        state, quest_id="quest-1", character_id="npc-b",
        category="investigation", rating=100,
    )
    allocation = allocate_quest_shared_reward(
        state, quest_id="quest-1", total_units=100
    )
    assert sum(allocation.values()) == 100
    assert allocation["npc-a"] > allocation["npc-b"]


def test_quest_state_rejects_duplicate_participation_and_unknown_references():
    state = quest_state(mode="협력")
    state = accept_quest(
        state, quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    payload = state.model_dump()
    payload["quest_participations"].append(payload["quest_participations"][0])
    with pytest.raises(ValueError, match="duplicate quest participation"):
        GameState.model_validate(payload)
    with pytest.raises(ValueError, match="unknown quest participant"):
        accept_quest(
            state, quest_id="quest-1", character_id="missing", current_shijin=0
        )


def test_contribution_rejects_unknown_category_and_invalid_score():
    state = quest_state(mode="협력")
    state = accept_quest(
        state, quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    with pytest.raises(ValueError, match="unknown quest contribution"):
        record_quest_contribution(
            state, quest_id="quest-1", character_id="npc-a",
            category="stealth", rating=10,
        )
    with pytest.raises(ValueError):
        record_quest_contribution(
            state, quest_id="quest-1", character_id="npc-a",
            category="combat.damage", rating=101,
        )



def test_completed_reservation_owner_releases_reservation_cleanly():
    state = accept_quest(
        quest_state(), quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    state = update_quest_participation(
        state, quest_id="quest-1", character_id="npc-a",
        status="완료", current_shijin=0,
    )
    assert state.quests[0].reserved_by is None
    assert state.quest_participations[0].status == "완료"


def test_completed_participant_cannot_reaccept_the_same_quest():
    state = quest_state(mode="협력")
    state = accept_quest(
        state, quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    state = update_quest_participation(
        state, quest_id="quest-1", character_id="npc-a",
        status="완료", current_shijin=0,
    )
    with pytest.raises(ValueError, match="completed participant"):
        accept_quest(
            state, quest_id="quest-1", character_id="npc-a", current_shijin=0
        )


def test_participation_clock_rejects_boolean_timestamp():
    state = quest_state(mode="협력")
    state = accept_quest(
        state, quest_id="quest-1", character_id="npc-a", current_shijin=0
    )
    with pytest.raises(ValueError, match="current world clock"):
        update_quest_participation(
            state, quest_id="quest-1", character_id="npc-a",
            status="진행중", current_shijin=True,
        )
