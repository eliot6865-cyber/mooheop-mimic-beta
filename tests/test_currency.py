import pytest
from pydantic import ValidationError

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.currency import transfer_currency


def _event(event_id="money-event", *participants, amount_wen=None):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 1일 자시",
        event_type="화폐 이동",
        related_entities=list(participants),
        result=f"{amount_wen}문 지급" if amount_wen is not None else None,
    )


def _state():
    return GameState(
        player=CharacterRecord(
            character_id="player", name="주인공", currency_wen=2500
        ),
        npcs=[
            CharacterRecord(character_id="merchant", name="상인", currency_wen=500)
        ],
        world_tick_shijin=4,
    )


def test_currency_transfer_updates_both_wallets_and_records_event_atomically():
    state = transfer_currency(
        _state(),
        transaction_id="tx-1",
        from_character_id="player",
        to_character_id="merchant",
        amount_wen=1200,
        transaction_type="거래",
        event=_event("event-1", "player", "merchant", amount_wen=1200),
        current_shijin=4,
    )
    assert state.player.currency_wen == 1300
    assert state.npcs[0].currency_wen == 1700
    assert state.currency_transactions[0].amount_wen == 1200
    assert state.currency_transactions[0].event_id == "event-1"
    assert state.events[0].event_id == "event-1"


def test_currency_transfer_rejects_insufficient_funds_without_partial_mutation():
    original = _state()
    with pytest.raises(ValueError, match="insufficient"):
        transfer_currency(
            original,
            transaction_id="tx-1",
            from_character_id="player",
            to_character_id="merchant",
            amount_wen=2501,
            transaction_type="거래",
            event=_event("event-1", "player", "merchant"),
            current_shijin=4,
        )
    assert original.player.currency_wen == 2500
    assert original.npcs[0].currency_wen == 500
    assert original.currency_transactions == []
    assert original.events == []


def test_currency_transfer_requires_event_and_clock_consistency():
    state = _state()
    with pytest.raises(ValueError, match="world clock"):
        transfer_currency(
            state, transaction_id="tx-1", from_character_id="player",
            to_character_id="merchant", amount_wen=1, transaction_type="보상",
            event=_event("event-1", "player", "merchant"), current_shijin=3,
        )
    with pytest.raises(ValueError, match="both participants"):
        transfer_currency(
            state, transaction_id="tx-1", from_character_id="player",
            to_character_id="merchant", amount_wen=1, transaction_type="보상",
            event=_event("event-2", "player"), current_shijin=4,
        )


def test_currency_wallet_rejects_negative_and_boolean_balances():
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="bad", name="오류", currency_wen=-1)
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="bad", name="오류", currency_wen=True)


def test_game_state_rejects_currency_event_with_tampered_amount():
    state = transfer_currency(
        _state(),
        transaction_id="tx-amount",
        from_character_id="player",
        to_character_id="merchant",
        amount_wen=1200,
        transaction_type="거래",
        event=_event("event-amount", "player", "merchant", amount_wen=1200),
        current_shijin=4,
    )
    tampered_events = [
        event.model_copy(update={"result": "1199문 지급"}).model_dump()
        if event.event_id == "event-amount" else event.model_dump()
        for event in state.events
    ]
    with pytest.raises(ValueError, match="invalid event reference"):
        GameState.model_validate({**state.model_dump(), "events": tampered_events})
