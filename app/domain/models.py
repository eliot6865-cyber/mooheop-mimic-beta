"""Typed data contracts derived from the approved canonical specifications.

This module deliberately does not generate IDs, calculate game rules, define
missing state transitions, or connect persistence/authentication services.
Unknown canonical payload shapes remain opaque until separately specified.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CanonicalModel(BaseModel):
    """Base for explicitly named canonical fields; unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ItemRecord(CanonicalModel):
    """Item fields explicitly listed in DATA_SCHEMA_AND_SAVE.md."""

    item_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    name: str = Field(min_length=1)
    quantity: int
    weight: Any
    owner_id: str | None = None
    holder_id: str | None = None
    current_location: Any = None
    status: Any = None
    effect: Any = None
    source: Any = None
    acquisition_event_id: str | None = None
    information_confidence: str | None = None


class CharacterRecord(CanonicalModel):
    """Character/NPC fields listed in DATA_SCHEMA_AND_SAVE.md."""

    character_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    age: int | None = None
    gender: str | None = None
    origin: Any = None
    occupation: Any = None
    faction: Any = None
    talent: Any = None
    constitution: Any = None
    yin_yang: Any = None
    weapon_affinity: Any = None
    realm: Any = None
    realm_stage: Any = None
    hp: int | None = None
    mp: int | None = None
    core_stats: dict[str, int] = Field(default_factory=dict)
    xp: dict[str, int] = Field(default_factory=dict)
    meridians_dantian: dict[str, Any] = Field(default_factory=dict)
    martial_arts: list[Any] = Field(default_factory=list)
    injuries: list[Any] = Field(default_factory=list)
    status_conditions: list[Any] = Field(default_factory=list)
    personality: Any = None
    goals: list[Any] = Field(default_factory=list)
    relationships: list[Any] = Field(default_factory=list)
    known_information: list[Any] = Field(default_factory=list)
    secrets: list[Any] = Field(default_factory=list)
    location: Any = None
    schedule: Any = None
    life_status: Any = None


class EventRecord(CanonicalModel):
    """Event fields listed in DATA_SCHEMA_AND_SAVE.md."""

    event_id: str = Field(min_length=1)
    occurred_at: str
    location: Any = None
    cause: Any = None
    related_entities: list[str] = Field(default_factory=list)
    event_type: str = Field(min_length=1)
    conditions: Any = None
    deadline: Any = None
    result: Any = None
    impact: Any = None
    witnesses: list[str] = Field(default_factory=list)
    information_visibility: Any = None
    information_confidence: Any = None


class RelationshipRecord(CanonicalModel):
    """Separate relationship axes; only affection has a canonical numeric range."""

    subject_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    trust: Any = None
    affection: int | None = Field(default=None, ge=-100, le=100)
    wariness: Any = None
    hostility: Any = None
    debt_or_favor: Any = None
    grudge: Any = None
    promises: list[Any] = Field(default_factory=list)
    cause_event_id: str | None = None


class QuestRecord(CanonicalModel):
    """Quest fields described in GAME_RULEBOOK.md and QUICK_GUIDE.md."""

    quest_id: str = Field(min_length=1)
    client: Any = None
    objective: Any = None
    conditions: Any = None
    restrictions: Any = None
    rewards: Any = None
    deadline: Any = None
    related_entities: list[str] = Field(default_factory=list)
    risk: Any = None
    contribution: Any = None
    status: Any = None
    result: Any = None


class GameState(CanonicalModel):
    """Single shared game-state view; UI-specific state stores are not modeled."""

    player: CharacterRecord | None = None
    npcs: list[CharacterRecord] = Field(default_factory=list)
    items: list[ItemRecord] = Field(default_factory=list)
    events: list[EventRecord] = Field(default_factory=list)
    quests: list[QuestRecord] = Field(default_factory=list)
    relationships: list[RelationshipRecord] = Field(default_factory=list)
    world_state: dict[str, Any] = Field(default_factory=dict)
    factions: dict[str, Any] = Field(default_factory=dict)
    schedules: dict[str, Any] = Field(default_factory=dict)
    records_and_codex: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def ensure_unique_canonical_ids(self) -> "GameState":
        character_ids = [
            character.character_id
            for character in ([self.player] if self.player is not None else []) + self.npcs
        ]
        item_ids = [item.item_id for item in self.items]
        event_ids = [event.event_id for event in self.events]
        quest_ids = [quest.quest_id for quest in self.quests]

        for label, values in (
            ("character_id", character_ids),
            ("item_id", item_ids),
            ("event_id", event_ids),
            ("quest_id", quest_ids),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"duplicate {label} in game state")

        return self


class SaveRecord(CanonicalModel):
    """Save metadata and the unified state snapshot described by the save schema."""

    save_id: str = Field(min_length=1)
    save_version: int
    created_at: str
    in_game_datetime: str
    parent_save_id: str | None = None
    rule_version: str
    world_version: str
    rules_hash: str | None = None
    validator_version: str | None = None
    validation_execution_id: str | None = None
    last_validated_at: str | None = None
    validation_result: str
    rollback_save_id: str | None = None
    change_summary: Any = None
    state: GameState


__all__ = [
    "CharacterRecord",
    "EventRecord",
    "GameState",
    "ItemRecord",
    "QuestRecord",
    "RelationshipRecord",
    "SaveRecord",
]
