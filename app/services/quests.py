"""Quest acceptance, reservation, contribution, and shared reward primitives.

Exclusive reopening windows scale with quest grade (in shijin). The first
acceptor retains priority during that window; later participants may join
after it expires. Abandonment/failure by the reservation owner releases it
immediately. This module does not fabricate reward contents or issue items.
"""
from typing import Any, Literal

from app.domain.models import GameState, QuestParticipationRecord, QuestRecord
from app.services.rewards import distribute_integer_reward
from app.domain.models import EventRecord
from app.services.currency import transfer_currency

_REOPEN_DELAY_SHIJIN = {
    "F": 1,
    "E": 1,
    "D": 1,
    "C": 2,
    "B": 2,
    "A": 3,
    "S": 3,
    "SS": 4,
}
_ACTIVE = {"수락", "진행중"}
_TERMINAL = {"완료", "포기", "실패"}


def _quest_and_participant(state: GameState, quest_id: str, character_id: str):
    quest = next((q for q in state.quests if q.quest_id == quest_id), None)
    if quest is None:
        raise ValueError("unknown quest")
    if not any(
        c.character_id == character_id
        for c in ([state.player] if state.player is not None else []) + state.npcs
    ):
        raise ValueError("unknown quest participant")
    return quest


def _replace_quest(state: GameState, changed: QuestRecord) -> list[dict[str, Any]]:
    return [
        changed.model_dump() if quest.quest_id == changed.quest_id else quest.model_dump()
        for quest in state.quests
    ]


def accept_quest(
    state: GameState,
    *,
    quest_id: str,
    character_id: str,
    current_shijin: int,
) -> GameState:
    """Accept a cooperative quest or join an exclusive quest after its window."""
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int) or current_shijin != state.world_tick_shijin:
        raise ValueError("acceptance time must match the current world clock")
    quest = _quest_and_participant(state, quest_id, character_id)
    if quest.acceptance_mode not in ("협력", "선점"):
        raise ValueError("quest acceptance mode must be specified")
    if quest.status in ("완료", "실패", "취소"):
        raise ValueError("quest is no longer accepting participants")

    existing = next(
        (p for p in state.quest_participations
         if p.quest_id == quest_id and p.character_id == character_id),
        None,
    )
    if existing is not None and existing.status == "완료":
        raise ValueError("a completed participant cannot accept the same quest again")
    if existing is not None and existing.status in _ACTIVE:
        raise ValueError("character has already accepted this quest")

    changed_quest = quest
    if quest.acceptance_mode == "선점":
        if quest.grade is None:
            raise ValueError("exclusive quest requires a grade to determine reopening")
        if quest.reserved_by is not None and character_id != quest.reserved_by:
            if quest.reopen_at_shijin is None or current_shijin < quest.reopen_at_shijin:
                raise ValueError("exclusive quest is still reserved by its first acceptor")
        elif quest.reserved_by is None:
            delay = _REOPEN_DELAY_SHIJIN[quest.grade]
            changed_quest = quest.model_copy(update={
                "reserved_by": character_id,
                "reservation_started_at_shijin": current_shijin,
                "reopen_at_shijin": current_shijin + delay,
            })

    participation = QuestParticipationRecord(
        quest_id=quest_id,
        character_id=character_id,
        accepted_at_shijin=current_shijin,
        status="수락",
        contribution=existing.contribution if existing is not None else {},
    )
    participations = [
        p.model_dump() for p in state.quest_participations
        if not (p.quest_id == quest_id and p.character_id == character_id)
    ]
    participations.append(participation.model_dump())
    quests = _replace_quest(state, changed_quest.model_copy(update={"status": "진행중"}))
    return GameState.model_validate({
        **state.model_dump(),
        "quests": quests,
        "quest_participations": participations,
    })


def update_quest_participation(
    state: GameState,
    *,
    quest_id: str,
    character_id: str,
    status: Literal["진행중", "완료", "포기", "실패"],
    current_shijin: int,
) -> GameState:
    """Advance one participant; reservation owner abandonment/failure releases immediately."""
    quest = _quest_and_participant(state, quest_id, character_id)
    if (
        isinstance(current_shijin, bool)
        or not isinstance(current_shijin, int)
        or current_shijin != state.world_tick_shijin
    ):
        raise ValueError("participation time must match the current world clock")
    target = next(
        (p for p in state.quest_participations
         if p.quest_id == quest_id and p.character_id == character_id),
        None,
    )
    if target is None or target.status not in _ACTIVE:
        raise ValueError("no active quest participation to update")

    changed_participations = [
        p.model_copy(update={"status": status}).model_dump()
        if p.quest_id == quest_id and p.character_id == character_id
        else p.model_dump()
        for p in state.quest_participations
    ]
    changed_quest = quest
    if quest.reserved_by == character_id and status in _TERMINAL:
        changed_quest = quest.model_copy(update={
            "reserved_by": None,
            "reservation_started_at_shijin": None,
            "reopen_at_shijin": current_shijin,
        })
    any_active = any(
        p["quest_id"] == quest_id and p["status"] in _ACTIVE
        for p in changed_participations
    )
    new_quest_status = "진행중" if any_active else "모집중"
    changed_quest = changed_quest.model_copy(update={"status": new_quest_status})
    return GameState.model_validate({
        **state.model_dump(),
        "quests": _replace_quest(state, changed_quest),
        "quest_participations": changed_participations,
    })


def record_quest_contribution(
    state: GameState,
    *,
    quest_id: str,
    character_id: str,
    category: str,
    rating: int | float,
) -> GameState:
    """Record a normalized 0..100 contribution rating for an active participant."""
    allowed = {
        "combat.damage", "combat.kills", "combat.ally_protection",
        "combat.suppression", "combat.dangerous_engagement",
        "combat.outcome_impact", "intelligence", "investigation",
        "negotiation", "material_support",
    }
    if category not in allowed:
        raise ValueError("unknown quest contribution category")
    if isinstance(rating, bool) or not isinstance(rating, (int, float)) or not 0 <= rating <= 100:
        raise ValueError("quest contribution rating must be from 0 to 100")
    _quest_and_participant(state, quest_id, character_id)
    target = next(
        (p for p in state.quest_participations
         if p.quest_id == quest_id and p.character_id == character_id),
        None,
    )
    if target is None or target.status not in _ACTIVE:
        raise ValueError("contribution requires an active quest participant")
    if category.startswith("combat."):
        combat = dict(target.contribution.get("combat", {}))
        component = category.split(".", 1)[1]
        combat[component] = max(combat.get(component, 0), rating)
        contribution = {**target.contribution, "combat": combat}
    else:
        contribution = {
            **target.contribution,
            category: max(target.contribution.get(category, 0), rating),
        }
    updated = QuestParticipationRecord.model_validate({
        **target.model_dump(),
        "status": "진행중",
        "contribution": contribution,
    })
    participations = [
        updated.model_dump()
        if p.quest_id == quest_id and p.character_id == character_id
        else p.model_dump()
        for p in state.quest_participations
    ]
    return GameState.model_validate({
        **state.model_dump(),
        "quest_participations": participations,
    })


def allocate_quest_shared_reward(
    state: GameState,
    *,
    quest_id: str,
    total_units: int,
) -> dict[str, int]:
    """Allocate a divisible shared reward among contributors, excluding unique rewards."""
    if not any(q.quest_id == quest_id for q in state.quests):
        raise ValueError("unknown quest")
    contributions = {
        p.character_id: p.contribution
        for p in state.quest_participations
        if p.quest_id == quest_id and p.status in {"수락", "진행중", "완료"}
    }
    return distribute_integer_reward(total_units, contributions)



def claim_quest_currency_reward(
    state: GameState,
    *,
    quest_id: str,
    character_id: str,
    total_amount_wen: int,
    payer_id: str,
    claim_id: str,
    transaction_id: str | None = None,
    event_id: str | None = None,
    occurred_at: str = "",
    current_shijin: int,
) -> GameState:
    """Atomically pay a completed participant's contribution share exactly once.

    The total reward and payer are explicit inputs; this service never invents
    a quest reward amount or assumes who funds it.
    """
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int) or current_shijin != state.world_tick_shijin:
        raise ValueError("reward claim time must match the current world clock")
    if isinstance(total_amount_wen, bool) or not isinstance(total_amount_wen, int) or total_amount_wen < 0:
        raise ValueError("total reward must be a non-negative integer number of wen")
    quest = _quest_and_participant(state, quest_id, character_id)
    if quest.status != "완료":
        raise ValueError("quest must be completed before reward claims")
    if any(p.quest_id == quest_id and p.status in _ACTIVE for p in state.quest_participations):
        raise ValueError("all quest participants must reach a terminal status before reward claims")
    prior_claims = [claim for claim in state.quest_reward_claims if claim.quest_id == quest_id]
    if any(claim.total_amount_wen != total_amount_wen or claim.payer_id != payer_id for claim in prior_claims):
        raise ValueError("reward claims must use the original reward pool and payer")
    if any(claim.quest_id == quest_id and claim.character_id == character_id for claim in state.quest_reward_claims):
        raise ValueError("quest reward has already been claimed by this participant")
    participant = next(
        (p for p in state.quest_participations
         if p.quest_id == quest_id and p.character_id == character_id),
        None,
    )
    if participant is None or participant.status != "완료":
        raise ValueError("only a completed quest participant can claim a reward")
    completed = {
        p.character_id: p.contribution
        for p in state.quest_participations
        if p.quest_id == quest_id and p.status == "완료"
    }
    allocation = distribute_integer_reward(total_amount_wen, completed)
    amount = allocation.get(character_id, 0)
    if amount > 0:
        if not transaction_id or not event_id or not occurred_at:
            raise ValueError("positive reward claims require transaction, event, and occurrence identifiers")
        if payer_id == character_id:
            raise ValueError("reward payer and recipient must differ")
        event = EventRecord(
            event_id=event_id,
            occurred_at=occurred_at,
            cause="퀘스트 공동 보상 지급",
            related_entities=[quest_id, payer_id, character_id],
            event_type="화폐 이동",
            result=f"{amount}문 지급",
        )
        updated = transfer_currency(
            state,
            transaction_id=transaction_id,
            from_character_id=payer_id,
            to_character_id=character_id,
            amount_wen=amount,
            transaction_type="보상",
            event=event,
            current_shijin=current_shijin,
        )
    else:
        if transaction_id is not None or event_id is not None:
            raise ValueError("zero-share claims must not supply transaction or event IDs")
        updated = state
    claim = {
        "claim_id": claim_id,
        "quest_id": quest_id,
        "character_id": character_id,
        "amount_wen": amount,
        "total_amount_wen": total_amount_wen,
        "payer_id": payer_id,
        "claimed_at_shijin": current_shijin,
        "transaction_id": transaction_id if amount > 0 else None,
        "event_id": event_id if amount > 0 else None,
    }
    return GameState.model_validate({
        **updated.model_dump(),
        "quest_reward_claims": [*updated.quest_reward_claims, claim],
    })


__all__ = [
    "accept_quest",
    "update_quest_participation",
    "record_quest_contribution",
    "allocate_quest_shared_reward",
    "claim_quest_currency_reward",
]
