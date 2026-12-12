from app.domain.models import (
    CharacterRecord,
    GameState,
    QuestParticipationRecord,
    QuestRecord,
    RewardDefinitionRecord,
)
from app.domain.npc_models import NpcGoalRecord, OpportunityRecord, TravelRouteRecord, TravelSegmentRecord
from app.services.account_runtime import AccountSessionRegistry
from app.services.persistence import SQLiteSaveStore
from app.services.player_opportunity_actions import PlayerOpportunityActions
from app.services.player_quest_actions import PlayerQuestActions


def test_authenticated_account_playthrough_persists_quest_evidence_completion_and_reward(tmp_path):
    database = tmp_path / "core-playthrough.sqlite3"
    account = "kakao:50123"
    registry = AccountSessionRegistry(database)
    session = registry.get_or_create(account)

    player = CharacterRecord(
        character_id="player",
        name="주인공",
        talent="수재",
        realm="삼류",
        realm_stage="초입",
        hp=100,
        max_hp=100,
        mp=90,
        max_mp=90,
        core_stats={"STR": 40, "AGI": 40, "STA": 40, "DUR": 40, "SENSE": 40},
        location="here",
    )
    quest = QuestRecord(
        quest_id="quest-core-playthrough",
        acceptance_mode="협력",
        status="모집중",
        objective={
            "evidence_requirements": [{
                "event_type": "기연 발견",
                "related_entity_id": "cache-core-playthrough",
                "minimum_count": 1,
                "result_equals": "발견",
                "actor_id": "player",
            }]
        },
        rewards={
            "distribution": "기여도 기반 공동 지급",
            "item_reward_definition_ids": ["reward-core-playthrough"],
        },
    )
    opportunity = OpportunityRecord(
        opportunity_id="cache-core-playthrough",
        location_id="here",
        available_from_shijin=0,
        expires_at_shijin=10,
        precondition_key="opportunity_open",
    )
    reward = RewardDefinitionRecord(
        reward_definition_id="reward-core-playthrough",
        category="영약",
        name="설령초",
        quantity=1,
    )
    initialized = session.apply(
        lambda current: GameState.model_validate({
            **current.model_dump(),
            "player": player.model_dump(),
            "quests": [quest.model_dump()],
            "opportunities": [opportunity.model_dump()],
            "reward_definitions": [reward.model_dump()],
        }),
        expected_world_tick=0,
    )

    quest_actions = PlayerQuestActions(session)
    accepted = quest_actions.accept(quest.quest_id, expected_world_tick=0)
    assert accepted.quest_participations[0].status == "수락"
    quest_actions.record_contribution(
        quest.quest_id,
        "investigation",
        100,
        expected_world_tick=0,
    )

    discovered = PlayerOpportunityActions(session).discover(
        opportunity.opportunity_id,
        quest_id=quest.quest_id,
        expected_world_tick=0,
    )
    evidence = next(
        event for event in discovered.events
        if event.event_type == "기연 발견"
    )
    assert evidence.quest_id == quest.quest_id
    assert evidence.actor_id == "player"

    completed = quest_actions.complete_from_evidence(
        quest.quest_id,
        expected_world_tick=0,
    )
    assert completed.quest_participations[0].status == "완료"
    assert completed.quests[0].status == "완료"

    claimed = quest_actions.claim_canonical_item_reward(
        quest.quest_id,
        expected_world_tick=0,
    )
    assert claimed.items[0].name == "설령초"
    assert claimed.items[0].owner_id == "player"
    assert claimed.items[0].holder_id == "player"
    assert claimed.quest_item_reward_claims[0].character_id == "player"

    store = SQLiteSaveStore(database)
    records = store.list_saves(account)
    assert len(records) == 6
    assert all(record.validation_result == "미검증" for record in records)
    assert all(
        records[index].save_id == records[index + 1].parent_save_id
        for index in range(len(records) - 1)
    )
    assert records[-1].state == claimed
    assert registry.list_save_summaries(account)[-1]["validation_result"] == "미검증"
    assert "state" not in registry.list_save_summaries(account)[-1]



def test_persisted_player_travel_and_canonical_world_clock_complete_together(tmp_path):
    from decimal import Decimal

    from app.domain.models import CharacterRecord
    from app.domain.npc_models import TravelRouteRecord, TravelSegmentRecord
    from app.services.player_travel_actions import PlayerTravelActions

    database = tmp_path / "core-travel-integration.sqlite3"
    account = "kakao:60123"
    registry = AccountSessionRegistry(database)
    session = registry.get_or_create(account)
    player = CharacterRecord(
        character_id="player",
        name="주인공",
        talent="수재",
        realm="삼류",
        realm_stage="초입",
        hp=100,
        max_hp=100,
        mp=90,
        max_mp=90,
        core_stats={"STR": 40, "AGI": 40, "STA": 40, "DUR": 40, "SENSE": 40},
        location="origin",
    )
    route = TravelRouteRecord(
        route_id="origin-destination",
        origin_location_id="origin",
        destination_location_id="destination",
        segments=[TravelSegmentRecord(
            origin_location_id="origin",
            destination_location_id="destination",
            distance_li=Decimal("20"),
            travel_time_shijin=2,
            travel_mode="육로",
        )],
    )
    session.apply(
        lambda current: current.model_copy(update={
            "player": player,
            "travel_routes": [route],
        }),
        expected_world_tick=0,
    )

    started = PlayerTravelActions(session).start_travel(
        "destination",
        expected_world_tick=0,
    )
    assert started.player_travels[0].status == "이동중"

    arrived = session.advance_time(2, expected_world_tick=0)
    assert arrived.world_tick_shijin == 2
    assert arrived.player.location == "destination"
    assert arrived.player_travels[0].status == "도착"
    assert any(event.event_type == "플레이어 이동 도착" for event in arrived.events)

    records = SQLiteSaveStore(database).list_saves(account)
    assert len(records) == 3
    assert records[-1].state == arrived
    assert records[-1].validation_result == "미검증"
    assert records[0].save_id == records[1].parent_save_id
    assert records[1].save_id == records[2].parent_save_id



def test_npc_quest_travel_completion_survives_verified_sidecar_restart(tmp_path):
    from app.domain.calendar import format_world_datetime
    from app.domain.models import EventRecord
    from app.services.canonical_rules_hash import compute_canonical_rules_hash
    from app.services.npc_autonomy import execute_npc_schedule, plan_npc_goal_schedules
    from app.services.save_validator import validate_and_attest_latest_save

    database = tmp_path / "npc-quest-travel-playthrough.sqlite3"
    account = "kakao:50124"
    registry = AccountSessionRegistry(database)
    session = registry.get_or_create(account)

    player = CharacterRecord(character_id="player", name="주인공", location="origin")
    npc = CharacterRecord(character_id="npc-a", name="자율 NPC", location="origin")
    quest = QuestRecord(
        quest_id="quest-npc-travel-playthrough",
        acceptance_mode="협력",
        status="진행중",
        objective={
            "evidence_requirements": [
                {
                    "event_type": "NPC 이동 시작",
                    "related_entity_id": "route-npc-playthrough",
                    "minimum_count": 1,
                    "result_equals": "이동중",
                    "actor_id": "npc-a",
                },
                {
                    "event_type": "NPC 이동 도착",
                    "related_entity_id": "route-npc-playthrough",
                    "minimum_count": 1,
                    "result_equals": "도착",
                    "actor_id": "npc-a",
                },
            ]
        },
    )
    participation = QuestParticipationRecord(
        quest_id=quest.quest_id,
        character_id="npc-a",
        accepted_at_shijin=0,
        status="수락",
    )
    route = TravelRouteRecord(
        route_id="route-npc-playthrough",
        origin_location_id="origin",
        destination_location_id="destination",
        segments=[TravelSegmentRecord(
            origin_location_id="origin",
            destination_location_id="destination",
            distance_li=20,
            travel_time_shijin=2,
            travel_mode="육로",
        )],
    )
    source_event = EventRecord(
        event_id="npc-goal-source",
        occurred_at=format_world_datetime(0),
        related_entities=["npc-a", quest.quest_id],
        event_type="NPC 목표 발생",
        result="퀘스트 이동",
    )
    goal = NpcGoalRecord(
        goal_id="goal-npc-travel-playthrough",
        npc_id="npc-a",
        goal_type="퀘스트 이동",
        description="정본 경로를 따라 목적지에 도착한다",
        priority=70,
        urgency=70,
        created_at_shijin=0,
        action_type="travel",
        target_id=route.route_id,
        quest_id=quest.quest_id,
        precondition_key="npc_ready",
        source_event_id=source_event.event_id,
    )
    session.apply(
        lambda current: GameState.model_validate({
            **current.model_dump(),
            "player": player,
            "npcs": [npc],
            "quests": [quest],
            "quest_participations": [participation],
            "travel_routes": [route],
            "npc_goals": [goal],
            "events": [source_event],
        }),
        expected_world_tick=0,
    )

    planned = session.apply(
        lambda state: plan_npc_goal_schedules(state, current_shijin=0),
        expected_world_tick=0,
    )
    schedule = next(item for item in planned.npc_schedules if item.goal_id == goal.goal_id)
    started = session.apply(
        lambda state: execute_npc_schedule(
            state,
            schedule_id=schedule.schedule_id,
            current_shijin=0,
            occurred_at=format_world_datetime(0),
            world_preconditions={"npc_ready": True},
        ),
        expected_world_tick=0,
    )
    assert next(item for item in started.quest_participations if item.character_id == "npc-a").status == "수락"
    assert next(item for item in started.quests if item.quest_id == quest.quest_id).status == "진행중"

    arrived = session.advance_time(2, expected_world_tick=0)
    arrival = next(event for event in arrived.events if event.event_type == "NPC 이동 도착")
    assert arrival.quest_id == quest.quest_id
    assert arrival.actor_id == "npc-a"
    assert arrived.world_tick_shijin == 2
    assert next(item for item in arrived.quest_participations if item.character_id == "npc-a").status == "완료"
    assert next(item for item in arrived.quests if item.quest_id == quest.quest_id).status == "완료"

    store = SQLiteSaveStore(database)
    latest = store.latest_save(account)
    assert latest is not None and latest.state == arrived
    assert latest.validation_result == "미검증"
    rules_hash = compute_canonical_rules_hash()
    attested = validate_and_attest_latest_save(
        store,
        account,
        latest.save_id,
        rule_version="1.1",
        world_version="2.0",
        validator_version="local-sidecar-1",
        rules_hash=rules_hash,
    )
    assert attested.validation_result == "검증 통과"
    assert attested.parent_save_id == latest.save_id

    restarted = AccountSessionRegistry(
        database,
        expected_rules_hash=rules_hash,
        expected_validator_version="local-sidecar-1",
    )
    restored = restarted.get_or_create(account)
    assert restored.snapshot() == arrived
    assert restored.snapshot().world_tick_shijin == 2
