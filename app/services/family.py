"""Atomic family-life transitions with explicit event provenance.

The caller supplies all IDs, timestamps, and the validated event. This service
does not invent eligibility, consent, age, fertility, or succession outcomes.
"""
from typing import Literal

from app.domain.life_models import (
    FamilyRecord,
    MarriageRecord,
    ParentChildRecord,
    SuccessionRecord,
)
from app.domain.models import EventRecord, GameState


def _event_for(
    state: GameState,
    event: EventRecord,
    *,
    event_type: str,
    related_ids: set[str],
    current_shijin: int,
) -> None:
    if not isinstance(event, EventRecord):
        raise ValueError("family transition requires a validated EventRecord")
    if event.event_id in {item.event_id for item in state.events}:
        raise ValueError("family event has already been recorded")
    if event.event_type != event_type:
        raise ValueError(f"family event must use event type: {event_type}")
    if not related_ids.issubset(set(event.related_entities)):
        raise ValueError("family event must reference every affected character")
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int):
        raise ValueError("family transition time must be an integer")
    if current_shijin != state.world_tick_shijin:
        raise ValueError("family transition time must match the current world clock")


def _family(state: GameState, family_id: str) -> FamilyRecord:
    family = next((item for item in state.families if item.family_id == family_id), None)
    if family is None:
        raise ValueError("unknown family")
    return family


def _character_ids(state: GameState) -> set[str]:
    return {
        item.character_id
        for item in ([state.player] if state.player is not None else []) + state.npcs
    }


def _replace_family(state: GameState, changed: FamilyRecord, event: EventRecord) -> GameState:
    families = [
        changed.model_dump() if item.family_id == changed.family_id else item.model_dump()
        for item in state.families
    ]
    return GameState.model_validate({
        **state.model_dump(),
        "families": families,
        "events": [*state.events, event.model_dump()],
    })


def create_family(
    state: GameState,
    *,
    family_id: str,
    name: str,
    founder_id: str,
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Create a family with its founder as initial head."""
    _event_for(
        state, event, event_type="가문 창설",
        related_ids={founder_id}, current_shijin=current_shijin,
    )
    if family_id in {item.family_id for item in state.families}:
        raise ValueError("family ID already exists")
    if founder_id not in _character_ids(state):
        raise ValueError("unknown family founder")
    family = FamilyRecord(
        family_id=family_id,
        name=name,
        member_ids=[founder_id],
        founder_id=founder_id,
        head_id=founder_id,
        established_at_shijin=current_shijin,
    )
    return GameState.model_validate({
        **state.model_dump(),
        "families": [*state.families, family.model_dump()],
        "events": [*state.events, event.model_dump()],
    })


def record_marriage(
    state: GameState,
    *,
    family_id: str,
    marriage_id: str,
    partner_ids: list[str],
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Record a marriage and add both spouses to the family roster."""
    family = _family(state, family_id)
    _event_for(
        state, event, event_type="혼인",
        related_ids=set(partner_ids), current_shijin=current_shijin,
    )
    if len(partner_ids) != 2 or len(set(partner_ids)) != 2:
        raise ValueError("marriage requires exactly two distinct partners")
    if not set(partner_ids).issubset(_character_ids(state)):
        raise ValueError("marriage references an unknown character")
    if any(m.marriage_id == marriage_id for f in state.families for m in f.marriages):
        raise ValueError("marriage ID already exists")
    marriage = MarriageRecord(
        marriage_id=marriage_id,
        partner_ids=partner_ids,
        married_at_shijin=current_shijin,
        event_id=event.event_id,
    )
    changed = FamilyRecord.model_validate({
        **family.model_dump(),
        "member_ids": list(dict.fromkeys([*family.member_ids, *partner_ids])),
        "marriages": [*family.marriages, marriage.model_dump()],
    })
    return _replace_family(state, changed, event)


def record_childbirth(
    state: GameState,
    *,
    family_id: str,
    relation_id: str,
    parent_ids: list[str],
    child_id: str,
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Record a birth, lineage, and the child's family membership atomically."""
    family = _family(state, family_id)
    _event_for(
        state, event, event_type="출생",
        related_ids={*parent_ids, child_id}, current_shijin=current_shijin,
    )
    if not set(parent_ids).issubset(set(family.member_ids)):
        raise ValueError("birth parents must belong to the family")
    if child_id not in _character_ids(state):
        raise ValueError("unknown child character")
    if child_id in family.member_ids:
        raise ValueError("child is already a family member")
    if any(r.relation_id == relation_id for f in state.families for r in f.parent_child):
        raise ValueError("parent-child relation ID already exists")
    relation = ParentChildRecord(
        relation_id=relation_id,
        parent_ids=parent_ids,
        child_id=child_id,
        born_at_shijin=current_shijin,
        event_id=event.event_id,
    )
    changed = FamilyRecord.model_validate({
        **family.model_dump(),
        "member_ids": [*family.member_ids, child_id],
        "parent_child": [*family.parent_child, relation.model_dump()],
    })
    updated = _replace_family(state, changed, event)
    child = updated.player if updated.player and updated.player.character_id == child_id else next(
        npc for npc in updated.npcs if npc.character_id == child_id
    )
    newborn = child.model_copy(update={"age": 0, "birth_tick": current_shijin})
    player = newborn if updated.player and updated.player.character_id == child_id else updated.player
    npcs = [
        newborn if npc.character_id == child_id else npc
        for npc in updated.npcs
    ]
    return GameState.model_validate({
        **updated.model_dump(),
        "player": player.model_dump() if player is not None else None,
        "npcs": [npc.model_dump() for npc in npcs],
    })


def end_marriage(
    state: GameState,
    *,
    family_id: str,
    marriage_id: str,
    status: Literal["해소", "사별"],
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Close an active marriage without deleting its historical record."""
    family = _family(state, family_id)
    marriage = next((item for item in family.marriages if item.marriage_id == marriage_id), None)
    if marriage is None:
        raise ValueError("unknown marriage")
    if marriage.status != "혼인":
        raise ValueError("marriage is already ended")
    if status == "사별" and not any(
        death.character_id in marriage.partner_ids for death in state.deaths
    ):
        raise ValueError("widowhood requires a recorded death of one marriage partner")
    event_type = "혼인 해소" if status == "해소" else "사별"
    _event_for(
        state, event, event_type=event_type,
        related_ids=set(marriage.partner_ids), current_shijin=current_shijin,
    )
    changed_marriage = MarriageRecord.model_validate({
        **marriage.model_dump(),
        "status": status,
        "ended_at_shijin": current_shijin,
        "ended_event_id": event.event_id,
    })
    changed = FamilyRecord.model_validate({
        **family.model_dump(),
        "marriages": [
            changed_marriage.model_dump() if item.marriage_id == marriage_id else item.model_dump()
            for item in family.marriages
        ],
    })
    return _replace_family(state, changed, event)


def record_succession(
    state: GameState,
    *,
    family_id: str,
    succession_id: str,
    predecessor_id: str,
    successor_id: str,
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Transfer the family head and preserve the succession history."""
    family = _family(state, family_id)
    _event_for(
        state, event, event_type="가주 승계",
        related_ids={predecessor_id, successor_id}, current_shijin=current_shijin,
    )
    if family.head_id != predecessor_id:
        raise ValueError("predecessor must be the current family head")
    if successor_id not in family.member_ids:
        raise ValueError("successor must be a family member")
    if predecessor_id == successor_id:
        raise ValueError("predecessor and successor must differ")
    if any(r.succession_id == succession_id for f in state.families for r in f.succession_history):
        raise ValueError("succession ID already exists")
    succession = SuccessionRecord(
        succession_id=succession_id,
        predecessor_id=predecessor_id,
        successor_id=successor_id,
        occurred_at_shijin=current_shijin,
        event_id=event.event_id,
    )
    changed = FamilyRecord.model_validate({
        **family.model_dump(),
        "head_id": successor_id,
        "succession_history": [*family.succession_history, succession.model_dump()],
    })
    return _replace_family(state, changed, event)


__all__ = [
    "create_family",
    "record_marriage",
    "record_childbirth",
    "end_marriage",
    "record_succession",
]
