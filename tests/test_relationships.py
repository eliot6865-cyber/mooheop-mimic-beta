import pytest
from pydantic import ValidationError

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.relationships import record_relationship_change


def relationship_state():
    return GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[CharacterRecord(character_id="npc-a", name="NPC A")],
        world_tick_shijin=4,
    )


def relationship_event(event_id="relationship-1"):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 2일 진시",
        related_entities=["player", "npc-a"],
        event_type="관계 변화",
        cause="함께 위험을 극복함",
        result="신뢰가 변화함",
    )


def test_relationship_change_updates_one_axis_and_preserves_other_axes():
    state = relationship_state()
    first = record_relationship_change(
        state,
        subject_id="player",
        target_id="npc-a",
        changes={"affection": 25, "trust": {"level": "상승"}},
        event=relationship_event(),
        current_shijin=4,
    )
    assert first.relationships[0].affection == 25
    assert first.relationships[0].trust == {"level": "상승"}
    assert first.relationships[0].wariness is None
    second = record_relationship_change(
        first,
        subject_id="player",
        target_id="npc-a",
        changes={"affection": 30},
        event=relationship_event("relationship-2"),
        current_shijin=4,
    )
    assert len(second.relationships) == 1
    assert second.relationships[0].affection == 30
    assert second.relationships[0].trust == {"level": "상승"}
    assert second.relationships[0].cause_event_id == "relationship-2"
    assert len(second.events) == 2
    assert state.relationships == []


def test_relationship_change_requires_valid_event_time_participants_and_axis():
    state = relationship_state()
    with pytest.raises(ValueError, match="current world clock"):
        record_relationship_change(
            state, subject_id="player", target_id="npc-a",
            changes={"affection": 10}, event=relationship_event(), current_shijin=3,
        )
    with pytest.raises(ValueError, match="unknown relationship axes"):
        record_relationship_change(
            state, subject_id="player", target_id="npc-a",
            changes={"love": 10}, event=relationship_event(), current_shijin=4,
        )
    with pytest.raises(ValidationError):
        record_relationship_change(
            state, subject_id="player", target_id="npc-a",
            changes={"affection": 101}, event=relationship_event(), current_shijin=4,
        )
    with pytest.raises(ValueError, match="both characters"):
        record_relationship_change(
            state, subject_id="player", target_id="npc-a",
            changes={"affection": 10},
            event=EventRecord(
                event_id="wrong-event", occurred_at="시각",
                related_entities=["player"], event_type="관계 변화",
            ),
            current_shijin=4,
        )
    assert state.relationships == []
    assert state.events == []


def test_relationship_change_rejects_duplicate_directed_pair_records():
    state = relationship_state()
    record = record_relationship_change(
        state, subject_id="player", target_id="npc-a",
        changes={"affection": 10}, event=relationship_event(), current_shijin=4,
    ).relationships[0]
    duplicate_state = GameState.model_validate({
        **state.model_dump(),
        "relationships": [record.model_dump(), record.model_dump()],
        "events": [relationship_event().model_dump()],
    })
    with pytest.raises(ValueError, match="duplicate directed relationship"):
        record_relationship_change(
            duplicate_state, subject_id="player", target_id="npc-a",
            changes={"affection": 20}, event=relationship_event("relationship-2"),
            current_shijin=4,
        )
