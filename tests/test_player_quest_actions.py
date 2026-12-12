import pytest

from app.domain.models import CharacterRecord, GameState, QuestRecord
from app.services.player_quest_actions import PlayerQuestActions
from app.services.session import GameSession


def make_session():
    return GameSession(GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[CharacterRecord(character_id="npc", name="NPC")],
        quests=[QuestRecord(
            quest_id="quest-1",
            acceptance_mode="협력",
            status="모집중",
        )],
    ))


def test_player_quest_actions_bind_all_changes_to_session_player():
    session = make_session()
    actions = PlayerQuestActions(session)

    accepted = actions.accept("quest-1", expected_world_tick=0)
    assert [(p.character_id, p.status) for p in accepted.quest_participations] == [
        ("player", "수락")
    ]

    contributed = actions.record_contribution(
        "quest-1", "investigation", 75, expected_world_tick=0
    )
    assert contributed.quest_participations[0].contribution == {"investigation": 75}

    completed = actions.update_participation(
        "quest-1", "완료", expected_world_tick=0
    )
    assert completed.quest_participations[0].status == "완료"
    assert session.snapshot() == completed


def test_player_quest_actions_reject_missing_player_without_mutating_session():
    session = GameSession(GameState(
        quests=[QuestRecord(
            quest_id="quest-1",
            acceptance_mode="협력",
            status="모집중",
        )]
    ))
    with pytest.raises(ValueError, match="player character has not been created"):
        PlayerQuestActions(session).accept("quest-1", expected_world_tick=0)
    assert session.snapshot().quest_participations == []


def test_player_quest_actions_reject_stale_world_tick_atomically():
    session = make_session()
    with pytest.raises(ValueError, match="world clock changed"):
        PlayerQuestActions(session).accept("quest-1", expected_world_tick=1)
    assert session.snapshot().quest_participations == []


def test_player_quest_actions_do_not_accept_caller_selected_character_ids():
    actions = PlayerQuestActions(make_session())
    with pytest.raises(TypeError):
        actions.accept("quest-1", character_id="npc")


def _completed_player_quest_session(*, player_currency=0):
    from app.domain.models import RewardDefinitionRecord
    state = GameState(
        player=CharacterRecord(
            character_id="player", name="주인공", currency_wen=player_currency,
            location="reward-hall",
        ),
        npcs=[CharacterRecord(character_id="payer", name="지급자", currency_wen=1000)],
        quests=[QuestRecord(
            quest_id="quest-reward", acceptance_mode="협력", status="모집중",
        )],
        reward_definitions=[RewardDefinitionRecord(
            reward_definition_id="reward-herb", category="영약",
            name="설령초", quantity=1,
        )],
    )
    state = PlayerQuestActions(GameSession(state)).accept("quest-reward", expected_world_tick=0)
    session = GameSession(state)
    actions = PlayerQuestActions(session)
    actions.record_contribution(
        "quest-reward", "investigation", 100, expected_world_tick=0,
    )
    actions.update_participation(
        "quest-reward", "완료", expected_world_tick=0,
    )
    snapshot = session.snapshot()
    session.apply(
        lambda current: GameState.model_validate({
            **current.model_dump(),
            "quests": [
                quest.model_copy(update={"status": "완료"}).model_dump()
                for quest in current.quests
            ],
        }),
        expected_world_tick=0,
    )
    return session, actions


def test_player_quest_actions_claim_currency_reward_as_session_player():
    session, actions = _completed_player_quest_session()
    claimed = actions.claim_currency_reward(
        "quest-reward",
        total_amount_wen=500,
        payer_id="payer",
        claim_id="player-currency-claim",
        transaction_id="player-reward-tx",
        event_id="player-reward-event",
        occurred_at="서기 900년 1월 1일 자시",
        expected_world_tick=0,
    )
    assert claimed.player.currency_wen == 500
    assert claimed.npcs[0].currency_wen == 500
    assert claimed.quest_reward_claims[0].character_id == "player"
    assert session.snapshot() == claimed


def test_player_quest_actions_claim_item_reward_as_session_player():
    session, actions = _completed_player_quest_session()
    claimed = actions.claim_item_reward(
        "quest-reward",
        "reward-herb",
        total_quantity=2,
        claim_id="player-item-claim",
        item_id="player-reward-item",
        event_id="player-reward-item-event",
        occurred_at="서기 900년 1월 1일 자시",
        location_id="reward-hall",
        expected_world_tick=0,
    )
    assert len(claimed.items) == 1
    assert claimed.items[0].owner_id == "player"
    assert claimed.items[0].holder_id == "player"
    assert claimed.quest_item_reward_claims[0].character_id == "player"
    assert session.snapshot() == claimed


def test_player_quest_reward_claims_reject_stale_tick_without_mutating_session():
    session, actions = _completed_player_quest_session()
    before = session.snapshot()
    with pytest.raises(ValueError, match="world clock changed"):
        actions.claim_currency_reward(
            "quest-reward",
            total_amount_wen=500,
            payer_id="payer",
            claim_id="stale-claim",
            transaction_id="stale-tx",
            event_id="stale-event",
            occurred_at="시각",
            expected_world_tick=1,
        )
    assert session.snapshot() == before
