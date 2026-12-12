import pytest
from pydantic import ValidationError

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.player_relationship_actions import PlayerRelationshipActions
from app.services.session import GameSession


def make_session():
    return GameSession(GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[CharacterRecord(character_id="npc-a", name="NPC A")],
        world_tick_shijin=4,
    ))


def relationship_event(event_id="relationship-player-1"):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 2일 진시",
        related_entities=["player", "npc-a"],
        event_type="관계 변화",
        cause="함께 위험을 극복함",
        result="주인공이 상대에 대한 평가를 갱신함",
    )


def test_player_relationship_action_binds_subject_to_session_player():
    session = make_session()
    result = PlayerRelationshipActions(session).record_change(
        "npc-a",
        changes={"affection": 25, "trust": {"level": "상승"}},
        event=relationship_event(),
        expected_world_tick=4,
    )
    assert len(result.relationships) == 1
    relationship = result.relationships[0]
    assert relationship.subject_id == "player"
    assert relationship.target_id == "npc-a"
    assert relationship.affection == 25
    assert relationship.trust == {"level": "상승"}
    assert result.events[-1].event_id == "relationship-player-1"
    assert session.snapshot() == result


def test_player_relationship_action_does_not_expose_npc_internal_assessment():
    session = make_session()
    actions = PlayerRelationshipActions(session)
    actions.record_change(
        "npc-a", changes={"affection": 25}, event=relationship_event(),
    )
    assert [(r.subject_id, r.target_id) for r in session.snapshot().relationships] == [
        ("player", "npc-a")
    ]


def test_player_relationship_action_rejects_unknown_target_without_mutation():
    session = make_session()
    with pytest.raises(ValueError, match="unknown character"):
        PlayerRelationshipActions(session).record_change(
            "unknown", changes={"affection": 10},
            event=EventRecord(
                event_id="unknown-target", occurred_at="시각",
                related_entities=["player", "unknown"], event_type="관계 변화",
            ),
        )
    assert session.snapshot().relationships == []
    assert session.snapshot().events == []


def test_player_relationship_action_rejects_invalid_axis_and_value_atomically():
    session = make_session()
    with pytest.raises(ValueError, match="unknown relationship axes"):
        PlayerRelationshipActions(session).record_change(
            "npc-a", changes={"romance": 100}, event=relationship_event(),
        )
    with pytest.raises(ValidationError):
        PlayerRelationshipActions(session).record_change(
            "npc-a", changes={"affection": 101},
            event=relationship_event("relationship-player-2"),
        )
    assert session.snapshot().relationships == []
    assert session.snapshot().events == []


def test_player_relationship_action_rejects_stale_tick_and_duplicate_event():
    session = make_session()
    actions = PlayerRelationshipActions(session)
    with pytest.raises(ValueError, match="world clock changed"):
        actions.record_change(
            "npc-a", changes={"affection": 10},
            event=relationship_event(), expected_world_tick=3,
        )
    actions.record_change(
        "npc-a", changes={"affection": 10}, event=relationship_event(),
    )
    with pytest.raises(ValueError, match="already exists"):
        actions.record_change(
            "npc-a", changes={"affection": 20}, event=relationship_event(),
        )
    assert session.snapshot().relationships[0].affection == 10
    assert len(session.snapshot().events) == 1


def test_player_relationship_action_requires_player_character():
    session = GameSession(GameState(world_tick_shijin=4))
    with pytest.raises(ValueError, match="player character has not been created"):
        PlayerRelationshipActions(session).record_change(
            "npc-a", changes={"affection": 10}, event=relationship_event(),
        )
