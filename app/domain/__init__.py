"""Canonical domain data contracts for the wuxia RPG beta."""

from app.domain.npc_models import (
    InformationRecord,
    NpcMessageRecord,
    NpcScheduleRecord,
    NpcTravelRecord,
    OpportunityAcquisitionRecord,
    OpportunityDiscoveryRecord,
    OpportunityRecord,
    ScheduleExecutionRecord,
    TravelRouteRecord,
    TravelSegmentRecord,
)
from app.domain.models import (
    CharacterRecord,
    EventRecord,
    GameState,
    ItemRecord,
    MartialArtRecord,
    TechniqueRecord,
    WeaponAffinityRecord,
    QuestRecord,
    RelationshipRecord,
    SaveRecord,
)

__all__ = [
    "InformationRecord",
    "NpcMessageRecord",
    "NpcScheduleRecord",
    "NpcTravelRecord",
    "OpportunityAcquisitionRecord",
    "OpportunityDiscoveryRecord",
    "OpportunityRecord",
    "ScheduleExecutionRecord",
    "TravelRouteRecord",
    "TravelSegmentRecord",
    "CharacterRecord",
    "EventRecord",
    "GameState",
    "ItemRecord",
    "MartialArtRecord",
    "TechniqueRecord",
    "WeaponAffinityRecord",
    "QuestRecord",
    "RelationshipRecord",
    "SaveRecord",
]
