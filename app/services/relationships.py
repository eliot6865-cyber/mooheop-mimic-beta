"""Event-backed relationship-axis updates without inventing unapproved scales."""

from typing import Any

from app.domain.models import EventRecord, GameState, RelationshipRecord

_RELATIONSHIP_AXES = {
    "trust",
    "affection",
    "wariness",
    "hostility",
    "debt_or_favor",
    "grudge",
    "promises",
}


def record_relationship_change(
    state: GameState,
    *,
    subject_id: str,
    target_id: str,
    changes: dict[str, Any],
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Apply explicitly evaluated relationship changes with their causal event.

    The service validates the relationship axes and event linkage, but does not
    assign numeric scales or derive psychological outcomes from dialogue.
    """
    if (
        isinstance(current_shijin, bool)
        or not isinstance(current_shijin, int)
        or current_shijin != state.world_tick_shijin
    ):
        raise ValueError("relationship change time must match the current world clock")
    if subject_id == target_id:
        raise ValueError("a character cannot have a relationship record with itself")
    characters = {
        character.character_id
        for character in ([state.player] if state.player is not None else []) + state.npcs
    }
    if subject_id not in characters or target_id not in characters:
        raise ValueError("relationship change references an unknown character")
    if not isinstance(changes, dict) or not changes:
        raise ValueError("at least one relationship axis change is required")
    unknown = set(changes) - _RELATIONSHIP_AXES
    if unknown:
        raise ValueError(f"unknown relationship axes: {sorted(unknown)}")
    if not isinstance(event, EventRecord) or event.event_type != "관계 변화":
        raise ValueError("relationship change requires a validated relationship event")
    if not {subject_id, target_id}.issubset(set(event.related_entities)):
        raise ValueError("relationship event must reference both characters")
    if event.event_id in {item.event_id for item in state.events}:
        raise ValueError("relationship event ID already exists")

    matches = [
        item for item in state.relationships
        if item.subject_id == subject_id and item.target_id == target_id
    ]
    if len(matches) > 1:
        raise ValueError("duplicate directed relationship records already exist")
    existing = matches[0] if matches else None
    payload = existing.model_dump() if existing is not None else {
        "subject_id": subject_id,
        "target_id": target_id,
        "trust": None,
        "affection": None,
        "wariness": None,
        "hostility": None,
        "debt_or_favor": None,
        "grudge": None,
        "promises": [],
        "cause_event_id": None,
    }
    if all(payload.get(axis) == value for axis, value in changes.items()):
        raise ValueError("relationship change must alter at least one axis")
    updated = RelationshipRecord.model_validate({
        **payload,
        **changes,
        "cause_event_id": event.event_id,
    })
    relationships = [
        updated.model_dump()
        if item.subject_id == subject_id and item.target_id == target_id
        else item.model_dump()
        for item in state.relationships
    ]
    if existing is None:
        relationships.append(updated.model_dump())
    return GameState.model_validate({
        **state.model_dump(),
        "relationships": relationships,
        "events": [*state.events, event.model_dump()],
    })


__all__ = ["record_relationship_change"]
