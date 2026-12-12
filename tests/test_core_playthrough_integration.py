from app.domain.models import (
    CharacterRecord,
    GameState,
    QuestRecord,
    RewardDefinitionRecord,
)
from app.domain.npc_models import OpportunityRecord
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
