import pytest

from app.domain.models import CharacterRecord, GameState, MartialArtRecord
from app.services.player_combat_actions import PlayerCombatActions
from app.services.session import GameSession


def fighter(character_id: str, name: str, *, location: str = "yard") -> CharacterRecord:
    return CharacterRecord(
        character_id=character_id,
        name=name,
        realm="삼류",
        realm_stage="초입",
        hp=100,
        mp=100,
        core_stats={"STR": 40, "AGI": 50, "STA": 40, "DUR": 30, "SENSE": 50},
        martial_arts=[MartialArtRecord(
            martial_art_id=f"art-{character_id}",
            name="기초무공",
            category="검법",
            martial_realm_stars=1,
            overall_mastery_stars=1,
            techniques=[],
        )],
        location=location,
    )


def make_session() -> GameSession:
    return GameSession(GameState(
        player=fighter("player", "주인공"),
        npcs=[fighter("npc", "상대")],
        world_tick_shijin=7,
    ))


def test_player_combat_action_starts_encounter_in_the_same_session():
    session = make_session()
    actions = PlayerCombatActions(session)

    result = actions.start_encounter(
        encounter_id="player-fight",
        participant_ids=["player", "npc"],
        turn_order=["player", "npc"],
        location_id="yard",
        occurred_at="서기 900년 1월 2일 축시",
        expected_world_tick=7,
    )

    assert result.combat_encounters[0].participant_ids == ["player", "npc"]
    assert result.combat_encounters[0].current_actor_id == "player"
    assert result.combat_encounters[0].status == "진행중"
    assert session.snapshot() == result
    assert session.read_player_view()["dashboard"]["active_combat_count"] == 1
    assert len(session.read_player_view()["combat_history"]["encounters"]) == 1


def test_player_combat_action_rejects_encounter_without_player():
    session = make_session()
    before = session.snapshot()

    with pytest.raises(ValueError, match="active player must participate"):
        PlayerCombatActions(session).start_encounter(
            encounter_id="npc-only-fight",
            participant_ids=["npc", "other"],
            turn_order=["npc", "other"],
            location_id="yard",
            occurred_at="시각",
            expected_world_tick=7,
        )

    assert session.snapshot() == before


def test_player_combat_action_rejects_stale_world_tick_atomically():
    session = make_session()
    before = session.snapshot()

    with pytest.raises(ValueError, match="world clock changed"):
        PlayerCombatActions(session).start_encounter(
            encounter_id="stale-fight",
            participant_ids=["player", "npc"],
            turn_order=["player", "npc"],
            location_id="yard",
            occurred_at="시각",
            expected_world_tick=6,
        )

    assert session.snapshot() == before


def test_player_combat_action_rejects_invalid_encounter_without_mutating_session():
    session = make_session()
    before = session.snapshot()

    with pytest.raises(ValueError, match="turn order"):
        PlayerCombatActions(session).start_encounter(
            encounter_id="bad-order-fight",
            participant_ids=["player", "npc"],
            turn_order=["player", "player"],
            location_id="yard",
            occurred_at="시각",
            expected_world_tick=7,
        )

    assert session.snapshot() == before
