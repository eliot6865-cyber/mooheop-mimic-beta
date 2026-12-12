"""Autonomous NPC family formation tests within the approved life-simulation scope."""

import pytest

from app.domain.calendar import format_world_datetime
from app.domain.life_models import FamilyRecord
from app.domain.models import CharacterRecord, EventRecord, GameState, RelationshipRecord
from app.services.life import record_npc_death
from app.services.npc_autonomy import (
    advance_world_time,
    execute_npc_schedule,
    generate_npc_marriage_goals,
    plan_npc_goal_schedules,
)


def couple_state(*, age_a=20, age_b=20, affection_ab=80, affection_ba=80, location_a="place-a", location_b="place-a", consent_a=True, consent_b=True):
    first = CharacterRecord(
        character_id="npc-a",
        name="이안",
        age=age_a,
        birth_tick=None,
        hp=100,
        max_hp=100,
        location=location_a,
    )
    second = CharacterRecord(
        character_id="npc-b",
        name="서린",
        age=age_b,
        birth_tick=None,
        hp=100,
        max_hp=100,
        location=location_b,
    )
    relationships = [
        RelationshipRecord(
            subject_id="npc-a",
            target_id="npc-b",
            affection=affection_ab,
            promises=([{"type": "혼인 동의", "partner_id": "npc-b", "status": "동의"}] if consent_a else []),
        ),
        RelationshipRecord(
            subject_id="npc-b",
            target_id="npc-a",
            affection=affection_ba,
            promises=([{"type": "혼인 동의", "partner_id": "npc-a", "status": "동의"}] if consent_b else []),
        ),
    ]
    return GameState(npcs=[first, second], relationships=relationships)


def create_and_execute_marriage(state):
    planned_goals = generate_npc_marriage_goals(
        state,
        current_shijin=state.world_tick_shijin,
        occurred_at=f"tick-{state.world_tick_shijin}",
    )
    planned = plan_npc_goal_schedules(
        planned_goals,
        current_shijin=state.world_tick_shijin,
    )
    schedule = next(item for item in planned.npc_schedules if item.action_type == "marry")
    return execute_npc_schedule(
        planned,
        schedule_id=schedule.schedule_id,
        current_shijin=state.world_tick_shijin,
        occurred_at=f"tick-{state.world_tick_shijin}",
        world_preconditions={},
    )


def test_npc_marriage_requires_adulthood_mutual_affection_and_shared_location():
    assert generate_npc_marriage_goals(
        couple_state(age_a=15),
        current_shijin=0,
        occurred_at="tick-0",
    ).npc_goals == []
    assert generate_npc_marriage_goals(
        couple_state(affection_ab=79),
        current_shijin=0,
        occurred_at="tick-0",
    ).npc_goals == []
    assert generate_npc_marriage_goals(
        couple_state(location_b="place-b"),
        current_shijin=0,
        occurred_at="tick-0",
    ).npc_goals == []

    eligible = generate_npc_marriage_goals(
        couple_state(),
        current_shijin=0,
        occurred_at="tick-0",
    )
    assert len([
        goal for goal in eligible.npc_goals
        if goal.action_type == "marry" and goal.status in {"활성", "계획됨"}
    ]) == 1
    assert eligible.npc_goals[0].action_type == "marry"
    assert eligible.npc_goals[0].npc_id == "npc-a"
    assert eligible.npc_goals[0].target_id == "npc-b"


def test_npc_marriage_execution_creates_family_and_records_marriage_atomically():
    result = create_and_execute_marriage(couple_state())

    assert len(result.families) == 1
    family = result.families[0]
    assert family.family_id == "npc-family:npc-a"
    assert family.name == "이안 가문"
    assert family.founder_id == "npc-a"
    assert family.head_id == "npc-a"
    assert set(family.member_ids) == {"npc-a", "npc-b"}
    assert len(family.marriages) == 1
    assert family.marriages[0].partner_ids == ["npc-a", "npc-b"]
    assert family.marriages[0].status == "혼인"
    assert {event.event_type for event in result.events} >= {"가문 창설", "혼인"}
    assert len(result.schedule_executions) == 1
    assert result.schedule_executions[0].result == "혼인 성립"
    for relationship in result.relationships:
        assert relationship.promises[-1]["status"] == "사용됨"


def test_npc_marriage_uses_an_existing_partner_family_without_creating_another():
    initial = couple_state()
    family = FamilyRecord(
        family_id="existing-family",
        name="기존 가문",
        member_ids=["npc-b"],
        founder_id="npc-b",
        head_id="npc-b",
        established_at_shijin=0,
    )
    state = GameState.model_validate({
        **initial.model_dump(),
        "families": [family.model_dump()],
    })

    result = create_and_execute_marriage(state)

    assert len(result.families) == 1
    assert result.families[0].family_id == "existing-family"
    assert set(result.families[0].member_ids) == {"npc-a", "npc-b"}
    assert result.families[0].head_id == "npc-b"
    assert len(result.families[0].marriages) == 1
    assert [event.event_type for event in result.events].count("가문 창설") == 0


def test_npc_marriage_rechecks_mutual_affection_before_execution():
    initial = couple_state()
    goals = generate_npc_marriage_goals(
        initial,
        current_shijin=0,
        occurred_at="tick-0",
    )
    planned = plan_npc_goal_schedules(goals, current_shijin=0)
    schedule = next(item for item in planned.npc_schedules if item.action_type == "marry")
    changed_relationships = [
        item.model_copy(update={"affection": 20})
        if item.subject_id == "npc-b" else item
        for item in planned.relationships
    ]
    changed = GameState.model_validate({
        **planned.model_dump(),
        "relationships": [item.model_dump() for item in changed_relationships],
    })

    unchanged = execute_npc_schedule(
        changed,
        schedule_id=schedule.schedule_id,
        current_shijin=0,
        occurred_at="tick-0",
        world_preconditions={"marriage_ready": True},
    )

    assert unchanged.families == []
    assert unchanged.schedule_executions == []
    assert next(item for item in unchanged.npc_schedules if item.schedule_id == schedule.schedule_id).status == "pending"


def test_world_clock_autonomously_creates_and_executes_npc_marriage():
    state = couple_state()
    result = advance_world_time(
        state,
        elapsed_shijin=1,
        occurred_at_by_tick={1: "tick-1"},
        world_preconditions_by_tick={},
    )

    assert result.world_tick_shijin == 1
    assert len(result.families) == 1
    assert result.families[0].marriages[0].status == "혼인"
    assert result.schedule_executions[0].result == "혼인 성립"


def test_npc_marriage_rejects_direct_parent_child_kinship():
    from app.domain.life_models import ParentChildRecord
    from app.domain.models import EventRecord

    initial = couple_state()
    birth_event = EventRecord(
        event_id="parent-child-event",
        occurred_at="tick-0",
        location="place-a",
        cause="가족 관계 fixture",
        related_entities=["npc-a", "npc-b"],
        event_type="출생",
        result="부모와 자녀",
    )
    family = FamilyRecord(
        family_id="kin-family",
        name="가족",
        member_ids=["npc-a", "npc-b"],
        founder_id="npc-a",
        head_id="npc-a",
        established_at_shijin=0,
        parent_child=[
            ParentChildRecord(
                relation_id="parent-child-relation",
                parent_ids=["npc-a"],
                child_id="npc-b",
                born_at_shijin=0,
                event_id="parent-child-event",
            )
        ],
    )
    state = GameState.model_validate({
        **initial.model_dump(),
        "npcs": [
            item.model_copy(update={"birth_tick": 0}).model_dump()
            for item in initial.npcs
        ],
        "families": [family.model_dump()],
        "events": [birth_event.model_dump()],
    })

    goals = generate_npc_marriage_goals(
        state,
        current_shijin=0,
        occurred_at="tick-0",
    )

    assert goals.npc_goals == []



def test_npc_marriage_requires_explicit_mutual_consent_not_affection_alone():
    no_consent = generate_npc_marriage_goals(
        couple_state(affection_ab=100, affection_ba=100, consent_a=False, consent_b=False),
        current_shijin=0,
        occurred_at="tick-0",
    )
    one_sided = generate_npc_marriage_goals(
        couple_state(affection_ab=100, affection_ba=100, consent_a=True, consent_b=False),
        current_shijin=0,
        occurred_at="tick-0",
    )

    assert no_consent.npc_goals == []
    assert one_sided.npc_goals == []


def test_npc_marriage_consent_withdrawal_blocks_goal_and_execution():
    initial = couple_state()
    goals = generate_npc_marriage_goals(
        initial,
        current_shijin=0,
        occurred_at="tick-0",
    )
    planned = plan_npc_goal_schedules(goals, current_shijin=0)
    schedule = next(item for item in planned.npc_schedules if item.action_type == "marry")
    withdrawn_relationships = [
        item.model_copy(update={
            "promises": [
                {"type": "혼인 동의", "partner_id": "npc-a", "status": "동의"},
                {"type": "혼인 동의", "partner_id": "npc-a", "status": "철회"},
            ],
        }).model_dump()
        if item.subject_id == "npc-b" else item.model_dump()
        for item in planned.relationships
    ]
    withdrawn = GameState.model_validate({
        **planned.model_dump(),
        "relationships": withdrawn_relationships,
    })

    unchanged = execute_npc_schedule(
        withdrawn,
        schedule_id=schedule.schedule_id,
        current_shijin=0,
        occurred_at="tick-0",
        world_preconditions={"marriage_ready": True},
    )

    assert unchanged.families == []
    assert unchanged.schedule_executions == []
    assert next(
        item for item in unchanged.npc_schedules
        if item.schedule_id == schedule.schedule_id
    ).status == "pending"


def test_npc_marriage_planner_does_not_engage_one_npc_in_multiple_pending_pairs():
    initial = couple_state()
    third = CharacterRecord(
        character_id="npc-c",
        name="연화",
        age=20,
        birth_tick=None,
        hp=100,
        max_hp=100,
        location="place-a",
    )
    relationships = [
        *initial.relationships,
        RelationshipRecord(subject_id="npc-a", target_id="npc-c", affection=90),
        RelationshipRecord(subject_id="npc-c", target_id="npc-a", affection=90),
    ]
    state = GameState.model_validate({
        **initial.model_dump(),
        "npcs": [*initial.npcs, third.model_dump()],
        "relationships": [item.model_dump() for item in relationships],
    })

    goals = generate_npc_marriage_goals(
        state,
        current_shijin=0,
        occurred_at="tick-0",
    )

    assert len(goals.npc_goals) == 1
    assert goals.npc_goals[0].target_id == "npc-b"



def test_npc_divorced_pair_must_record_fresh_consent_before_remarriage():
    from app.domain.models import EventRecord
    from app.services.family import end_marriage

    married = create_and_execute_marriage(couple_state())
    family = married.families[0]
    divorced = end_marriage(
        married,
        family_id=family.family_id,
        marriage_id=family.marriages[0].marriage_id,
        status="해소",
        event=EventRecord(
            event_id="npc-marriage-divorce",
            occurred_at="tick-0",
            location="place-a",
            cause="혼인 관계 종료",
            related_entities=["npc-a", "npc-b"],
            event_type="혼인 해소",
            result="혼인 해소",
        ),
        current_shijin=0,
    )

    blocked = generate_npc_marriage_goals(
        divorced,
        current_shijin=0,
        occurred_at="tick-0",
    )
    assert not [
        goal for goal in blocked.npc_goals
        if goal.action_type == "marry" and goal.status in {"활성", "계획됨"}
    ]

    from app.services.relationships import record_npc_marriage_consent
    renewed = divorced
    for subject_id, partner_id in (
        ("npc-a", "npc-b"),
        ("npc-b", "npc-a"),
    ):
        renewed = record_npc_marriage_consent(
            renewed,
            subject_id=subject_id,
            partner_id=partner_id,
            status="동의",
            event=EventRecord(
                event_id=f"renewed-consent:{subject_id}",
                occurred_at="tick-0",
                location="place-a",
                cause="혼인 종료 후 새로운 혼인 의사 표명",
                related_entities=[subject_id, partner_id],
                event_type="관계 변화",
                result="동의",
            ),
            current_shijin=0,
        )
    eligible = generate_npc_marriage_goals(
        renewed,
        current_shijin=0,
        occurred_at="tick-0",
    )
    assert len([
        goal for goal in eligible.npc_goals
        if goal.action_type == "marry" and goal.status in {"활성", "계획됨"}
    ]) == 1



def test_npc_marriage_rejects_first_cousins_with_shared_grandparents():
    from app.domain.life_models import FamilyRecord, ParentChildRecord
    from app.domain.models import EventRecord

    initial = couple_state(affection_ab=100, affection_ba=100)
    additional = [
        CharacterRecord(character_id="parent-a", name="부모 A", age=40),
        CharacterRecord(character_id="parent-b", name="부모 B", age=40),
        CharacterRecord(character_id="grandparent-a", name="조부모 A", age=65),
        CharacterRecord(character_id="grandparent-b", name="조부모 B", age=65),
    ]
    members = ["npc-a", "npc-b", "parent-a", "parent-b", "grandparent-a", "grandparent-b"]
    relations = [
        ParentChildRecord(
            relation_id="lineage-parent-a",
            parent_ids=["grandparent-a", "grandparent-b"],
            child_id="parent-a",
            born_at_shijin=0,
            event_id="lineage-event-parent-a",
        ),
        ParentChildRecord(
            relation_id="lineage-parent-b",
            parent_ids=["grandparent-a", "grandparent-b"],
            child_id="parent-b",
            born_at_shijin=0,
            event_id="lineage-event-parent-b",
        ),
        ParentChildRecord(
            relation_id="lineage-cousin-a",
            parent_ids=["parent-a"],
            child_id="npc-a",
            born_at_shijin=0,
            event_id="lineage-event-cousin-a",
        ),
        ParentChildRecord(
            relation_id="lineage-cousin-b",
            parent_ids=["parent-b"],
            child_id="npc-b",
            born_at_shijin=0,
            event_id="lineage-event-cousin-b",
        ),
    ]
    events = [
        EventRecord(
            event_id=relation.event_id,
            occurred_at="tick-0",
            related_entities=[*relation.parent_ids, relation.child_id],
            event_type="출생",
            cause="혈통 관계 fixture",
            result="출생",
        )
        for relation in relations
    ]
    family = FamilyRecord(
        family_id="cousin-family",
        name="혈통 가문",
        member_ids=members,
        founder_id="grandparent-a",
        head_id="grandparent-a",
        established_at_shijin=0,
        parent_child=relations,
    )
    state = GameState.model_validate({
        **initial.model_dump(),
        "npcs": [*initial.npcs, *[item.model_dump() for item in additional]],
        "families": [family.model_dump()],
        "events": [event.model_dump() for event in events],
    })

    goals = generate_npc_marriage_goals(
        state,
        current_shijin=0,
        occurred_at="tick-0",
    )
    assert goals.npc_goals == []



def test_widowed_npc_can_form_a_new_marriage_after_new_mutual_consent():
    state = couple_state()
    third = CharacterRecord(
        character_id="npc-c",
        name="연화",
        age=24,
        hp=100,
        max_hp=100,
        location="place-a",
    )
    relationships = [
        *state.relationships,
        RelationshipRecord(
            subject_id="npc-b",
            target_id="npc-c",
            affection=90,
            promises=[{"type": "혼인 동의", "partner_id": "npc-c", "status": "동의"}],
        ),
        RelationshipRecord(
            subject_id="npc-c",
            target_id="npc-b",
            affection=90,
            promises=[{"type": "혼인 동의", "partner_id": "npc-b", "status": "동의"}],
        ),
    ]
    state = GameState.model_validate({
        **state.model_dump(),
        "npcs": [*state.npcs, third.model_dump()],
        "relationships": [item.model_dump() for item in relationships],
    })
    married = create_and_execute_marriage(state)
    deceased = record_npc_death(
        married,
        death_id="npc-a-death",
        character_id="npc-a",
        cause="병사",
        event=EventRecord(
            event_id="npc-a-death-event",
            occurred_at=format_world_datetime(0),
            location="place-a",
            cause="병사",
            related_entities=["npc-a"],
            event_type="사망",
            result="병사",
        ),
        current_shijin=0,
    )
    assert deceased.families[0].marriages[0].status == "사별"
    goals = generate_npc_marriage_goals(
        deceased,
        current_shijin=0,
        occurred_at=format_world_datetime(0),
    )
    assert any(
        {goal.npc_id, goal.target_id} == {"npc-b", "npc-c"}
        for goal in goals.npc_goals
        if goal.action_type == "marry"
    )



def test_npc_marriage_consent_is_independently_decided_and_not_inferred_from_affection(monkeypatch):
    import app.services.npc_autonomy as autonomy

    rolls = iter([1, 100])
    monkeypatch.setattr(autonomy, "_npc_marriage_decision_roll", lambda *args: next(rolls))
    initial = couple_state(consent_a=False, consent_b=False)
    decided = autonomy.generate_npc_marriage_consent_decisions(initial, current_shijin=0, occurred_at="tick-0")
    statuses = {item.subject_id: item.promises[-1]["status"] for item in decided.relationships}
    assert statuses == {"npc-a": "동의", "npc-b": "거절"}
    assert decided.npc_goals == []
    assert len(decided.events) == 1


def test_world_clock_can_create_mutual_consent_before_marriage_goal(monkeypatch):
    import app.services.npc_autonomy as autonomy

    monkeypatch.setattr(autonomy, "_npc_marriage_decision_roll", lambda *args: 1)
    initial = couple_state(consent_a=False, consent_b=False)
    result = advance_world_time(initial, elapsed_shijin=1, occurred_at_by_tick={1: "tick-1"}, world_preconditions_by_tick={})
    assert len(result.families) == 1
    assert len([event for event in result.events if event.event_type == "관계 변화"]) == 2
    assert all(
        next(promise for promise in reversed(item.promises) if promise.get("type") == "혼인 동의")["status"] == "사용됨"
        for item in result.relationships
    )


def test_npc_marriage_refusal_has_cooldown_and_is_reconsidered_later(monkeypatch):
    import app.services.npc_autonomy as autonomy

    monkeypatch.setattr(autonomy, "_npc_marriage_decision_roll", lambda *args: 100)
    initial = couple_state(consent_a=False, consent_b=False)
    refused = autonomy.generate_npc_marriage_consent_decisions(initial, current_shijin=0, occurred_at="tick-0")
    same_tick = refused.model_copy(update={"world_tick_shijin": 12})
    same_day = autonomy.generate_npc_marriage_consent_decisions(same_tick, current_shijin=12, occurred_at="tick-12")
    assert same_day is same_tick
    later = refused.model_copy(update={"world_tick_shijin": 24})
    reconsidered = autonomy.generate_npc_marriage_consent_decisions(later, current_shijin=24, occurred_at="tick-24")
    assert len(reconsidered.events) == 2
    assert all(item.promises[-1]["status"] == "거절" for item in reconsidered.relationships)
