import pytest

from app.domain.models import CharacterRecord, EventRecord, GameState, ItemRecord
from app.services.player_trade_actions import PlayerTradeActions
from app.services.session import GameSession


def make_session(*, player_role="buyer", buyer_balance=1000):
    buyer = CharacterRecord(
        character_id="buyer", name="구매자", currency_wen=buyer_balance, location="market",
    )
    seller = CharacterRecord(
        character_id="seller", name="판매자", currency_wen=100, location="market",
    )
    acquisition = EventRecord(
        event_id="event-acquire",
        occurred_at="서기 900년 1월 1일 자시",
        related_entities=["seller", "item-trade"],
        event_type="물품 취득",
        result="취득",
    )
    item = ItemRecord(
        item_id="item-trade", category="잡화", name="교역용 물품",
        quantity=2, weight="미확인", owner_id="seller", holder_id="seller",
        current_location="market", acquisition_event_id="event-acquire",
    )
    player = buyer if player_role == "buyer" else seller
    npc = seller if player_role == "buyer" else buyer
    return GameSession(GameState(
        player=player, npcs=[npc], items=[item], events=[acquisition],
        world_tick_shijin=2,
    ))


def settle(actions, **overrides):
    args = {
        "trade_id": "trade-player-1",
        "buyer_id": "buyer",
        "seller_id": "seller",
        "item_id": "item-trade",
        "amount_wen": 500,
        "trade_location_id": "market",
        "buyer_agreed": True,
        "seller_agreed": True,
        "currency_transaction_id": "tx-player-1",
        "currency_event_id": "event-money-player-1",
        "item_event_id": "event-item-player-1",
        "occurred_at": "서기 900년 1월 1일 축시",
        "expected_world_tick": 2,
    }
    args.update(overrides)
    return actions.settle(**args)


def test_player_trade_actions_settle_when_player_is_buyer():
    session = make_session()
    result = settle(PlayerTradeActions(session))
    assert result.player.currency_wen == 500
    assert result.npcs[0].currency_wen == 600
    assert result.items[0].owner_id == "player"
    assert result.trades[0].buyer_id == "player"
    assert session.snapshot() == result


def test_player_trade_actions_settle_when_player_is_seller():
    session = make_session(player_role="seller")
    result = settle(PlayerTradeActions(session))
    assert result.player.currency_wen == 600
    assert result.npcs[0].currency_wen == 500
    assert result.items[0].owner_id == "npc" if False else result.items[0].owner_id == "buyer"
    assert result.trades[0].seller_id == "player"


def test_player_trade_actions_reject_trade_between_other_characters():
    session = make_session()
    with pytest.raises(ValueError, match="session player must be the buyer or seller"):
        settle(PlayerTradeActions(session), buyer_id="npc", seller_id="seller")
    assert session.snapshot().trades == []
    assert session.snapshot().player.currency_wen == 1000


def test_player_trade_actions_reject_missing_player():
    session = GameSession(GameState(world_tick_shijin=2))
    with pytest.raises(ValueError, match="player character has not been created"):
        settle(PlayerTradeActions(session))
    assert session.snapshot().trades == []


def test_player_trade_actions_preserve_atomic_failure_for_insufficient_funds():
    session = make_session(buyer_balance=1)
    with pytest.raises(ValueError, match="insufficient currency"):
        settle(PlayerTradeActions(session))
    snapshot = session.snapshot()
    assert snapshot.player.currency_wen == 1
    assert snapshot.npcs[0].currency_wen == 100
    assert snapshot.items[0].owner_id == "seller"
    assert snapshot.trades == []


def test_player_trade_actions_require_both_explicit_agreements():
    session = make_session()
    with pytest.raises(ValueError, match="both buyer and seller"):
        settle(PlayerTradeActions(session), seller_agreed=False)
    assert session.snapshot().trades == []


def test_player_trade_actions_reject_stale_world_tick():
    session = make_session()
    with pytest.raises(ValueError, match="world clock changed"):
        settle(PlayerTradeActions(session), expected_world_tick=1)
    assert session.snapshot().trades == []
