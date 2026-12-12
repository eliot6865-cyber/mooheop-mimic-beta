"""Domain services for atomic game-state transitions."""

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
from app.services.persistence import SQLiteSaveStore
from app.services.family import (
    create_family,
    end_marriage,
    record_childbirth,
    record_marriage,
    record_succession,
)
from app.services.life import advance_character_ages
from app.services.npc_autonomy import (
    advance_npc_travel_record,
    advance_npc_travels,
    advance_world_time,
    deliver_due_npc_messages,
    execute_npc_schedule,
    create_npc_goal,
    generate_npc_information_goals,
    generate_npc_opportunity_goals,
    plan_npc_goal_schedules,
    record_opportunity_acquisition,
    record_opportunity_discovery,
    run_due_npc_schedules,
    start_npc_travel,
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
    "SQLiteSaveStore",
    "create_family",
    "end_marriage",
    "record_childbirth",
    "record_marriage",
    "record_succession",
    "advance_character_ages",
    "advance_npc_travel_record",
    "advance_npc_travels",
    "advance_world_time",
    "deliver_due_npc_messages",
    "execute_npc_schedule",
    "create_npc_goal",
    "generate_npc_information_goals",
    "generate_npc_opportunity_goals",
    "plan_npc_goal_schedules",
    "record_opportunity_acquisition",
    "record_opportunity_discovery",
    "run_due_npc_schedules",
    "start_npc_travel",
]
