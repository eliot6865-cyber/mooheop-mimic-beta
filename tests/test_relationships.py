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



def npc_pair_state():
    return GameState(
        npcs=[
            CharacterRecord(character_id="npc-a", name="NPC A"),
            CharacterRecord(character_id="npc-b", name="NPC B"),
        ],
        world_tick_shijin=4,
    )


def npc_consent_event(event_id, subject_id, partner_id, status):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 2일 진시",
        related_entities=[subject_id, partner_id],
        event_type="관계 변화",
        cause="NPC가 혼인 의사를 직접 표현함",
        result=status,
    )


def test_npc_marriage_consent_records_each_direction_and_withdrawal():
    from app.services.relationships import record_npc_marriage_consent

    state = npc_pair_state()
    first = record_npc_marriage_consent(
        state,
        subject_id="npc-a",
        partner_id="npc-b",
        status="동의",
        event=npc_consent_event("consent-a-1", "npc-a", "npc-b", "동의"),
        current_shijin=4,
    )
    second = record_npc_marriage_consent(
        first,
        subject_id="npc-b",
        partner_id="npc-a",
        status="동의",
        event=npc_consent_event("consent-b-1", "npc-b", "npc-a", "동의"),
        current_shijin=4,
    )
    withdrawn = record_npc_marriage_consent(
        second,
        subject_id="npc-a",
        partner_id="npc-b",
        status="철회",
        event=npc_consent_event("consent-a-2", "npc-a", "npc-b", "철회"),
        current_shijin=4,
    )

    by_pair = {
        (item.subject_id, item.target_id): item
        for item in withdrawn.relationships
    }
    assert by_pair[("npc-a", "npc-b")].promises[-1]["status"] == "철회"
    assert by_pair[("npc-b", "npc-a")].promises[-1]["status"] == "동의"
    assert len(withdrawn.events) == 3
    assert state.relationships == []


def test_npc_marriage_consent_rejects_player_unknown_partner_and_mismatched_event():
    from app.services.relationships import record_npc_marriage_consent

    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[
            CharacterRecord(character_id="npc-a", name="NPC A"),
            CharacterRecord(character_id="npc-b", name="NPC B"),
        ],
        world_tick_shijin=4,
    )
    with pytest.raises(ValueError, match="two known NPCs"):
        record_npc_marriage_consent(
            state,
            subject_id="player",
            partner_id="npc-a",
            status="동의",
            event=EventRecord(
                event_id="player-consent",
                occurred_at="시각",
                related_entities=["player", "npc-a"],
                event_type="관계 변화",
                result="동의",
            ),
            current_shijin=4,
        )
    with pytest.raises(ValueError, match="two known NPCs"):
        record_npc_marriage_consent(
            state,
            subject_id="npc-a",
            partner_id="missing",
            status="동의",
            event=EventRecord(
                event_id="unknown-consent",
                occurred_at="시각",
                related_entities=["npc-a", "missing"],
                event_type="관계 변화",
                result="동의",
            ),
            current_shijin=4,
        )
    with pytest.raises(ValueError, match="matching relationship event"):
        record_npc_marriage_consent(
            state,
            subject_id="npc-a",
            partner_id="npc-b",
            status="동의",
            event=EventRecord(
                event_id="wrong-consent",
                occurred_at="시각",
                related_entities=["npc-a", "npc-b"],
                event_type="관계 변화",
                result="철회",
            ),
            current_shijin=4,
        )



def test_npc_marriage_consent_can_only_be_consumed_once_while_active():
    from app.services.relationships import record_npc_marriage_consent

    state = npc_pair_state()
    consented = record_npc_marriage_consent(
        state,
        subject_id="npc-a",
        partner_id="npc-b",
        status="동의",
        event=npc_consent_event("consent-active", "npc-a", "npc-b", "동의"),
        current_shijin=4,
    )
    consumed = record_npc_marriage_consent(
        consented,
        subject_id="npc-a",
        partner_id="npc-b",
        status="사용됨",
        event=npc_consent_event("consent-used", "npc-a", "npc-b", "사용됨"),
        current_shijin=4,
    )
    assert consumed.relationships[0].promises[-1]["status"] == "사용됨"

    with pytest.raises(ValueError, match="only active marriage consent"):
        record_npc_marriage_consent(
            consumed,
            subject_id="npc-a",
            partner_id="npc-b",
            status="사용됨",
            event=npc_consent_event("consent-used-again", "npc-a", "npc-b", "사용됨"),
            current_shijin=4,
        )
