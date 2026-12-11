"""Atomic item acquisition primitives limited to canonical inventory rules."""

from app.domain.models import EventRecord, GameState, ItemRecord


def record_item_acquisition(
    state: GameState,
    *,
    item: ItemRecord,
    event: EventRecord,
) -> GameState:
    """Add an item and its actual acquisition event as one validated transition.

    The caller must supply the item ID, owner, holder (if any), source,
    location, and event details. This function does not generate IDs, award
    rewards, infer ownership from discovery, transfer existing items, or split
    and merge stacks.
    """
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
    if item.item_id not in event.related_entities:
        raise ValueError("acquisition event must reference the acquired item")
    return GameState.model_validate(
        {
            **state.model_dump(),
            "items": [*state.items, item.model_dump()],
            "events": [*state.events, event.model_dump()],
        }
    )


__all__ = ["record_item_acquisition"]
