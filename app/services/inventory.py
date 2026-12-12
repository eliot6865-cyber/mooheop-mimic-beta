"""Atomic item acquisition and ownership/holder transfer primitives."""

from typing import Literal

from app.domain.models import EventRecord, GameState, ItemRecord


def record_item_acquisition(
    state: GameState,
    *,
    item: ItemRecord,
    event: EventRecord,
) -> GameState:
    """Add an item and its actual acquisition event as one validated transition."""
    if any(existing.item_id == item.item_id for existing in state.items):
        raise ValueError("item has already been recorded")
    if any(existing.event_id == event.event_id for existing in state.events):
        raise ValueError("acquisition event has already been recorded")
    if item.quantity <= 0:
        raise ValueError("an acquired item must have a positive quantity")
    if not item.owner_id:
        raise ValueError("an actual acquisition event must establish an owner")
    if item.acquisition_event_id != event.event_id:
        raise ValueError("item acquisition_event_id must match the supplied event")
    return GameState.model_validate(
        {
            **state.model_dump(),
            "items": [*state.items, item.model_dump()],
            "events": [*state.events, event.model_dump()],
        }
    )


def record_item_transfer(
    state: GameState,
    *,
    item_id: str,
    event: EventRecord,
    transfer_kind: Literal["증여", "거래", "도난", "강탈", "상속", "몰수", "위탁", "반환"],
    new_owner_id: str | None,
    new_holder_id: str | None,
    new_location: object,
) -> GameState:
    """Atomically record a change of owner/holder/location for an existing item.

    The original acquisition_event_id is retained as provenance. The supplied
    event records this subsequent custody/ownership change. No money, barter,
    consent, theft discovery, or legal outcome is inferred here.
    """
    item = next((entry for entry in state.items if entry.item_id == item_id), None)
    if item is None:
        raise ValueError("unknown item")
    if any(existing.event_id == event.event_id for existing in state.events):
        raise ValueError("transfer event has already been recorded")
    if transfer_kind not in {"증여", "거래", "도난", "강탈", "상속", "몰수", "위탁", "반환"}:
        raise ValueError("unknown item transfer kind")
    if item.owner_id is None and new_owner_id is None:
        raise ValueError("transfer must preserve or establish an owner")
    if new_owner_id is not None and not new_owner_id.strip():
        raise ValueError("new_owner_id cannot be blank")
    if new_holder_id is not None and not new_holder_id.strip():
        raise ValueError("new_holder_id cannot be blank")
    if not isinstance(event, EventRecord):
        raise ValueError("transfer event must be a validated EventRecord")
    if item_id not in event.related_entities:
        raise ValueError("transfer event must reference the transferred item")
    if event.event_type != "물품 소유·보유 상태 변경":
        raise ValueError("transfer event must use the canonical transfer event type")
    if event.location != new_location:
        raise ValueError("transfer event location must match the new item location")

    changed = ItemRecord.model_validate({
        **item.model_dump(),
        "owner_id": new_owner_id if new_owner_id is not None else item.owner_id,
        "holder_id": new_holder_id,
        "current_location": new_location,
        "source": {
            "previous_source": item.source,
            "transfer_kind": transfer_kind,
            "transfer_event_id": event.event_id,
        },
    })
    items = [changed if entry.item_id == item_id else entry for entry in state.items]
    return GameState.model_validate({
        **state.model_dump(),
        "items": [entry.model_dump() for entry in items],
        "events": [*state.events, event.model_dump()],
    })


__all__ = ["record_item_acquisition", "record_item_transfer"]
