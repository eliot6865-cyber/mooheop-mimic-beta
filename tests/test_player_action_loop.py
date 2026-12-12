"""Cross-service smoke test for the trusted session-bound player loop."""

from app.domain.models import (
    CharacterRecord,
    EventRecord,
    GameState,
    ItemRecord,
    QuestRecord,
)
from app.services.player_currency_actions import PlayerCurrencyActions
from app.services.player_inventory_actions import PlayerInventoryActions
from app.services.player_quest_actions import PlayerQuestActions
from app.services.player_relationship_actions import PlayerRelationshipActions
from app.services.player_trade_actions import PlayerTradeActions
from app.services.session import GameSession


def test_player_actions_share_one_session_and_refresh_the_read_model():
    session = GameSession(GameState(
        player=CharacterRecord(
            character_id="player",
            name="주인공",
            currency_wen=1000,
            location="장안",
            core_stats={"STR": 10, "AGI": 10, "STA": 10, "DUR": 10, "SENSE": 10},
        ),
        npcs=[CharacterRecord(character_id="npc", name="동행인", currency_wen=200, location="장안")],
        quests=[QuestRecord(
            quest_id="quest-1",
            acceptance_mode="협력",
            status="모집중",
            objective="산길의 흔적을 조사한다",
        )],
        items=[ItemRecord(
            item_id="item-2",
            category="도구",
            name="횃불",
            quantity=1,
            weight=1,
            owner_id="npc",
            holder_id="npc",
            current_location="장안",
            acquisition_event_id="item-2-acquired",
        ), ItemRecord(
            item_id="item-1",
            category="도구",
            name="밧줄",
            quantity=1,
            weight=1,
            owner_id="player",
            holder_id="player",
            current_location="장안",
            acquisition_event_id="item-acquired",
        )],
        events=[EventRecord(
            event_id="item-2-acquired",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["item-2", "npc"],
            event_type="물품 획득",
            result="횃불 획득",
        ), EventRecord(
            event_id="item-acquired",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["item-1", "player"],
            event_type="물품 획득",
            result="밧줄 획득",
        )],
    ))

    PlayerQuestActions(session).accept("quest-1", expected_world_tick=0)
    PlayerRelationshipActions(session).record_change(
        "npc",
        changes={"affection": 15},
        event=EventRecord(
            event_id="relationship-1",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["player", "npc"],
            event_type="관계 변화",
            cause="함께 길을 나섬",
            result="주인공이 동행인에 대한 평가를 갱신함",
        ),
        expected_world_tick=0,
    )
    PlayerInventoryActions(session).transfer(
        "item-1",
        event=EventRecord(
            event_id="item-gifted",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["item-1", "player", "npc"],
            event_type="물품 소유·보유 상태 변경",
            cause="동행인에게 밧줄을 건넴",
            result="증여로 소유권 및 보유권 이전",
        ),
        transfer_kind="증여",
        new_owner_id="npc",
        new_holder_id="npc",
        new_location="장안",
        expected_world_tick=0,
    )

    PlayerCurrencyActions(session).transfer(
        "npc",
        transaction_id="currency-gift-1",
        amount_wen=300,
        transaction_type="증여",
        event=EventRecord(
            event_id="currency-gifted",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["player", "npc"],
            event_type="화폐 이동",
            cause="동행인에게 문을 건넴",
            result="300문 지급",
        ),
        expected_world_tick=0,
    )

    PlayerTradeActions(session).settle(
        trade_id="trade-1",
        buyer_id="player",
        seller_id="npc",
        item_id="item-2",
        amount_wen=100,
        trade_location_id="장안",
        buyer_agreed=True,
        seller_agreed=True,
        currency_transaction_id="trade-payment-1",
        currency_event_id="trade-payment-event",
        item_event_id="trade-item-event",
        occurred_at="서기 900년 1월 1일 자시",
        expected_world_tick=0,
    )

    view = session.read_player_view()
    assert [entry["quest"]["quest_id"] for entry in view["quest_journal"]] == ["quest-1"]
    assert [item["item_id"] for item in view["inventory"]["held"]] == ["item-2"]
    assert view["inventory"]["owned_elsewhere"] == []
    assert view["economy"]["balance_wen"] == 600
    assert [trade["trade_id"] for trade in view["economy"]["completed_trades"]] == ["trade-1"]
    assert [
        (tx["from_character_id"], tx["to_character_id"], tx["amount_wen"])
        for tx in view["economy"]["transactions"]
    ] == [("player", "npc", 300), ("player", "npc", 100)]
    assert [
        (entry["subject_id"], entry["target_id"], entry["affection"])
        for entry in view["relationships"]
    ] == [("player", "npc", 15)]
    assert {event["event_id"] for event in view["chronicle"]} >= {
        "relationship-1", "item-gifted", "currency-gifted", "trade-payment-event", "trade-item-event",
    }

    # Returned projections are detached; editing one cannot mutate the live session.
    view["relationships"][0]["affection"] = -100
    assert session.snapshot().relationships[0].affection == 15
    assert session.snapshot().player.currency_wen == 600
    assert session.snapshot().npcs[0].currency_wen == 600
