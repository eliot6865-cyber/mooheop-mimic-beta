"""Domain services for atomic game-state transitions.

The package surface exposes trusted service adapters and read projections.
It is not an HTTP authorization boundary; player actions still require a
server-selected, authenticated GameSession before being used by an application.
"""

from app.services.character_progression import (
    apply_core_stat_xp,
    apply_calculated_max_hp,
    apply_calculated_max_mp,
    apply_permanent_max_hp_change,
    apply_hp_recovery,
    apply_mp_recovery,
    advance_cultivation_substage,
    resolve_character_realm_breakthrough,
    apply_martial_art_mastery_xp,
)
from app.services.inventory import record_item_acquisition
from app.services.injuries import begin_injury_treatment, complete_injury_treatment
from app.services.persistence import (
    SQLiteSaveStore,
    create_unverified_save_record,
    restore_verified_game_state,
    restore_verified_save_record,
)
from app.services.family import (
    create_family,
    end_marriage,
    record_childbirth,
    record_marriage,
    record_succession,
)
from app.services.life import advance_character_ages, record_npc_death, record_player_death
from app.services.relationships import (
    record_relationship_change,
    record_npc_marriage_consent,
)
from app.services.npc_autonomy import (
    advance_npc_travel_record,
    advance_npc_travels,
    advance_world_time,
    deliver_due_npc_messages,
    execute_npc_schedule,
    create_npc_goal,
    generate_npc_information_goals,
    generate_npc_quest_goals,
    generate_npc_marriage_goals,
    generate_npc_opportunity_goals,
    plan_npc_goal_schedules,
    record_opportunity_acquisition,
    record_opportunity_discovery,
    run_due_npc_schedules,
    start_npc_travel,
)
from app.services.session import GameSession
from app.services.player_combat_actions import PlayerCombatActions
from app.services.player_training_actions import PlayerTrainingActions
from app.services.player_travel_actions import PlayerTravelActions
from app.services.player_opportunity_actions import PlayerOpportunityActions
from app.services.player_character_creation_actions import PlayerCharacterCreationActions
from app.services.player_currency_actions import PlayerCurrencyActions
from app.services.player_family_actions import PlayerFamilyActions
from app.services.player_information_actions import PlayerInformationActions
from app.services.player_inventory_actions import PlayerInventoryActions
from app.services.player_progression_actions import PlayerProgressionActions
from app.services.player_quest_actions import PlayerQuestActions
from app.services.quest_evidence import evaluate_quest_objective, attach_quest_evidence_context
from app.services.player_relationship_actions import PlayerRelationshipActions
from app.services.player_trade_actions import PlayerTradeActions
from app.services.player_views import (
    get_player_character_sheet,
    get_player_combat_history,
    get_player_dashboard,
    get_player_economy,
    get_player_family_history,
    get_player_inventory,
    get_player_known_information,
    get_player_opportunity_journal,
    get_player_quest_journal,
    get_player_read_model,
    get_player_relationships,
)

__all__ = [
    "apply_core_stat_xp",
    "apply_calculated_max_hp",
    "apply_calculated_max_mp",
    "apply_permanent_max_hp_change",
    "apply_hp_recovery",
    "apply_mp_recovery",
    "advance_cultivation_substage",
    "resolve_character_realm_breakthrough",
    "apply_martial_art_mastery_xp",
    "record_item_acquisition",
    "begin_injury_treatment",
    "complete_injury_treatment",
    "SQLiteSaveStore",
    "create_unverified_save_record",
    "restore_verified_game_state",
    "restore_verified_save_record",
    "create_family",
    "end_marriage",
    "record_childbirth",
    "record_marriage",
    "record_succession",
    "advance_character_ages",
    "record_npc_death",
    "record_player_death",
    "record_relationship_change",
    "record_npc_marriage_consent",
    "advance_npc_travel_record",
    "advance_npc_travels",
    "advance_world_time",
    "deliver_due_npc_messages",
    "execute_npc_schedule",
    "create_npc_goal",
    "generate_npc_information_goals",
    "generate_npc_quest_goals",
    "generate_npc_marriage_goals",
    "generate_npc_opportunity_goals",
    "plan_npc_goal_schedules",
    "record_opportunity_acquisition",
    "record_opportunity_discovery",
    "run_due_npc_schedules",
    "start_npc_travel",
    "GameSession",
    "PlayerCombatActions",
    "PlayerCurrencyActions",
    "PlayerFamilyActions",
    "PlayerInformationActions",
    "PlayerInventoryActions",
    "PlayerProgressionActions",
    "PlayerQuestActions",
    "evaluate_quest_objective",
    "attach_quest_evidence_context",
    "PlayerRelationshipActions",
    "PlayerTradeActions",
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
]
