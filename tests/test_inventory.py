import pytest

from app.domain.models import EventRecord, GameState, ItemRecord
from app.services.inventory import record_item_acquisition, record_item_transfer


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


def transfer_event(event_id="event-transfer-1", location="객잔"):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 2일 자시",
        location=location,
        cause="물품 소유·보유 상태 변경",
        related_entities=["item-sword-1", "player-1", "player-2"],
        event_type="물품 소유·보유 상태 변경",
        result="변경 기록",
    )


def test_item_transfer_updates_owner_holder_and_location_atomically():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    updated = record_item_transfer(
        acquired,
        item_id=item.item_id,
        event=transfer_event(),
        transfer_kind="증여",
        new_owner_id="player-2",
        new_holder_id="player-2",
        new_location="객잔",
    )
    moved = updated.items[0]
    assert moved.owner_id == "player-2"
    assert moved.holder_id == "player-2"
    assert moved.current_location == "객잔"
    assert moved.acquisition_event_id == event.event_id
    assert moved.source["transfer_event_id"] == "event-transfer-1"
    assert len(updated.events) == 2
    assert acquired.items[0].owner_id == "player-1"


def test_item_transfer_can_change_holder_without_changing_owner():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    updated = record_item_transfer(
        acquired,
        item_id=item.item_id,
        event=transfer_event(location="표국"),
        transfer_kind="위탁",
        new_owner_id=None,
        new_holder_id="player-2",
        new_location="표국",
    )
    assert updated.items[0].owner_id == "player-1"
    assert updated.items[0].holder_id == "player-2"


def test_item_transfer_rejects_unknown_item_duplicate_event_and_missing_item_reference():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    with pytest.raises(ValueError, match="unknown item"):
        record_item_transfer(
            acquired, item_id="missing", event=transfer_event(),
            transfer_kind="거래", new_owner_id="player-2",
            new_holder_id="player-2", new_location="객잔",
        )
    with pytest.raises(ValueError, match="transferred item"):
        record_item_transfer(
            acquired, item_id=item.item_id,
            event=EventRecord(
                event_id="event-transfer-2", occurred_at="시각",
                related_entities=["player-1"], event_type="물품 소유·보유 상태 변경",
            ),
            transfer_kind="거래", new_owner_id="player-2",
            new_holder_id="player-2", new_location="객잔",
        )
    with pytest.raises(ValueError, match="already been recorded"):
        record_item_transfer(
            acquired, item_id=item.item_id, event=event,
            transfer_kind="거래", new_owner_id="player-2",
            new_holder_id="player-2", new_location="객잔",
        )


def test_game_state_rejects_item_with_missing_transfer_event_reference():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    transferred = record_item_transfer(
        acquired,
        item_id=item.item_id,
        event=transfer_event(location="뒷골목"),
        transfer_kind="도난",
        new_owner_id="player-2",
        new_holder_id="player-2",
        new_location="뒷골목",
    )
    payload = transferred.model_dump()
    payload["events"] = payload["events"][:1]
    with pytest.raises(ValueError, match="unknown transfer event"):
        GameState.model_validate(payload)


def test_item_transfer_rejects_unknown_transfer_kind():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    with pytest.raises(ValueError, match="unknown item transfer kind"):
        record_item_transfer(
            acquired, item_id=item.item_id, event=transfer_event(),
            transfer_kind="분실" , new_owner_id="player-2",
            new_holder_id="player-2", new_location="객잔",
        )


def test_item_transfer_requires_event_location_to_match_new_item_location():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    with pytest.raises(ValueError, match="location must match"):
        record_item_transfer(
            acquired, item_id=item.item_id, event=transfer_event(location="객잔"),
            transfer_kind="증여", new_owner_id="player-2",
            new_holder_id="player-2", new_location="표국",
        )


def test_game_state_rejects_item_transfer_event_with_tampered_location():
    state, item, event = acquisition_fixture()
    acquired = record_item_acquisition(state, item=item, event=event)
    transferred = record_item_transfer(
        acquired, item_id=item.item_id, event=transfer_event(location="객잔"),
        transfer_kind="증여", new_owner_id="player-2",
        new_holder_id="player-2", new_location="객잔",
    )
    tampered_events = [
        entry.model_copy(update={"location": "표국"}).model_dump()
        if entry.event_id == "event-transfer-1" else entry.model_dump()
        for entry in transferred.events
    ]
    with pytest.raises(ValueError, match="invalid transfer event reference"):
        GameState.model_validate({**transferred.model_dump(), "events": tampered_events})
