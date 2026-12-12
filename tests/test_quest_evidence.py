import pytest

from app.domain.models import EventRecord, GameState, QuestRecord
from app.services.quest_evidence import evaluate_quest_objective


def _state(*, objective=None, conditions=None, restrictions=None, deadline=None, events=None, tick=0):
    return GameState(
        quests=[QuestRecord(
            quest_id="quest-1",
            objective=objective if objective is not None else {
                "evidence_requirements": [{
                    "event_type": "기연 발견",
                    "related_entity_id": "opportunity-1",
                    "minimum_count": 1,
                    "result_equals": "현장 발견",
                }]
            },
            conditions=conditions,
            restrictions=restrictions,
            deadline=deadline,
        )],
        events=events or [],
        world_tick_shijin=tick,
    )


def _event(**overrides):
    values = {
        "event_id": "event-1",
        "occurred_at": "서기 900년 1월 1일 자시",
        "related_entities": ["quest-1", "opportunity-1"],
        "event_type": "기연 발견",
        "result": "현장 발견",
        "information_visibility": "공개",
        "information_confidence": "확인",
    }
    values.update(overrides)
    return EventRecord(**values)


def test_structured_quest_objective_is_satisfied_by_explicit_canonical_event():
    state = _state(events=[_event()])
    before = state.model_dump()
    result = evaluate_quest_objective(state, "quest-1")
    assert result["status"] == "충족"
    assert result["evidence"][0]["matched_event_ids"] == ["event-1"]
    assert state.model_dump() == before


@pytest.mark.parametrize(
    "event",
    [
        _event(related_entities=["opportunity-1"]),
        _event(related_entities=["quest-1"]),
        _event(information_visibility="비공개"),
        _event(information_confidence="소문"),
        _event(information_confidence="추정"),
        _event(information_confidence="미검증"),
        _event(event_type="정보 전달"),
        _event(result="다른 결과"),
        _event(occurred_at="시각"),
        _event(occurred_at="서기 900년 1월 1일 축시"),
    ],
)
def test_ineligible_events_never_satisfy_quest_objective(event):
    result = evaluate_quest_objective(_state(events=[event]), "quest-1")
    assert result["status"] == "불충족"
    assert result["evidence"][0]["matched_count"] == 0


def test_future_event_is_not_evidence():
    result = evaluate_quest_objective(
        _state(events=[_event(occurred_at="서기 900년 1월 2일 자시")], tick=0),
        "quest-1",
    )
    assert result["status"] == "불충족"


@pytest.mark.parametrize(
    "objective",
    [
        "기연을 발견한다",
        {},
        {"evidence_requirements": []},
        {"evidence_requirements": [{"event_type": "기연 발견", "related_entity_id": "opportunity-1", "minimum_count": True}]},
        {"evidence_requirements": [{"event_type": "기연 발견", "related_entity_id": "opportunity-1", "minimum_count": 1, "unexpected": "value"}]},
    ],
)
def test_unsupported_or_malformed_objectives_remain_unconfirmed(objective):
    result = evaluate_quest_objective(_state(objective=objective), "quest-1")
    assert result["status"] == "미확정"


@pytest.mark.parametrize("field,value", [
    ("conditions", {"requires": "unknown"}),
    ("restrictions", {"must_not": "unknown"}),
    ("deadline", "서기 900년 1월 1일"),
])
def test_unsupported_conditions_restrictions_or_deadlines_block_completion(field, value):
    kwargs = {field: value}
    result = evaluate_quest_objective(_state(events=[_event()], **kwargs), "quest-1")
    assert result["status"] == "미확정"


def test_all_requirements_must_be_met_and_shortage_is_not_completion():
    objective = {
        "evidence_requirements": [
            {"event_type": "기연 발견", "related_entity_id": "opportunity-1", "minimum_count": 1},
            {"event_type": "기연 획득", "related_entity_id": "opportunity-1", "minimum_count": 1},
        ]
    }
    result = evaluate_quest_objective(_state(objective=objective, events=[_event()]), "quest-1")
    assert result["status"] == "불충족"
    assert len(result["unmet_requirements"]) == 1


def test_duplicate_requirements_and_unknown_quest_are_rejected_safely():
    clause = {"event_type": "기연 발견", "related_entity_id": "opportunity-1", "minimum_count": 1}
    result = evaluate_quest_objective(
        _state(objective={"evidence_requirements": [clause, clause]}, events=[_event()]),
        "quest-1",
    )
    assert result["status"] == "미확정"
    with pytest.raises(ValueError, match="unknown quest"):
        evaluate_quest_objective(_state(), "missing")
