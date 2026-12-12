"""Atomic transfers using the canonically fixed currency conversion.

All balances are stored in wen (文), the smallest unit: 1 silver liang is
1,000 wen and 1 gold liang is 10,000 wen. No market price is inferred here.
"""
from typing import Literal

from app.domain.models import (
    CharacterRecord,
    CurrencyTransactionRecord,
    EventRecord,
    GameState,
)


def transfer_currency(
    state: GameState,
    *,
    transaction_id: str,
    from_character_id: str,
    to_character_id: str,
    amount_wen: int,
    transaction_type: Literal["거래", "보상", "증여", "벌금", "몰수", "환급", "대여", "상환", "상속"],
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Transfer currency between two characters as one validated state change."""
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int):
        raise ValueError("currency transfer time must be an integer")
    if current_shijin != state.world_tick_shijin:
        raise ValueError("currency transfer time must match the current world clock")
    if isinstance(amount_wen, bool) or not isinstance(amount_wen, int) or amount_wen <= 0:
        raise ValueError("currency amount must be a positive integer number of wen")
    if from_character_id == to_character_id:
        raise ValueError("currency transfer participants must differ")
    if any(tx.transaction_id == transaction_id for tx in state.currency_transactions):
        raise ValueError("currency transaction ID already exists")
    if not isinstance(event, EventRecord):
        raise ValueError("currency transfer requires a validated EventRecord")
    if event.event_type != "화폐 이동":
        raise ValueError("currency transfer event must use event type: 화폐 이동")
    if event.event_id in {item.event_id for item in state.events}:
        raise ValueError("currency transfer event already exists")
    if not {from_character_id, to_character_id}.issubset(set(event.related_entities)):
        raise ValueError("currency transfer event must reference both participants")

    characters = ([state.player] if state.player is not None else []) + state.npcs
    by_id = {character.character_id: character for character in characters}
    if from_character_id not in by_id or to_character_id not in by_id:
        raise ValueError("currency transfer references an unknown character")
    sender = by_id[from_character_id]
    recipient = by_id[to_character_id]
    if sender.currency_wen < amount_wen:
        raise ValueError("insufficient currency balance")

    changed_characters = {
        from_character_id: CharacterRecord.model_validate({
            **sender.model_dump(),
            "currency_wen": sender.currency_wen - amount_wen,
        }),
        to_character_id: CharacterRecord.model_validate({
            **recipient.model_dump(),
            "currency_wen": recipient.currency_wen + amount_wen,
        }),
    }
    transaction = CurrencyTransactionRecord(
        transaction_id=transaction_id,
        from_character_id=from_character_id,
        to_character_id=to_character_id,
        amount_wen=amount_wen,
        transaction_type=transaction_type,
        occurred_at_shijin=current_shijin,
        event_id=event.event_id,
    )
    return GameState.model_validate({
        **state.model_dump(),
        "player": (
            changed_characters.get(state.player.character_id, state.player).model_dump()
            if state.player is not None else None
        ),
        "npcs": [
            changed_characters.get(character.character_id, character).model_dump()
            for character in state.npcs
        ],
        "currency_transactions": [
            *state.currency_transactions, transaction.model_dump()
        ],
        "events": [*state.events, event.model_dump()],
    })


__all__ = ["transfer_currency"]
