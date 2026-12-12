import uuid

import pytest

from app.domain.models import CharacterRecord, GameState
from app.services.initial_world import FACTION_ROSTER, NPC_ROSTER, initialize_canonical_world


def _player_state():
    return GameState(player=CharacterRecord(
        character_id=str(uuid.uuid4()),
        name="시험자",
        realm="삼류",
        realm_stage="초입",
        hp=100,
        max_hp=100,
        mp=90,
        max_mp=90,
        core_stats={"STR": 10, "AGI": 10, "STA": 10, "DUR": 10, "SENSE": 10},
    ))


def test_initial_world_seeds_only_canonical_public_npcs_and_factions():
    seeded = initialize_canonical_world(_player_state())

    assert len(NPC_ROSTER) == 10
    assert len(seeded.npcs) == 10
    assert len(seeded.factions) == len(FACTION_ROSTER) == 21

    ids = [npc.character_id for npc in seeded.npcs]
    assert len(ids) == len(set(ids))
    assert all(uuid.UUID(value).version == 4 for value in ids)

    by_name = {npc.name: npc for npc in seeded.npcs}
    assert set(by_name) == {entry["name"] for entry in NPC_ROSTER}
    # Canon records reported realms as public reputation, not verified NPC stats.
    assert all(npc.realm is None and npc.core_stats == {} for npc in seeded.npcs)
    assert by_name["모용경"].faction["faction_id"] == "murong_clan"
    assert by_name["혜명대사"].faction["faction_id"] == "shaolin"

    profiles = seeded.records_and_codex["public_npc_profiles"]
    assert profiles[by_name["진무양"].character_id]["reported_realm"] == "화경"
    assert seeded.world_state["initial_world_seed"]["npc_profiles"] == "public_reputation_only"
    assert seeded.world_state["initial_world_seed"]["quests"] == "not_seeded_no_canonical_individual_records"
    assert seeded.world_state["initial_world_seed"]["opportunities"] == "not_seeded_no_canonical_individual_records"
    assert seeded.quests == []
    assert seeded.opportunities == []


def test_initial_world_seed_rejects_duplicate_or_uninitialized_world():
    seeded = initialize_canonical_world(_player_state())
    with pytest.raises(ValueError, match="already populated"):
        initialize_canonical_world(seeded)

    no_player = GameState()
    with pytest.raises(ValueError, match="player character"):
        initialize_canonical_world(no_player)
