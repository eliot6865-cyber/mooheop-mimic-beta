"""Event-backed relationship-axis updates without inventing unapproved scales."""

from typing import Any, Literal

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


def record_npc_marriage_consent(
    state: GameState,
    *,
    subject_id: str,
    partner_id: str,
    status: Literal["동의", "거절", "철회", "사용됨"],
    event: EventRecord,
    current_shijin: int,
    decision_tick: int | None = None,
) -> GameState:
    """Append one NPC's explicit, directed marriage-consent decision.

    This records a decision made by the NPC decision layer; it does not infer
    consent from affection, personality, or the partner's consent.
    """
    npc_ids = {npc.character_id for npc in state.npcs}
    if subject_id not in npc_ids or partner_id not in npc_ids:
        raise ValueError("NPC marriage consent requires two known NPCs")
    if subject_id == partner_id:
        raise ValueError("an NPC cannot consent to marriage with itself")
    if status not in ("동의", "거절", "철회", "사용됨"):
        raise ValueError("NPC marriage consent status must be 동의, 거절, 철회, or 사용됨")
    if decision_tick is not None and (isinstance(decision_tick, bool) or not isinstance(decision_tick, int) or decision_tick != current_shijin):
        raise ValueError("marriage consent decision tick must match the current world clock")
    if not isinstance(event, EventRecord):
        raise ValueError("marriage consent requires a validated relationship event")
    if event.event_type != "관계 변화" or event.result != status:
        raise ValueError("marriage consent requires a matching relationship event")
    existing = next(
        (
            item for item in state.relationships
            if item.subject_id == subject_id and item.target_id == partner_id
        ),
        None,
    )
    promises = list(existing.promises) if existing is not None else []
    latest_status = next(
        (
            promise.get("status")
            for promise in reversed(promises)
            if isinstance(promise, dict)
            and promise.get("type") == "혼인 동의"
            and promise.get("partner_id") == partner_id
        ),
        None,
    )
    if status == "사용됨" and latest_status != "동의":
        raise ValueError("only active marriage consent can be consumed")
    promise = {"type": "혼인 동의", "partner_id": partner_id, "status": status}
    if decision_tick is not None:
        promise["decided_at_shijin"] = decision_tick
    promises.append(promise)
    return record_relationship_change(
        state,
        subject_id=subject_id,
        target_id=partner_id,
        changes={"promises": promises},
        event=event,
        current_shijin=current_shijin,
    )


__all__ = ["record_relationship_change", "record_npc_marriage_consent"]
