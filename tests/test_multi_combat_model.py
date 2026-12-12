import pytest

from app.domain.models import CombatEncounterRecord


def multi_encounter(**overrides):
    data = {
        "encounter_id": "multi-encounter",
        "participant_ids": ["player", "npc-a", "npc-b"],
        "turn_order": ["player", "npc-a", "npc-b"],
        "ap_per_round": {"player": 2, "npc-a": 2, "npc-b": 2},
        "ap_remaining": {"player": 2, "npc-a": 2, "npc-b": 2},
        "current_actor_id": "player",
        "location_id": "yard",
        "started_at_shijin": 0,
        "side_by_participant": {
            "player": "allies",
            "npc-a": "enemies",
            "npc-b": "enemies",
        },
    }
    data.update(overrides)
    return CombatEncounterRecord(**data)


def test_multi_participant_encounter_accepts_three_participants_and_explicit_sides():
    encounter = multi_encounter()
    assert encounter.participant_ids == ["player", "npc-a", "npc-b"]
    assert encounter.side_by_participant["npc-a"] == encounter.side_by_participant["npc-b"]
    assert encounter.side_by_participant["player"] != encounter.side_by_participant["npc-a"]


def test_multi_participant_encounter_requires_explicit_side_map():
    with pytest.raises(ValueError, match="explicit side map"):
        multi_encounter(side_by_participant={})


def test_multi_participant_encounter_requires_two_distinct_sides():
    with pytest.raises(ValueError, match="at least two opposing sides"):
        multi_encounter(side_by_participant={
            "player": "allies", "npc-a": "allies", "npc-b": "allies"
        })


def test_multi_participant_encounter_requires_complete_unique_turn_order():
    with pytest.raises(ValueError, match="every participant exactly once"):
        multi_encounter(turn_order=["player", "npc-a"])


def test_legacy_one_vs_one_encounter_remains_valid_without_side_map():
    encounter = CombatEncounterRecord(
        encounter_id="legacy-1v1",
        participant_ids=["player", "npc-a"],
        turn_order=["player", "npc-a"],
        ap_per_round={"player": 2, "npc-a": 2},
        ap_remaining={"player": 2, "npc-a": 2},
        current_actor_id="player",
        location_id="yard",
        started_at_shijin=0,
    )
    assert encounter.side_by_participant == {}


def test_multi_participant_ended_encounter_records_winning_side():
    encounter = multi_encounter(
        status="종료",
        current_actor_id=None,
        winner_id="npc-a",
        winner_side_id="enemies",
    )
    assert encounter.winner_side_id == "enemies"
