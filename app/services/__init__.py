"""Domain services for atomic game-state transitions."""

from app.services.npc_autonomy import (
    advance_npc_travel_record,
    advance_npc_travels,
    advance_world_time,
    deliver_due_npc_messages,
    execute_npc_schedule,
    record_opportunity_acquisition,
    record_opportunity_discovery,
    run_due_npc_schedules,
    start_npc_travel,
)

__all__ = [
    "advance_npc_travel_record",
    "advance_npc_travels",
    "advance_world_time",
    "deliver_due_npc_messages",
    "execute_npc_schedule",
    "record_opportunity_acquisition",
    "record_opportunity_discovery",
    "run_due_npc_schedules",
    "start_npc_travel",
]
