"""Cross-service smoke test for the trusted session-bound player loop."""

import pytest

from app.domain.models import (
    CharacterRecord,
    EventRecord,
    GameState,
    ItemRecord,
    InformationRecord,
    QuestRecord,
)
from app.domain.npc_models import TravelRouteRecord, TravelSegmentRecord
from app.services.npc_autonomy import start_npc_travel
from app.services.player_currency_actions import PlayerCurrencyActions
from app.services.player_combat_actions import PlayerCombatActions
from app.services.player_inventory_actions import PlayerInventoryActions
from app.services.player_information_actions import PlayerInformationActions
from app.services.player_family_actions import PlayerFamilyActions
from app.services.player_quest_actions import PlayerQuestActions
from app.services.player_progression_actions import PlayerProgressionActions
from app.services.player_relationship_actions import PlayerRelationshipActions
from app.services.player_trade_actions import PlayerTradeActions
from app.services.session import GameSession


def test_player_actions_share_one_session_and_refresh_the_read_model():
    session = GameSession(GameState(
        player=CharacterRecord(
            character_id="player",
            name="주인공",
            realm="삼류",
            realm_stage="초입",
            hp=100,
            mp=100,
            currency_wen=1000,
            location="장안",
            core_stats={"STR": 10, "AGI": 10, "STA": 10, "DUR": 10, "SENSE": 10},
        ),
        npcs=[CharacterRecord(
            character_id="npc",
            name="동행인",
            realm="삼류",
            realm_stage="초입",
            hp=100,
            mp=100,
            currency_wen=200,
            location="장안",
            core_stats={"STR": 10, "AGI": 10, "STA": 10, "DUR": 10, "SENSE": 10},
        )],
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
        information=[InformationRecord(
            information_id="player-known-info",
            subject_id="known-secret",
            source_event_id="information-source-event",
            confidence="확인",
            visibility="비공개",
            summary="주인공이 알고 있는 비밀",
            known_by=["player"],
        )],
        events=[EventRecord(
            event_id="information-source-event",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["player"],
            event_type="정보 원천",
            result="주인공이 비밀을 알게 됨",
        ), EventRecord(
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
    family_actions = PlayerFamilyActions(session)
    family_actions.create_family(
        family_id="family-player",
        name="주인공 가문",
        event=EventRecord(
            event_id="family-created",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["player"],
            event_type="가문 창설",
            result="주인공이 가문을 창설함",
        ),
    )
    family_actions.record_marriage(
        family_id="family-player",
        marriage_id="marriage-player-npc",
        partner_ids=["player", "npc"],
        event=EventRecord(
            event_id="family-marriage",
            occurred_at="서기 900년 1월 1일 자시",
            location="장안",
            related_entities=["player", "npc"],
            event_type="혼인",
            result="주인공과 동행인이 혼인함",
        ),
    )
    PlayerProgressionActions(session).apply_core_stat_xp(
        "STR", 100, expected_world_tick=0,
    )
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

    PlayerInformationActions(session).transmit(
        "npc",
        transmission_id="player-information-transmission",
        source_information_id="player-known-info",
        mode="정확전달",
        event_id="player-information-shared",
        occurred_at="서기 900년 1월 1일 자시",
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

    PlayerCombatActions(session).start_encounter(
        encounter_id="player-action-loop-fight",
        participant_ids=["player", "npc"],
        turn_order=["player", "npc"],
        location_id="장안",
        occurred_at="서기 900년 1월 1일 자시",
        expected_world_tick=0,
    )

    view = session.read_player_view()
    assert [entry["quest"]["quest_id"] for entry in view["quest_journal"]] == ["quest-1"]
    assert [item["item_id"] for item in view["inventory"]["held"]] == ["item-2"]
    assert view["inventory"]["owned_elsewhere"] == []
    assert view["family_history"][0]["family_id"] == "family-player"
    assert view["family_history"][0]["marriages"][0]["partner_ids"] == ["player", "npc"]
    assert [info["information_id"] for info in view["known_information"]] == ["player-known-info"]
    assert session.snapshot().information[0].known_by == ["player", "npc"]
    assert view["dashboard"]["active_combat_count"] == 1
    assert len(view["combat_history"]["encounters"]) == 1
    assert view["economy"]["balance_wen"] == 600
    assert session.snapshot().player.core_stats["STR"] == 11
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
        "family-created", "family-marriage", "player-information-shared",
    }

    # Returned projections are detached; editing one cannot mutate the live session.
    view["relationships"][0]["affection"] = -100
    assert session.snapshot().relationships[0].affection == 15
    assert session.snapshot().player.currency_wen == 600
    assert session.snapshot().npcs[0].currency_wen == 600


def test_progression_actions_apply_stat_and_martial_xp_to_same_session_player():
    from app.domain.models import CharacterRecord, GameState, MartialArtRecord
    from app.services.player_progression_actions import PlayerProgressionActions
    from app.services.session import GameSession

    session = GameSession(GameState(player=CharacterRecord(
        character_id="player-progression",
        name="주인공",
        core_stats={"STR": 50, "AGI": 50, "STA": 50, "DUR": 50, "SENSE": 50},
        xp={"STR": 75},
        martial_arts=[MartialArtRecord(
            martial_art_id="sword-art",
            name="검법",
            overall_mastery_stars=2,
            overall_mastery_xp=80,
        )],
    )))
    actions = PlayerProgressionActions(session)
    after_stat = actions.apply_core_stat_xp(
        "STR", 50, expected_world_tick=0,
    )
    assert after_stat.player.core_stats["STR"] == 51
    assert after_stat.player.xp["STR"] == 25

    after_mastery = actions.apply_martial_art_mastery_xp(
        "sword-art", 30, expected_world_tick=0,
    )
    assert after_mastery.player.martial_arts[0].overall_mastery_stars == 3
    assert after_mastery.player.martial_arts[0].overall_mastery_xp == 10
    assert session.snapshot().player.core_stats["STR"] == 51


def test_progression_actions_reject_invalid_transition_without_mutating_session():
    import pytest
    from app.domain.models import CharacterRecord, GameState
    from app.services.player_progression_actions import PlayerProgressionActions
    from app.services.session import GameSession

    session = GameSession(GameState(player=CharacterRecord(
        character_id="player-progression-invalid",
        name="주인공",
        core_stats={"STR": 50, "AGI": 50, "STA": 50, "DUR": 50, "SENSE": 50},
    )))
    actions = PlayerProgressionActions(session)
    before = session.snapshot()
    with pytest.raises(ValueError, match="unknown core stat"):
        actions.apply_core_stat_xp("UNKNOWN", 10, expected_world_tick=0)
    assert session.snapshot() == before
    with pytest.raises(ValueError, match="world clock changed"):
        actions.apply_core_stat_xp("STR", 10, expected_world_tick=1)
    assert session.snapshot() == before


def test_player_action_adapter_automatically_persists_when_session_is_account_bound(tmp_path):
    from app.domain.calendar import format_world_datetime
    from app.domain.models import SaveRecord
    from app.services.persistence import SQLiteSaveStore

    store = SQLiteSaveStore(tmp_path / "player-action-persistence.sqlite3")
    player = CharacterRecord(
        character_id="player",
        name="주인공",
        core_stats={"STR": 10, "AGI": 10, "STA": 10, "DUR": 10, "SENSE": 10},
    )

    def make_save(state):
        return SaveRecord(
            save_id="after-player-progression",
            save_version=1,
            created_at="2026-12-12T00:00:00Z",
            in_game_datetime=format_world_datetime(state.world_tick_shijin),
            rule_version="1.1",
            world_version="2.0",
            validation_result="미검증",
            state=state,
        )

    session = GameSession(
        GameState(player=player),
        save_store=store,
        account_id="authenticated-account",
        save_record_factory=make_save,
    )
    PlayerProgressionActions(session).apply_core_stat_xp(
        "STR", 100, expected_world_tick=0,
    )

    saved = store.latest_save("authenticated-account")
    assert saved is not None
    assert saved.save_id == "after-player-progression"
    assert saved.state.player.core_stats["STR"] == 11
    assert session.snapshot().player.core_stats["STR"] == 11


def test_player_recovery_advances_world_and_applies_canonical_rest_sleep_and_meditation_rates():
    def make_session():
        return GameSession(GameState(
            player=CharacterRecord(
                character_id="recovery-player",
                name="회복 수련자",
                hp=40,
                max_hp=100,
                mp=20,
                max_mp=100,
                location="장안",
            )
        ))

    rest_session = make_session()
    rest = PlayerProgressionActions(rest_session).recover("rest", 2, expected_world_tick=0)
    assert rest.world_tick_shijin == 2
    assert rest.player.hp == 44
    assert rest.player.mp == 30

    sleep_session = make_session()
    sleep = PlayerProgressionActions(sleep_session).recover("sleep", 2, expected_world_tick=0)
    assert sleep.world_tick_shijin == 2
    assert sleep.player.hp == 48
    assert sleep.player.mp == 30

    meditation_session = make_session()
    meditation = PlayerProgressionActions(meditation_session).recover(
        "meditation", 2, expected_world_tick=0,
    )
    assert meditation.world_tick_shijin == 2
    assert meditation.player.hp == 40
    assert meditation.player.mp == 40


def test_player_recovery_rejects_unknown_maximums_without_advancing_time():
    session = GameSession(GameState(
        player=CharacterRecord(
            character_id="unknown-recovery-player",
            name="미확정 자원",
            hp=20,
            mp=10,
            max_mp=100,
            location="장안",
        )
    ))
    with pytest.raises(ValueError, match="maximum HP and MP"):
        PlayerProgressionActions(session).recover("rest", 1, expected_world_tick=0)
    assert session.snapshot().world_tick_shijin == 0
    assert session.snapshot().player.hp == 20


def test_player_recovery_rejects_invalid_activity_without_mutating_session():
    session = GameSession(GameState(
        player=CharacterRecord(
            character_id="invalid-recovery-player",
            name="잘못된 회복",
            hp=20,
            max_hp=100,
            mp=10,
            max_mp=100,
            location="장안",
        )
    ))
    with pytest.raises(ValueError, match="activity must be"):
        PlayerProgressionActions(session).recover("instant_full_heal", 1, expected_world_tick=0)
    assert session.snapshot().world_tick_shijin == 0


def test_player_recovery_runs_npc_travel_and_world_clock_in_the_same_transition():
    route = TravelRouteRecord(
        route_id="recovery-route",
        origin_location_id="place-a",
        destination_location_id="place-b",
        segments=[
            TravelSegmentRecord(
                origin_location_id="place-a",
                destination_location_id="place-b",
                distance_li=10,
                travel_time_shijin=2,
                travel_mode="도보",
            )
        ],
    )
    state = GameState(
        player=CharacterRecord(
            character_id="resting-player",
            name="휴식 중인 주인공",
            hp=10,
            max_hp=100,
            mp=10,
            max_mp=100,
            location="place-c",
        ),
        npcs=[CharacterRecord(
            character_id="travelling-npc",
            name="이동 중인 NPC",
            hp=100,
            location="place-a",
        )],
        travel_routes=[route],
    )
    travelling = start_npc_travel(
        state,
        npc_id="travelling-npc",
        route_id="recovery-route",
        travel_id="npc-trip",
        event_id="npc-trip-start",
        occurred_at="서기 900년 1월 1일 자시",
        started_at_shijin=0,
    )
    session = GameSession(travelling)

    updated = PlayerProgressionActions(session).recover(
        "rest", 2, expected_world_tick=0,
    )

    assert updated.world_tick_shijin == 2
    assert updated.player.hp == 14
    assert updated.player.mp == 20
    assert updated.npcs[0].location == "place-b"
    assert updated.npc_travels[0].status == "도착"
    assert updated.npc_travels[0].elapsed_shijin == 2
