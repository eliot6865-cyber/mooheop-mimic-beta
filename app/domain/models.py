"""Typed data contracts derived from the approved canonical specifications.

This module deliberately does not generate IDs, calculate game rules, define
missing state transitions, or connect persistence/authentication services.
Unknown canonical payload shapes remain opaque until separately specified.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class CanonicalModel(BaseModel):
    """Base for explicitly named canonical fields; unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ItemRecord(CanonicalModel):
    """Item fields explicitly listed in DATA_SCHEMA_AND_SAVE.md."""

    item_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    name: str = Field(min_length=1)
    quantity: StrictInt = Field(ge=0)
    weight: Any
    owner_id: str | None = None
    holder_id: str | None = None
    current_location: Any = None
    status: Any = None
    effect: Any = None
    source: Any = None
    acquisition_event_id: str | None = None
    information_confidence: str | None = None


class TechniqueRecord(CanonicalModel):
    """A named martial-art technique; absent values remain explicitly unknown."""

    technique_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    ap_cost: int | None = Field(default=None, ge=0)
    mp_cost: int | None = Field(default=None, ge=0)
    base_damage: int | None = Field(default=None, ge=0)
    hit_modifier: int | None = None
    mastery_stars: int | None = Field(default=None, ge=1, le=10)
    mastery_xp: int | None = Field(default=None, ge=0)
    mastered: bool = False
    effects: Any = None
    conditions: Any = None
    duration: Any = None
    notes: Any = None


class MartialArtRecord(CanonicalModel):
    """Martial art identity, progression, compatibility, and its known techniques."""

    martial_art_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    category: str | None = None
    grade: Literal["기본", "일반", "고급", "절학", "비전", "신공", "전설"] | None = None
    martial_realm_stars: int | None = Field(default=None, ge=1, le=10)
    overall_mastery_stars: int | None = Field(default=None, ge=1, le=10)
    overall_mastery_xp: int | None = Field(default=None, ge=0)
    overall_mastered: bool = False
    manual_completeness: Any = None
    learn_conditions: Any = None
    compatible_weapons: list[str] = Field(default_factory=list)
    compatible_constitutions: list[str] = Field(default_factory=list)
    compatible_yin_yang: list[str] = Field(default_factory=list)
    techniques: list[TechniqueRecord] = Field(default_factory=list)
    advantages: Any = None
    weaknesses: Any = None
    countermeasures: Any = None
    mastery_conditions: Any = None
    known_limits: Any = None
    information_confidence: Any = None


class WeaponAffinityRecord(CanonicalModel):
    """A character weapon aptitude grade for one weapon category."""

    weapon_type: str = Field(min_length=1)
    grade: Literal["둔함", "부족", "평균", "양호", "우수", "천부적", "절대 적성"]
    roll: int | None = Field(default=None, ge=1, le=100)


class CharacterRecord(CanonicalModel):
    """Character/NPC fields listed in DATA_SCHEMA_AND_SAVE.md."""

    character_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    age: StrictInt | None = Field(default=None, ge=0)
    gender: str | None = None
    origin: Any = None
    occupation: Any = None
    faction: Any = None
    talent: Literal["범부", "수재", "천재", "절세천재", "무학의 기재"] | None = None
    constitution: Any = None
    yin_yang: Any = None
    weapon_affinity: WeaponAffinityRecord | None = None
    realm: Any = None
    realm_stage: Any = None
    hp: StrictInt | None = Field(default=None, ge=0)
    mp: StrictInt | None = Field(default=None, ge=0)
    core_stats: dict[str, StrictInt] = Field(default_factory=dict)
    xp: dict[str, StrictInt] = Field(default_factory=dict)
    insights: dict[str, StrictInt] = Field(default_factory=dict)
    meridians_dantian: dict[str, Any] = Field(default_factory=dict)
    martial_arts: list[MartialArtRecord] = Field(default_factory=list)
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

    @field_validator("core_stats")
    @classmethod
    def validate_core_stat_keys_and_values(cls, value: dict[str, int]) -> dict[str, int]:
        allowed = {"STR", "AGI", "STA", "DUR", "SENSE"}
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"unknown core stat keys: {sorted(unknown)}")
        for key, stat_value in value.items():
            if isinstance(stat_value, bool) or not isinstance(stat_value, int) or stat_value < 1:
                raise ValueError(f"{key} must be a positive integer")
        return value

    @field_validator("xp")
    @classmethod
    def validate_xp_values(cls, value: dict[str, int]) -> dict[str, int]:
        for key, xp_value in value.items():
            if isinstance(xp_value, bool) or not isinstance(xp_value, int) or xp_value < 0:
                raise ValueError(f"XP for {key} must be a non-negative integer")
        return value

    @field_validator("insights")
    @classmethod
    def validate_insight_areas(cls, value: dict[str, int]) -> dict[str, int]:
        allowed = {
            "internal_cultivation",
            "sword",
            "saber",
            "spear",
            "fist_palm",
            "finger_claw",
            "lightness_footwork",
            "external_body",
            "combat_practice",
            "martial_principles",
        }
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"unknown insight areas: {sorted(unknown)}")
        for area, progress in value.items():
            if isinstance(progress, bool) or not isinstance(progress, int) or not 1 <= progress <= 100:
                raise ValueError(f"insight progress for {area} must be from 1 to 100")
        return value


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
        martial_art_ids = [
            art.martial_art_id
            for character in ([self.player] if self.player is not None else []) + self.npcs
            for art in character.martial_arts
        ]
        technique_ids = [
            technique.technique_id
            for character in ([self.player] if self.player is not None else []) + self.npcs
            for art in character.martial_arts
            for technique in art.techniques
        ]

        for label, values in (
            ("character_id", character_ids),
            ("item_id", item_ids),
            ("event_id", event_ids),
            ("quest_id", quest_ids),
            ("martial_art_id", martial_art_ids),
            ("technique_id", technique_ids),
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
    "MartialArtRecord",
    "TechniqueRecord",
    "WeaponAffinityRecord",
    "QuestRecord",
    "RelationshipRecord",
    "SaveRecord",
]
