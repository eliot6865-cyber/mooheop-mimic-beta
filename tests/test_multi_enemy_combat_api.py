from fastapi.testclient import TestClient

from app.domain.models import CharacterRecord, GameState
from app.services.session import GameSession


def combatant(character_id, name, agi):
    return CharacterRecord(
        character_id=character_id,
        name=name,
        realm="삼류",
        realm_stage="초입",
        hp=100,
        mp=100,
        core_stats={"STR": 40, "AGI": agi, "STA": 40, "DUR": 30, "SENSE": 50},
        location="yard",
    )


def test_authenticated_api_starts_encounter_against_multiple_npcs(monkeypatch):
    import app.main as main_module

    player = combatant("player", "주인공", 100)
    npc_a = combatant("npc-a", "적 A", 60)
    npc_b = combatant("npc-b", "적 B", 50)
    session = GameSession(GameState(player=player, npcs=[npc_a, npc_b], world_tick_shijin=7))
    monkeypatch.setattr(main_module, "get_authenticated_game_session", lambda request: session)
    client = TestClient(main_module.app)

    response = client.post("/api/v1/player/actions/combat/start", json={
        "target_id": "npc-a",
        "opponent_ids": ["npc-b"],
        "expected_world_tick": 7,
    })

    assert response.status_code == 200
    encounter = session.snapshot().combat_encounters[0]
    assert set(encounter.participant_ids) == {"player", "npc-a", "npc-b"}
    assert encounter.side_by_participant == {
        "player": "player", "npc-a": "opponents", "npc-b": "opponents"
    }
    assert response.json()["participant_count"] == 3


def test_authenticated_api_rejects_duplicate_opponent_ids(monkeypatch):
    import app.main as main_module

    player = combatant("player", "주인공", 100)
    npc_a = combatant("npc-a", "적 A", 60)
    session = GameSession(GameState(player=player, npcs=[npc_a], world_tick_shijin=7))
    monkeypatch.setattr(main_module, "get_authenticated_game_session", lambda request: session)
    client = TestClient(main_module.app)

    response = client.post("/api/v1/player/actions/combat/start", json={
        "target_id": "npc-a",
        "opponent_ids": ["npc-a"],
        "expected_world_tick": 7,
    })
    assert response.status_code == 422
    assert session.snapshot().combat_encounters == []
