from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.domain.models import (
    CharacterRecord,
    EventRecord,
    GameState,
    ItemRecord,
    MartialArtRecord,
    TechniqueRecord,
    WeaponAffinityRecord,
    RelationshipRecord,
    QuestRecord,
    SaveRecord,
)


def test_item_keeps_owner_and_holder_as_separate_fields() -> None:
    item = ItemRecord(
        item_id="item-a",
        category="weapon",
        name="검",
        quantity=1,
        weight="미확인",
        owner_id="character-owner",
        holder_id="character-holder",
    )
    assert item.owner_id != item.holder_id


def test_game_state_rejects_duplicate_item_ids() -> None:
    first = ItemRecord(item_id="same", category="x", name="A", quantity=1, weight=None)
    second = ItemRecord(item_id="same", category="x", name="B", quantity=1, weight=None)
    with pytest.raises(ValidationError, match="duplicate item_id"):
        GameState(items=[first, second])


def test_game_state_rejects_duplicate_character_ids_across_player_and_npcs() -> None:
    player = CharacterRecord(character_id="char-1", name="주인공")
    npc = CharacterRecord(character_id="char-1", name="NPC")
    with pytest.raises(ValidationError, match="duplicate character_id"):
        GameState(player=player, npcs=[npc])


def test_event_and_relationship_preserve_canonical_links() -> None:
    event = EventRecord(event_id="event-1", occurred_at="900-01-01 자시", event_type="취득")
    relation = RelationshipRecord(
        subject_id="char-a",
        target_id="char-b",
        affection=75,
        cause_event_id=event.event_id,
    )
    state = GameState(
        player=CharacterRecord(character_id="char-a", name="甲"),
        npcs=[CharacterRecord(character_id="char-b", name="乙")],
        events=[event],
        relationships=[relation],
    )
    assert state.relationships[0].cause_event_id == state.events[0].event_id


def test_affection_obeys_the_documented_range() -> None:
    with pytest.raises(ValidationError):
        RelationshipRecord(subject_id="a", target_id="b", affection=101)


def test_save_record_rejects_datetime_that_disagrees_with_state_clock() -> None:
    with pytest.raises(ValidationError, match="must match the state world clock"):
        SaveRecord(
            save_id="save-clock-mismatch",
            save_version=1,
            created_at="2026-12-11T00:00:00Z",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="미검증",
            state=GameState(world_tick_shijin=1),
        )


def test_save_record_rejects_stale_world_state_clock_markers() -> None:
    with pytest.raises(ValidationError, match="last_known_shijin"):
        SaveRecord(
            save_id="save-stale-clock-marker",
            save_version=1,
            created_at="2026-12-11T00:00:00Z",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="미검증",
            state=GameState(world_state={"last_known_shijin": 1}),
        )


def test_save_record_keeps_unverified_state_explicit() -> None:
    save = SaveRecord(
        save_id="save-a",
        save_version=0,
        created_at="not-yet-generated",
        in_game_datetime="서기 900년 1월 1일 자시",
        rule_version="1.1",
        world_version="2.0",
        validation_result="미검증",
        state=GameState(),
    )
    assert save.validation_result == "미검증"


def test_models_reject_fields_not_in_the_canonical_contract() -> None:
    with pytest.raises(ValidationError):
        ItemRecord(
            item_id="item-a",
            category="weapon",
            name="검",
            quantity=1,
            weight=1,
            invented_damage_bonus=50,
        )


def test_martial_art_keeps_realm_and_overall_mastery_separate():
    art = MartialArtRecord(
        martial_art_id="art-1",
        name="기록된 무공",
        grade="고급",
        martial_realm_stars=4,
        overall_mastery_stars=7,
        overall_mastery_xp=35,
    )
    assert art.martial_realm_stars != art.overall_mastery_stars


def test_technique_missing_costs_remain_unknown_not_defaulted():
    technique = TechniqueRecord(
        technique_id="tech-1",
        name="미확정 공격 초식",
        kind="공격",
    )
    assert technique.ap_cost is None
    assert technique.mp_cost is None
    assert technique.base_damage is None


def test_martial_art_can_have_no_defense_technique():
    art = MartialArtRecord(
        martial_art_id="art-2",
        name="공격 위주 무공",
        techniques=[TechniqueRecord(
            technique_id="tech-2", name="공격 초식", kind="공격"
        )],
    )
    assert all(technique.kind != "방어" for technique in art.techniques)


def test_technique_mastery_is_bounded_to_one_through_ten_stars():
    with pytest.raises(ValidationError):
        TechniqueRecord(
            technique_id="tech-3", name="초식", kind="공격", mastery_stars=11
        )


def test_character_stores_weapon_affinity_by_weapon_type_and_grade():
    character = CharacterRecord(
        character_id="char-affinity",
        name="무기 적성 보유자",
        weapon_affinity=WeaponAffinityRecord(weapon_type="검", grade="천부적"),
    )
    assert character.weapon_affinity.weapon_type == "검"
    assert character.weapon_affinity.grade == "천부적"


def test_weapon_affinity_rejects_unknown_grade():
    with pytest.raises(ValidationError):
        WeaponAffinityRecord(weapon_type="검", grade="절세")


def test_game_state_rejects_duplicate_martial_art_and_technique_ids() -> None:
    first = CharacterRecord(
        character_id="char-a",
        name="甲",
        martial_arts=[
            MartialArtRecord(
                martial_art_id="art-shared",
                name="무공 A",
                techniques=[TechniqueRecord(technique_id="tech-shared", name="초식 A", kind="공격")],
            )
        ],
    )
    second = CharacterRecord(
        character_id="char-b",
        name="乙",
        martial_arts=[
            MartialArtRecord(
                martial_art_id="art-shared",
                name="무공 B",
                techniques=[TechniqueRecord(technique_id="tech-shared", name="초식 B", kind="공격")],
            )
        ],
    )
    with pytest.raises(ValidationError, match="duplicate martial_art_id"):
        GameState(npcs=[first, second])


def test_character_rejects_unknown_core_stat_names_and_negative_resources() -> None:
    with pytest.raises(ValidationError, match="unknown core stat keys"):
        CharacterRecord(character_id="char-a", name="甲", core_stats={"FLEX": 10})
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-b", name="乙", hp=-1)
    with pytest.raises(ValidationError):
        ItemRecord(item_id="item-negative", category="x", name="검", quantity=-1, weight=1)


def test_character_current_hp_and_mp_cannot_exceed_recorded_maxima() -> None:
    character = CharacterRecord(
        character_id="char-resources",
        name="자원 검증",
        hp=80,
        max_hp=100,
        mp=40,
        max_mp=50,
    )
    assert character.hp == 80
    assert character.max_hp == 100
    assert character.mp == 40
    assert character.max_mp == 50

    with pytest.raises(ValidationError, match="current HP cannot exceed"):
        CharacterRecord(
            character_id="char-over-hp", name="HP 초과", hp=101, max_hp=100,
        )
    with pytest.raises(ValidationError, match="current MP cannot exceed"):
        CharacterRecord(
            character_id="char-over-mp", name="MP 초과", mp=51, max_mp=50,
        )
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-zero-max", name="최대치 0", max_hp=0)


def test_character_accepts_only_non_negative_xp_values() -> None:
    with pytest.raises(ValidationError, match="XP for STR"):
        CharacterRecord(character_id="char-xp", name="甲", xp={"STR": -1})



def test_game_state_rejects_duplicate_technique_ids_across_martial_arts() -> None:
    character = CharacterRecord(
        character_id="char-techniques",
        name="甲",
        martial_arts=[
            MartialArtRecord(
                martial_art_id="art-a",
                name="무공 A",
                techniques=[TechniqueRecord(technique_id="same-tech", name="초식 A", kind="공격")],
            ),
            MartialArtRecord(
                martial_art_id="art-b",
                name="무공 B",
                techniques=[TechniqueRecord(technique_id="same-tech", name="초식 B", kind="방어")],
            ),
        ],
    )
    with pytest.raises(ValidationError, match="duplicate technique_id"):
        GameState(player=character)



def test_canonical_integer_fields_reject_boolean_values() -> None:
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-bool", name="甲", core_stats={"STR": True})
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-bool-hp", name="乙", hp=True)
    with pytest.raises(ValidationError):
        ItemRecord(item_id="item-bool", category="x", name="검", quantity=True, weight=1)



def test_character_rejects_noncanonical_talent_grade() -> None:
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-talent", name="甲", talent="초인")



def test_character_tracks_ten_independent_insight_areas() -> None:
    character = CharacterRecord(
        character_id="char-insight",
        name="甲",
        insights={"internal_cultivation": 20, "sword": 45, "martial_principles": 70},
    )
    assert character.insights["internal_cultivation"] == 20
    assert character.insights["sword"] == 45
    assert character.insights["martial_principles"] == 70


def test_character_rejects_unknown_or_out_of_range_insight_progress() -> None:
    with pytest.raises(ValidationError, match="unknown insight areas"):
        CharacterRecord(character_id="char-insight-unknown", name="甲", insights={"alchemy": 20})
    with pytest.raises(ValidationError, match="from 1 to 100"):
        CharacterRecord(character_id="char-insight-range", name="乙", insights={"sword": 101})



def test_character_rejects_partial_core_stat_sheet():
    with pytest.raises(ValidationError, match="core stats must be complete"):
        CharacterRecord(
            character_id="char-partial",
            name="불완전한 능력치",
            core_stats={"STR": 20, "AGI": 30},
        )


def test_weapon_affinity_d100_roll_must_match_grade():
    with pytest.raises(ValidationError, match="does not match"):
        WeaponAffinityRecord(weapon_type="검", grade="천부적", roll=75)
    valid = WeaponAffinityRecord(weapon_type="검", grade="천부적", roll=91)
    assert valid.roll == 91


def test_character_rejects_unknown_cultivation_realm_and_substage():
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-realm", name="甲", realm="초인")
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="char-stage", name="乙", realm_stage="경지돌파")



def test_rule_numeric_fields_reject_boolean_values():
    with pytest.raises(ValidationError):
        TechniqueRecord(
            technique_id="tech-bool",
            name="잘못된 초식",
            kind="공격",
            ap_cost=True,
        )
    with pytest.raises(ValidationError):
        MartialArtRecord(
            martial_art_id="art-bool",
            name="잘못된 무공",
            overall_mastery_xp=True,
        )
    with pytest.raises(ValidationError):
        WeaponAffinityRecord(weapon_type="검", grade="둔함", roll=True)



def test_item_acquisition_event_must_exist_in_same_game_state():
    item = ItemRecord(
        item_id="item-event-link",
        category="weapon",
        name="검",
        quantity=1,
        weight=1,
        acquisition_event_id="missing-event",
    )
    with pytest.raises(ValidationError, match="unknown acquisition event"):
        GameState(items=[item])


def test_relationship_cause_event_must_exist_in_same_game_state():
    relation = RelationshipRecord(
        subject_id="char-a",
        target_id="char-b",
        cause_event_id="missing-event",
    )
    with pytest.raises(ValidationError, match="unknown cause event"):
        GameState(
            player=CharacterRecord(character_id="char-a", name="甲"),
            npcs=[CharacterRecord(character_id="char-b", name="乙")],
            relationships=[relation],
        )


def test_relationship_requires_both_participants_to_exist_in_game_state():
    relation = RelationshipRecord(subject_id="char-a", target_id="missing-char")
    with pytest.raises(ValidationError, match="unknown character"):
        GameState(
            player=CharacterRecord(character_id="char-a", name="甲"),
            relationships=[relation],
        )

def test_remaining_integer_model_fields_reject_boolean_values():
    with pytest.raises(ValidationError):
        TechniqueRecord(
            technique_id="tech-hit-bool",
            name="잘못된 명중 보정",
            kind="공격",
            hit_modifier=True,
        )
    with pytest.raises(ValidationError):
        SaveRecord(
            save_id="save-bool",
            save_version=True,
            created_at="not-yet-generated",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="미검증",
            state=GameState(),
        )



def test_item_record_rejects_zero_quantity():
    with pytest.raises(ValidationError):
        ItemRecord(
            item_id="item-zero",
            category="weapon",
            name="수량이 0인 검",
            quantity=0,
            weight=None,
        )



def test_save_validation_success_requires_complete_validator_evidence():
    with pytest.raises(ValidationError, match="validator result requires metadata"):
        SaveRecord(
            save_id="save-unsubstantiated-pass",
            save_version=1,
            created_at="2026-12-11T00:00:00Z",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="검증 통과",
            state=GameState(),
        )

    validated = SaveRecord(
        save_id="save-validated",
        save_version=1,
        created_at="2026-12-11T00:00:00Z",
        in_game_datetime="서기 900년 1월 1일 자시",
        rule_version="1.1",
        world_version="2.0",
        rules_hash="sha256:example",
        validator_version="validator-1",
        validation_execution_id="validation-run-1",
        last_validated_at="2026-12-11T00:01:00Z",
        validation_result="검증 통과",
        state=GameState(),
    )
    assert validated.validation_result == "검증 통과"


def test_save_rollback_status_requires_a_rollback_reference():
    with pytest.raises(ValidationError, match="requires rollback_save_id"):
        SaveRecord(
            save_id="save-rollback",
            save_version=2,
            created_at="2026-12-11T00:00:00Z",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="롤백 완료",
            state=GameState(),
        )


def test_save_record_rejects_unknown_status_and_blank_required_metadata():
    with pytest.raises(ValidationError):
        SaveRecord(
            save_id="save-unknown-status",
            save_version=1,
            created_at="2026-12-11T00:00:00Z",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="성공",
            state=GameState(),
        )
    with pytest.raises(ValidationError):
        SaveRecord(
            save_id="save-blank-time",
            save_version=1,
            created_at="",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="미검증",
            state=GameState(),
        )



@pytest.mark.parametrize("bad_boolean", [0, 1, "false", "true"])
def test_martial_mastery_flags_reject_coercible_non_boolean_values(bad_boolean):
    with pytest.raises(ValidationError):
        TechniqueRecord(
            technique_id="tech-strict-bool",
            name="엄격한 숙련 상태",
            kind="공격",
            mastered=bad_boolean,
        )
    with pytest.raises(ValidationError):
        MartialArtRecord(
            martial_art_id="art-strict-bool",
            name="엄격한 통달 상태",
            overall_mastered=bad_boolean,
        )



@pytest.mark.parametrize("bad_weight", [True, False, -0.1, float("nan"), float("inf"), " "])
def test_item_rejects_invalid_numeric_weight_values(bad_weight):
    with pytest.raises(ValidationError):
        ItemRecord(
            item_id="item-bad-weight",
            category="잡화",
            name="무게 오류 물품",
            quantity=1,
            weight=bad_weight,
        )


def test_item_allows_unknown_or_zero_weight_values():
    unknown = ItemRecord(
        item_id="item-unknown-weight",
        category="잡화",
        name="무게 미확인 물품",
        quantity=1,
        weight="미확인",
    )
    zero = ItemRecord(
        item_id="item-zero-weight",
        category="잡화",
        name="무게 0 물품",
        quantity=1,
        weight=0,
    )
    assert unknown.weight == "미확인"
    assert zero.weight == 0



def test_game_state_rejects_owned_item_without_acquisition_event():
    item = ItemRecord(
        item_id="item-owner-no-event",
        category="무기",
        name="출처 없는 소유 검",
        quantity=1,
        weight=1,
        owner_id="player-1",
    )
    with pytest.raises(ValidationError, match="requires an acquisition event"):
        GameState(items=[item])



def test_optional_item_and_relationship_ids_reject_blank_values():
    with pytest.raises(ValidationError):
        ItemRecord(
            item_id="item-blank-owner",
            category="잡화",
            name="소유자 공백",
            quantity=1,
            weight=1,
            owner_id=" ",
        )
    with pytest.raises(ValidationError):
        RelationshipRecord(subject_id="a", target_id="b", cause_event_id=" ")


def test_event_quest_and_martial_compatibility_id_lists_reject_blank_values():
    with pytest.raises(ValidationError):
        EventRecord(
            event_id="event-blank-entity",
            occurred_at="시각",
            event_type="기록",
            related_entities=[" "],
        )
    with pytest.raises(ValidationError):
        QuestRecord(quest_id="quest-blank-entity", related_entities=[" "])
    with pytest.raises(ValidationError):
        MartialArtRecord(
            martial_art_id="art-blank-compatibility",
            name="호환 무공",
            compatible_weapons=[" "],
        )



@pytest.mark.parametrize("grade", ["F", "E", "D", "C", "B", "A", "S", "SS"])
def test_quest_accepts_canonical_difficulty_grades(grade):
    quest = QuestRecord(quest_id=f"quest-{grade}", grade=grade)
    assert quest.grade == grade


def test_quest_rejects_grade_outside_f_to_ss_scale():
    with pytest.raises(ValidationError):
        QuestRecord(quest_id="quest-invalid-grade", grade="SSS")



@pytest.mark.parametrize("grade", ["F", "E", "D", "C", "B", "A", "S", "SS"])
def test_event_accepts_approved_scale_grades_without_automatic_effects(grade):
    event = EventRecord(
        event_id=f"event-grade-{grade}",
        grade=grade,
        occurred_at="시각",
        event_type="기록",
    )
    assert event.grade == grade


def test_event_rejects_grade_outside_approved_scale():
    with pytest.raises(ValidationError):
        EventRecord(
            event_id="event-grade-invalid",
            grade="SSS",
            occurred_at="시각",
            event_type="기록",
        )



def test_item_numeric_weight_remains_decimal_after_json_round_trip():
    item = ItemRecord(
        item_id="item-decimal-weight",
        category="잡화",
        name="정밀 무게 물품",
        quantity=1,
        weight=Decimal("1.25"),
    )
    restored = ItemRecord.model_validate_json(item.model_dump_json())
    assert isinstance(restored.weight, Decimal)
    assert restored.weight == Decimal("1.25")



@pytest.mark.parametrize(
    ("reference_field", "error"),
    [
        ("parent_save_id", "own parent"),
        ("rollback_save_id", "roll back to itself"),
    ],
)
def test_save_record_rejects_self_referential_save_ids(reference_field, error):
    with pytest.raises(ValidationError, match=error):
        SaveRecord(
            save_id="save-self",
            save_version=1,
            created_at="2026-12-11T00:00:00Z",
            in_game_datetime="서기 900년 1월 1일 자시",
            rule_version="1.1",
            world_version="2.0",
            validation_result="미검증",
            state=GameState(),
            **{reference_field: "save-self"},
        )


def test_family_lifecycle_records_validate_members_and_event_provenance():
    from app.domain.life_models import FamilyRecord, MarriageRecord, ParentChildRecord, SuccessionRecord
    people = [
        CharacterRecord(character_id="parent-a", name="부"),
        CharacterRecord(character_id="parent-b", name="모"),
        CharacterRecord(character_id="child", name="자"),
    ]
    events = [
        EventRecord(
            event_id="marriage-event", occurred_at="시각", event_type="혼인",
            related_entities=["parent-a", "parent-b"],
        ),
        EventRecord(
            event_id="birth-event", occurred_at="시각", event_type="출생",
            related_entities=["parent-a", "parent-b", "child"],
        ),
        EventRecord(
            event_id="succession-event", occurred_at="시각", event_type="가주 승계",
            related_entities=["parent-a", "child"],
        ),
    ]
    family = FamilyRecord(
        family_id="family-a", name="이씨 가문",
        member_ids=["parent-a", "parent-b", "child"],
        founder_id="parent-a", head_id="child", established_at_shijin=0,
        marriages=[MarriageRecord(marriage_id="marriage-a", partner_ids=["parent-a", "parent-b"], married_at_shijin=0, event_id="marriage-event")],
        parent_child=[ParentChildRecord(relation_id="lineage-a", parent_ids=["parent-a", "parent-b"], child_id="child", born_at_shijin=0, event_id="birth-event")],
        succession_history=[SuccessionRecord(succession_id="succession-a", predecessor_id="parent-a", successor_id="child", occurred_at_shijin=0, event_id="succession-event")],
    )
    state = GameState(player=people[0], npcs=people[1:], events=events, families=[family])
    assert state.families[0].parent_child[0].child_id == "child"


def test_family_rejects_invalid_members_and_marriage():
    from app.domain.life_models import FamilyRecord, MarriageRecord
    with pytest.raises(ValidationError, match="family founder"):
        FamilyRecord(family_id="family-a", name="가문", member_ids=["member-a"], founder_id="missing", established_at_shijin=0)
    with pytest.raises(ValidationError, match="distinct"):
        MarriageRecord(marriage_id="marriage-a", partner_ids=["same", "same"], married_at_shijin=0, event_id="event-a")


def test_game_state_rejects_family_references_without_known_characters_or_events():
    from app.domain.life_models import FamilyRecord, MarriageRecord
    family = FamilyRecord(
        family_id="family-a", name="가문", member_ids=["player"],
        founder_id="player", established_at_shijin=0,
        marriages=[MarriageRecord(marriage_id="marriage-a", partner_ids=["player", "missing"], married_at_shijin=0, event_id="missing-event")],
    )
    with pytest.raises(ValidationError, match="non-member"):
        GameState(player=CharacterRecord(character_id="player", name="주인공"), families=[family])


@pytest.mark.parametrize(
    "conditions",
    [
        [
            {"condition_id": "poison", "name": "독"},
            {"condition_id": "poison", "name": "다른 독"},
        ],
        [{"condition_id": "", "name": "빈 ID"}],
        [{"condition_id": "poison", "name": "독", "failed_recovery_attempts": True}],
        [{"condition_id": "poison", "name": "독", "failed_recovery_attempts": -1}],
    ],
)
def test_character_rejects_invalid_structured_status_condition_identity(conditions):
    with pytest.raises(ValidationError):
        CharacterRecord(character_id="status-invalid", name="상태 이상 검증", status_conditions=conditions)


def test_character_allows_distinct_structured_status_conditions_and_legacy_unstructured_entries():
    record = CharacterRecord(character_id="status-valid", name="상태 이상 검증", status_conditions=[
        {"condition_id": "poison", "name": "독", "failed_recovery_attempts": 1},
        {"condition_id": "injury-fever", "name": "발열"},
        "legacy annotation",
    ])
    assert len(record.status_conditions) == 3



def test_domain_package_exports_all_npc_goal_and_information_ledger_records():
    from app.domain import (
        InformationTransmissionPlanRecord,
        InformationTransmissionRecord,
        NpcGoalRecord,
    )
    from app.domain.npc_models import __all__

    assert all(cls.__name__ in __all__ for cls in (
        InformationTransmissionPlanRecord,
        InformationTransmissionRecord,
        NpcGoalRecord,
    ))


def test_structured_injury_records_validate_canonical_severity_and_evidence():
    from app.domain import InjuryRecord

    injury = InjuryRecord(
        injury_id="injury-arm-1",
        name="오른팔 골절",
        severity="중증",
        body_part="오른팔",
        effects={"description": "팔 사용에 지장"},
        treatment_conditions=["정골 치료"],
        incapacitated=False,
        occurred_at_shijin=12,
    )
    character = CharacterRecord(
        character_id="injured-character",
        name="부상자",
        injuries=[injury.model_dump()],
    )
    assert character.injuries[0]["severity"] == "중증"


def test_character_rejects_duplicate_structured_injury_ids():
    injury = {
        "injury_id": "same-injury",
        "name": "상처",
        "severity": "경미",
    }
    with pytest.raises(ValidationError, match="unique"):
        CharacterRecord(
            character_id="duplicate-injury",
            name="부상자",
            injuries=[injury, {**injury, "name": "다른 상처"}],
        )


def test_status_condition_requires_explicit_unit_for_numeric_duration():
    with pytest.raises(ValidationError, match="numeric status duration"):
        CharacterRecord(
            character_id="duration-invalid",
            name="상태 검증",
            status_conditions=[{
                "condition_id": "poison",
                "name": "독",
                "remaining_duration": 3,
            }],
        )


def test_timed_status_condition_preserves_explicit_effects_and_treatment():
    from app.domain import StatusConditionRecord

    condition = StatusConditionRecord(
        condition_id="poison",
        name="독",
        severity="중상",
        duration_unit="전투 라운드",
        remaining_duration=3,
        effects={"mp_per_round": -2},
        treatment_conditions=["해독약", "해독 시술"],
    )
    character = CharacterRecord(
        character_id="poisoned-character",
        name="중독자",
        status_conditions=[condition.model_dump()],
    )
    assert character.status_conditions[0]["remaining_duration"] == 3
    assert character.status_conditions[0]["effects"]["mp_per_round"] == -2


def test_status_condition_rejects_unknown_timed_duration_and_blank_treatment():
    from app.domain import StatusConditionRecord

    with pytest.raises(ValidationError):
        StatusConditionRecord(
            condition_id="poison",
            name="독",
            duration_unit="미정",
            remaining_duration=2,
        )
    with pytest.raises(ValidationError):
        StatusConditionRecord(
            condition_id="poison",
            name="독",
            treatment_conditions=[""],
        )


def test_timed_status_condition_requires_canonical_identity():
    with pytest.raises(ValidationError):
        CharacterRecord(
            character_id="timed-no-id",
            name="상태 검증",
            status_conditions=[{
                "name": "지속 상태",
                "duration_unit": "시진",
                "remaining_duration": 2,
            }],
        )
