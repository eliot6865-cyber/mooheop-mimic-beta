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
