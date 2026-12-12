import pytest

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.player_currency_actions import PlayerCurrencyActions
from app.services.session import GameSession


def make_session():
    return GameSession(GameState(
        player=CharacterRecord(character_id="player", name="주인공", currency_wen=2500),
        npcs=[CharacterRecord(character_id="npc", name="상대", currency_wen=500)],
        world_tick_shijin=4,
    ))


def currency_event(event_id="currency-player-1", amount=1200):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 2일 진시",
        related_entities=["player", "npc"],
        event_type="화폐 이동",
        cause="상대에게 문을 건넴",
        result=f"{amount}문 지급",
    )


def test_player_currency_action_binds_sender_to_session_player_and_updates_ledger():
    session = make_session()
    result = PlayerCurrencyActions(session).transfer(
        "npc",
        transaction_id="tx-player-1",
        amount_wen=1200,
        transaction_type="증여",
        event=currency_event(),
        expected_world_tick=4,
    )
    assert result.player.currency_wen == 1300
    assert result.npcs[0].currency_wen == 1700
    tx = result.currency_transactions[0]
    assert (tx.from_character_id, tx.to_character_id, tx.amount_wen) == ("player", "npc", 1200)
    assert tx.transaction_type == "증여"
    assert result.events[-1].event_id == "currency-player-1"


def test_player_currency_action_rejects_unknown_recipient_and_self_transfer_atomically():
    session = make_session()
    actions = PlayerCurrencyActions(session)
    with pytest.raises(ValueError, match="unknown character"):
        actions.transfer(
            "missing", transaction_id="tx-missing", amount_wen=1,
            transaction_type="증여",
            event=EventRecord(
                event_id="missing-recipient", occurred_at="시각",
                related_entities=["player", "missing"], event_type="화폐 이동",
                result="1문 지급",
            ),
        )
    with pytest.raises(ValueError, match="themselves"):
        actions.transfer(
            "player", transaction_id="tx-self", amount_wen=1,
            transaction_type="증여",
            event=EventRecord(
                event_id="self-recipient", occurred_at="시각",
                related_entities=["player"], event_type="화폐 이동",
                result="1문 지급",
            ),
        )
    assert session.snapshot().player.currency_wen == 2500
    assert session.snapshot().currency_transactions == []


def test_player_currency_action_rejects_insufficient_funds_stale_tick_and_trade_bypass():
    session = make_session()
    actions = PlayerCurrencyActions(session)
    with pytest.raises(ValueError, match="insufficient"):
        actions.transfer(
            "npc", transaction_id="tx-poor", amount_wen=2501,
            transaction_type="증여", event=currency_event("poor", 2501),
        )
    with pytest.raises(ValueError, match="world clock changed"):
        actions.transfer(
            "npc", transaction_id="tx-stale", amount_wen=1,
            transaction_type="증여", event=currency_event("stale", 1),
            expected_world_tick=3,
        )
    with pytest.raises(ValueError, match="only 증여"):
        actions.transfer(
            "npc", transaction_id="tx-trade", amount_wen=1,
            transaction_type="거래", event=currency_event("trade", 1),
        )
    assert session.snapshot().player.currency_wen == 2500
    assert session.snapshot().currency_transactions == []


def test_player_currency_action_requires_a_player_character():
    session = GameSession(GameState(world_tick_shijin=4))
    with pytest.raises(ValueError, match="player character has not been created"):
        PlayerCurrencyActions(session).transfer(
            "npc", transaction_id="tx-no-player", amount_wen=1,
            transaction_type="증여", event=currency_event(),
        )
