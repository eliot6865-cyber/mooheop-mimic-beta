import pytest
from pydantic import ValidationError

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.family import (
    create_family,
    end_marriage,
    record_childbirth,
    record_marriage,
    record_succession,
)


def _event(event_id, event_type, *ids):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 1일 자시",
        event_type=event_type,
        related_entities=list(ids),
    )


def _state():
    return GameState(
        player=CharacterRecord(character_id="a", name="가주"),
        npcs=[
            CharacterRecord(character_id="b", name="배우자"),
            CharacterRecord(character_id="c", name="자녀"),
            CharacterRecord(character_id="d", name="외부 인물"),
        ],
        world_tick_shijin=10,
    )


def test_family_lifecycle_transitions_are_atomic_and_preserve_events():
    state = _state()
    state = create_family(
        state, family_id="f1", name="가문", founder_id="a",
        event=_event("e1", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f1", marriage_id="m1", partner_ids=["a", "b"],
        event=_event("e2", "혼인", "a", "b"), current_shijin=10,
    )
    state = record_childbirth(
        state, family_id="f1", relation_id="r1", parent_ids=["a", "b"],
        child_id="c", event=_event("e3", "출생", "a", "b", "c"),
        current_shijin=10,
    )
    state = record_succession(
        state, family_id="f1", succession_id="s1", predecessor_id="a",
        successor_id="c", event=_event("e4", "가주 승계", "a", "c"),
        current_shijin=10,
    )
    state = end_marriage(
        state, family_id="f1", marriage_id="m1", status="해소",
        event=_event("e5", "혼인 해소", "a", "b"), current_shijin=10,
    )
    family = state.families[0]
    assert family.member_ids == ["a", "b", "c"]
    assert family.head_id == "c"
    assert family.marriages[0].status == "해소"
    assert family.marriages[0].ended_at_shijin == 10
    assert family.marriages[0].ended_event_id == "e5"
    assert family.parent_child[0].child_id == "c"
    assert family.succession_history[0].successor_id == "c"
    assert [event.event_id for event in state.events] == ["e1", "e2", "e3", "e4", "e5"]


def test_marriage_failure_does_not_mutate_original_state():
    state = create_family(
        _state(), family_id="f1", name="가문", founder_id="a",
        event=_event("e1", "가문 창설", "a"), current_shijin=10,
    )
    with pytest.raises(ValueError, match="unknown character"):
        record_marriage(
            state, family_id="f1", marriage_id="m1", partner_ids=["a", "missing"],
            event=_event("e2", "혼인", "a", "missing"), current_shijin=10,
        )
    assert state.families[0].member_ids == ["a"]
    assert [event.event_id for event in state.events] == ["e1"]


def test_family_transition_rejects_wrong_clock_or_missing_event_participant():
    state = _state()
    with pytest.raises(ValueError, match="world clock"):
        create_family(
            state, family_id="f1", name="가문", founder_id="a",
            event=_event("e1", "가문 창설", "a"), current_shijin=9,
        )
    with pytest.raises(ValueError, match="every affected"):
        create_family(
            state, family_id="f1", name="가문", founder_id="a",
            event=_event("e2", "가문 창설"), current_shijin=10,
        )


def test_family_rejects_second_succession_from_old_head():
    state = create_family(
        _state(), family_id="f1", name="가문", founder_id="a",
        event=_event("e1", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f1", marriage_id="m1", partner_ids=["a", "b"],
        event=_event("e2", "혼인", "a", "b"), current_shijin=10,
    )
    state = record_succession(
        state, family_id="f1", succession_id="s1", predecessor_id="a",
        successor_id="b", event=_event("e3", "가주 승계", "a", "b"),
        current_shijin=10,
    )
    with pytest.raises(ValueError, match="current family head"):
        record_succession(
            state, family_id="f1", succession_id="s2", predecessor_id="a",
            successor_id="b", event=_event("e4", "가주 승계", "a", "b"),
            current_shijin=10,
        )


def test_childbirth_sets_newborn_age_and_birth_tick():
    state = create_family(
        _state(), family_id="f1", name="가문", founder_id="a",
        event=_event("e-family-birth", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f1", marriage_id="m1", partner_ids=["a", "b"],
        event=_event("e-family-marriage", "혼인", "a", "b"), current_shijin=10,
    )
    updated = record_childbirth(
        state, family_id="f1", relation_id="r-newborn", parent_ids=["a", "b"],
        child_id="c", event=_event("e-newborn", "출생", "a", "b", "c"),
        current_shijin=10,
    )
    child = next(npc for npc in updated.npcs if npc.character_id == "c")
    assert child.age == 0
    assert child.birth_tick == 10


def test_game_state_rejects_marriage_event_with_wrong_type_or_partners():
    state = create_family(
        _state(), family_id="f1", name="가문", founder_id="a",
        event=_event("family-create", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f1", marriage_id="m1", partner_ids=["a", "b"],
        event=_event("marriage-event", "혼인", "a", "b"), current_shijin=10,
    )
    tampered = [
        event.model_copy(update={"event_type": "출생"}).model_dump()
        if event.event_id == "marriage-event" else event.model_dump()
        for event in state.events
    ]
    with pytest.raises(ValueError, match="invalid marriage event"):
        GameState.model_validate({**state.model_dump(), "events": tampered})


def test_game_state_rejects_birth_event_missing_parent_or_child_reference():
    state = create_family(
        _state(), family_id="f1", name="가문", founder_id="a",
        event=_event("family-create", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f1", marriage_id="m1", partner_ids=["a", "b"],
        event=_event("marriage-event", "혼인", "a", "b"), current_shijin=10,
    )
    state = record_childbirth(
        state, family_id="f1", relation_id="r1", parent_ids=["a", "b"],
        child_id="c", event=_event("birth-event", "출생", "a", "b", "c"),
        current_shijin=10,
    )
    tampered = [
        event.model_copy(update={"related_entities": ["a", "b"]}).model_dump()
        if event.event_id == "birth-event" else event.model_dump()
        for event in state.events
    ]
    with pytest.raises(ValueError, match="invalid birth event"):
        GameState.model_validate({**state.model_dump(), "events": tampered})


def test_game_state_rejects_succession_event_with_wrong_type_or_participants():
    state = create_family(
        _state(), family_id="f1", name="가문", founder_id="a",
        event=_event("family-create", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f1", marriage_id="m1", partner_ids=["a", "b"],
        event=_event("marriage-event", "혼인", "a", "b"), current_shijin=10,
    )
    state = record_succession(
        state, family_id="f1", succession_id="s1", predecessor_id="a",
        successor_id="b", event=_event("succession-event", "가주 승계", "a", "b"),
        current_shijin=10,
    )
    tampered = [
        event.model_copy(update={"event_type": "혼인"}).model_dump()
        if event.event_id == "succession-event" else event.model_dump()
        for event in state.events
    ]
    with pytest.raises(ValueError, match="invalid succession event"):
        GameState.model_validate({**state.model_dump(), "events": tampered})



def _state_with_recorded_childbirth():
    state = create_family(
        _state(), family_id="f-lineage", name="가문", founder_id="a",
        event=_event("lineage-family", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f-lineage", marriage_id="m-lineage", partner_ids=["a", "b"],
        event=_event("lineage-marriage", "혼인", "a", "b"), current_shijin=10,
    )
    return record_childbirth(
        state, family_id="f-lineage", relation_id="r-lineage", parent_ids=["a", "b"],
        child_id="c", event=_event("lineage-birth", "출생", "a", "b", "c"),
        current_shijin=10,
    )


def test_game_state_rejects_child_birth_tick_that_differs_from_lineage_record():
    state = _state_with_recorded_childbirth()
    changed_npcs = [
        npc.model_copy(update={"birth_tick": 9}).model_dump()
        if npc.character_id == "c" else npc.model_dump()
        for npc in state.npcs
    ]
    with pytest.raises(ValueError, match="differs from the child's birth tick"):
        GameState.model_validate({**state.model_dump(), "npcs": changed_npcs})


def test_game_state_rejects_parent_born_after_recorded_child():
    state = _state_with_recorded_childbirth()
    changed_player = state.player.model_copy(update={"birth_tick": 11}).model_dump()
    with pytest.raises(ValueError, match="parent was born after the child"):
        GameState.model_validate({
            **state.model_dump(),
            "player": changed_player,
            "world_tick_shijin": 12,
        })



def test_game_state_rejects_family_head_that_disagrees_with_succession_history():
    state = create_family(
        _state(), family_id="f-head-history", name="가문", founder_id="a",
        event=_event("head-family", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f-head-history", marriage_id="head-marriage",
        partner_ids=["a", "c"],
        event=_event("head-marriage-event", "혼인", "a", "c"), current_shijin=10,
    )
    state = record_succession(
        state, family_id="f-head-history", succession_id="head-succession",
        predecessor_id="a", successor_id="c",
        event=_event("head-succession-event", "가주 승계", "a", "c"),
        current_shijin=10,
    )
    tampered_family = state.families[0].model_copy(update={"head_id": "a"}).model_dump()
    with pytest.raises(ValueError, match="head does not match its succession history"):
        GameState.model_validate({
            **state.model_dump(),
            "families": [tampered_family],
        })



def test_game_state_rejects_marriage_end_event_with_wrong_type_or_partners():
    state = create_family(
        _state(), family_id="f-end-event", name="가문", founder_id="a",
        event=_event("end-family", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f-end-event", marriage_id="end-marriage",
        partner_ids=["a", "b"],
        event=_event("end-marriage-start", "혼인", "a", "b"), current_shijin=10,
    )
    state = end_marriage(
        state, family_id="f-end-event", marriage_id="end-marriage",
        status="해소",
        event=_event("end-marriage-event", "혼인 해소", "a", "b"),
        current_shijin=10,
    )
    wrong_type = [
        event.model_copy(update={"event_type": "사별"}).model_dump()
        if event.event_id == "end-marriage-event" else event.model_dump()
        for event in state.events
    ]
    with pytest.raises(ValueError, match="invalid marriage end event"):
        GameState.model_validate({**state.model_dump(), "events": wrong_type})

    wrong_partners = [
        event.model_copy(update={"related_entities": ["a"]}).model_dump()
        if event.event_id == "end-marriage-event" else event.model_dump()
        for event in state.events
    ]
    with pytest.raises(ValueError, match="invalid marriage end event"):
        GameState.model_validate({**state.model_dump(), "events": wrong_partners})


def test_game_state_rejects_ended_marriage_without_end_event_reference():
    state = create_family(
        _state(), family_id="f-end-missing", name="가문", founder_id="a",
        event=_event("missing-family", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f-end-missing", marriage_id="missing-marriage",
        partner_ids=["a", "b"],
        event=_event("missing-marriage-start", "혼인", "a", "b"), current_shijin=10,
    )
    state = end_marriage(
        state, family_id="f-end-missing", marriage_id="missing-marriage",
        status="해소",
        event=_event("missing-marriage-end", "혼인 해소", "a", "b"),
        current_shijin=10,
    )
    tampered_family = state.families[0].model_copy(update={
        "marriages": [
            state.families[0].marriages[0].model_copy(update={"ended_event_id": None})
        ]
    }).model_dump()
    with pytest.raises(ValidationError):
        GameState.model_validate({**state.model_dump(), "families": [tampered_family]})



def test_game_state_rejects_duplicate_birth_lineage_for_one_child():
    from app.domain.life_models import ParentChildRecord

    state = _state_with_recorded_childbirth()
    family = state.families[0]
    duplicate = ParentChildRecord(
        relation_id="second-birth-record",
        parent_ids=["a"],
        child_id="c",
        born_at_shijin=10,
        event_id="lineage-birth",
    )
    tampered_family = family.model_copy(update={
        "parent_child": [*family.parent_child, duplicate]
    }).model_dump()
    with pytest.raises(ValueError, match="multiple birth lineage records"):
        GameState.model_validate({
            **state.model_dump(),
            "families": [tampered_family],
        })


def test_game_state_rejects_cyclic_family_parentage():
    from app.domain.life_models import FamilyRecord, ParentChildRecord

    state = _state()
    family = FamilyRecord(
        family_id="cyclic-family",
        name="순환 가문",
        member_ids=["a", "b", "c"],
        founder_id="a",
        head_id="a",
        established_at_shijin=10,
        parent_child=[
            ParentChildRecord(
                relation_id="cycle-ab", parent_ids=["a"], child_id="b",
                born_at_shijin=0, event_id="cycle-event-ab",
            ),
            ParentChildRecord(
                relation_id="cycle-bc", parent_ids=["b"], child_id="c",
                born_at_shijin=0, event_id="cycle-event-bc",
            ),
            ParentChildRecord(
                relation_id="cycle-ca", parent_ids=["c"], child_id="a",
                born_at_shijin=0, event_id="cycle-event-ca",
            ),
        ],
    )
    events = [
        _event("cycle-event-ab", "출생", "a", "b"),
        _event("cycle-event-bc", "출생", "b", "c"),
        _event("cycle-event-ca", "출생", "c", "a"),
    ]
    with pytest.raises(ValueError, match="lineage cycle"):
        GameState.model_validate({
            **state.model_dump(),
            "families": [family.model_dump()],
            "events": [event.model_dump() for event in events],
        })



def test_game_state_rejects_family_head_change_without_succession_record():
    state = create_family(
        _state(), family_id="f-no-succession", name="가문", founder_id="a",
        event=_event("no-succession-family", "가문 창설", "a"), current_shijin=10,
    )
    state = record_marriage(
        state, family_id="f-no-succession", marriage_id="no-succession-marriage",
        partner_ids=["a", "b"],
        event=_event("no-succession-marriage-event", "혼인", "a", "b"),
        current_shijin=10,
    )
    tampered_family = state.families[0].model_copy(update={"head_id": "b"}).model_dump()
    with pytest.raises(ValueError, match="head does not match its succession history"):
        GameState.model_validate({
            **state.model_dump(),
            "families": [tampered_family],
        })
