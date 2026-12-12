import pytest

from app.domain.models import CharacterRecord, EventRecord, GameState, ItemRecord
from app.services.player_inventory_actions import PlayerInventoryActions
from app.services.session import GameSession


def make_session():
    return GameSession(GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[CharacterRecord(character_id="npc", name="상대")],
        items=[ItemRecord(
            item_id="item-1",
            category="무기",
            name="철검",
            quantity=1,
            weight=1,
            owner_id="player",
            holder_id="player",
            current_location="town",
            acquisition_event_id="item-1:acquired",
        )],
        events=[EventRecord(
            event_id="item-1:acquired",
            occurred_at="900-01-01T23:00",
            location="town",
            cause="획득",
            related_entities=["item-1", "player"],
            event_type="물품 획득",
            result="철검 획득",
        )],
    ))


def transfer_event():
    return EventRecord(
        event_id="item-1:gift",
        occurred_at="900-01-01T23:00",
        location="town",
        cause="철검 증여",
        related_entities=["item-1", "player", "npc"],
        event_type="물품 소유·보유 상태 변경",
        result="증여로 소유권 및 보유권 이전",
    )


def test_player_inventory_transfer_requires_player_custody_and_records_provenance():
    session = make_session()
    result = PlayerInventoryActions(session).transfer(
        "item-1",
        event=transfer_event(),
        transfer_kind="증여",
        new_owner_id="npc",
        new_holder_id="npc",
        new_location="town",
        expected_world_tick=0,
    )
    item = result.items[0]
    assert (item.owner_id, item.holder_id, item.current_location) == ("npc", "npc", "town")
    assert item.source["transfer_kind"] == "증여"
    assert item.source["previous_source"] is None
    assert item.acquisition_event_id == "item-1:acquired"
    assert result.events[-1].event_id == "item-1:gift"


def test_player_cannot_transfer_an_item_held_by_another_character():
    session = make_session()
    session.apply(lambda state: state.model_copy(update={
        "items": [state.items[0].model_copy(update={"owner_id": "npc", "holder_id": "npc"})]
    }))
    with pytest.raises(ValueError, match="player must own or currently hold"):
        PlayerInventoryActions(session).transfer(
            "item-1", event=transfer_event(), transfer_kind="증여",
            new_owner_id="npc", new_holder_id="npc", new_location="town",
            expected_world_tick=0,
        )


def test_player_inventory_transfer_rejects_unknown_recipient_without_mutation():
    session = make_session()
    with pytest.raises(ValueError, match="known character"):
        PlayerInventoryActions(session).transfer(
            "item-1", event=transfer_event(), transfer_kind="증여",
            new_owner_id="unknown", new_holder_id="unknown", new_location="town",
            expected_world_tick=0,
        )
    assert session.snapshot().items[0].owner_id == "player"
    assert len(session.snapshot().events) == 1


def test_player_inventory_transfer_requires_player_in_event():
    session = make_session()
    event = transfer_event().model_copy(update={"related_entities": ["item-1", "npc"]})
    with pytest.raises(ValueError, match="acting player"):
        PlayerInventoryActions(session).transfer(
            "item-1", event=event, transfer_kind="증여",
            new_owner_id="npc", new_holder_id="npc", new_location="town",
            expected_world_tick=0,
        )


def test_player_inventory_transfer_rejects_stale_tick():
    session = make_session()
    with pytest.raises(ValueError, match="world clock changed"):
        PlayerInventoryActions(session).transfer(
            "item-1", event=transfer_event(), transfer_kind="증여",
            new_owner_id="npc", new_holder_id="npc", new_location="town",
            expected_world_tick=1,
        )
    assert session.snapshot().items[0].owner_id == "player"
