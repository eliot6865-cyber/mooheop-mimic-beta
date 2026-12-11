import pytest

from app.domain.models import EventRecord, GameState, ItemRecord
from app.services.inventory import record_item_acquisition


def acquisition_fixture():
    state = GameState()
    event = EventRecord(
        event_id="event-acquire-1",
        occurred_at="서기 900년 1월 1일 자시",
        cause="전투 후 실제 전리품 취득",
        related_entities=["player-1"],
        event_type="물품 취득",
        result="취득",
    )
    item = ItemRecord(
        item_id="item-sword-1",
        category="무기",
        name="철검",
        quantity=1,
        weight="미확인",
        owner_id="player-1",
        holder_id="npc-carrier",
        current_location="장원",
        source="전투 전리품",
        acquisition_event_id=event.event_id,
        information_confidence="확인",
    )
    return state, item, event


def test_item_acquisition_adds_item_and_event_in_one_state_transition():
    state, item, event = acquisition_fixture()
    updated = record_item_acquisition(state, item=item, event=event)
    assert len(updated.items) == 1
    assert len(updated.events) == 1
    assert updated.items[0].owner_id == "player-1"
    assert updated.items[0].holder_id == "npc-carrier"
    assert updated.items[0].acquisition_event_id == updated.events[0].event_id
    assert state.items == []
    assert state.events == []


def test_item_acquisition_rejects_duplicate_item_or_event_ids():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    with pytest.raises(ValueError, match="already been recorded"):
        record_item_acquisition(acquired, item=item, event=EventRecord(
            event_id="event-acquire-2",
            occurred_at="서기 900년 1월 1일 축시",
            event_type="중복 물품",
        ))
    new_item = item.model_copy(update={
        "item_id": "item-sword-2",
        "acquisition_event_id": event.event_id,
    })
    with pytest.raises(ValueError, match="event has already been recorded"):
        record_item_acquisition(acquired, item=new_item, event=event)


def test_item_acquisition_requires_owner_and_matching_provenance():
    state, item, event = acquisition_fixture()
    with pytest.raises(ValueError, match="establish an owner"):
        record_item_acquisition(
            state,
            item=ItemRecord(**{**item.model_dump(), "owner_id": None}),
            event=event,
        )
    with pytest.raises(ValueError, match="must match"):
        record_item_acquisition(
            state,
            item=ItemRecord(**{**item.model_dump(), "acquisition_event_id": "wrong-event"}),
            event=event,
        )


def test_item_acquisition_rejects_zero_quantity():
    state, item, event = acquisition_fixture()
    invalid_item = ItemRecord.model_construct(
        **{**item.model_dump(), "quantity": 0}
    )
    with pytest.raises(ValueError, match="positive quantity"):
        record_item_acquisition(state, item=invalid_item, event=event)

def test_game_state_rejects_duplicate_item_ids_even_outside_acquisition_service():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    duplicate = item.model_copy(update={"name": "다른 철검"})
    with pytest.raises(ValueError, match="duplicate item_id"):
        GameState.model_validate({
            **acquired.model_dump(),
            "items": [*acquired.items, duplicate.model_dump()],
        })
