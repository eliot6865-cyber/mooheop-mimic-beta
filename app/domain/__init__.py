"""Canonical domain data contracts for the wuxia RPG beta."""

from app.domain.npc_models import (\n    InformationRecord,\n    NpcMessageRecord,\n    NpcScheduleRecord,\n    NpcTravelRecord,\n    OpportunityAcquisitionRecord,\n    OpportunityDiscoveryRecord,\n    OpportunityRecord,\n    ScheduleExecutionRecord,\n    TravelRouteRecord,\n    TravelSegmentRecord,\n)\n\nfrom app.domain.models import (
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
    "InformationRecord",\n    "NpcMessageRecord",\n    "NpcScheduleRecord",\n    "NpcTravelRecord",\n    "OpportunityAcquisitionRecord",\n    "OpportunityDiscoveryRecord",\n    "OpportunityRecord",\n    "ScheduleExecutionRecord",\n    "TravelRouteRecord",\n    "TravelSegmentRecord",\n    "CharacterRecord",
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
