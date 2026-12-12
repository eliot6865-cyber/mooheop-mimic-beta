"""The trusted session-bound player services have a stable package surface."""

import app.services as services


def test_game_session_and_player_action_adapters_are_public_services():
    expected = {
        "GameSession",
        "generate_npc_marriage_goals",
        "generate_npc_quest_goals",
        "create_unverified_save_record",
        "restore_verified_game_state",
        "restore_verified_save_record",
        "PlayerCombatActions",
        "PlayerCurrencyActions",
        "PlayerFamilyActions",
        "PlayerInformationActions",
        "PlayerInventoryActions",
        "PlayerProgressionActions",
        "PlayerQuestActions",
        "PlayerRelationshipActions",
        "PlayerTradeActions",
    }

    assert expected <= set(services.__all__)
    for name in expected:
        assert getattr(services, name) is not None


def test_player_read_projections_are_public_services():
    expected = {
        "get_player_character_sheet",
        "get_player_combat_history",
        "get_player_dashboard",
        "get_player_economy",
        "get_player_family_history",
        "get_player_inventory",
        "get_player_known_information",
        "get_player_opportunity_journal",
        "get_player_quest_journal",
        "get_player_read_model",
        "get_player_relationships",
    }

    assert expected <= set(services.__all__)
    for name in expected:
        assert callable(getattr(services, name))
