import pytest
from pydantic import ValidationError

from app.domain.models import CharacterRecord, MartialArtRecord, TechniqueRecord
from app.rules.calculations import (
    calculate_stat_xp_progress,
    calculate_independent_xp_progress,
)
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


def character(*, strength=99, strength_xp=75):
    return CharacterRecord(
        character_id="player-1",
        name="주인공",
        core_stats={
            "STR": strength,
            "AGI": 50,
            "STA": 50,
            "DUR": 50,
            "SENSE": 50,
        },
        xp={"STR": strength_xp},
    )


def test_core_stat_xp_increases_stat_and_carries_remainder_atomically():
    original = character(strength=50, strength_xp=75)
    updated = apply_core_stat_xp(
        original,
        stat_name="STR",
        gained_xp=50,
    )
    assert updated.core_stats["STR"] == 51
    assert updated.xp["STR"] == 25
    assert original.core_stats["STR"] == 50
    assert original.xp["STR"] == 75


def test_sta_xp_updates_recorded_max_hp_and_current_hp_by_the_canonical_delta():
    original = CharacterRecord(
        character_id="sta-growth",
        name="체력 성장",
        hp=60,
        max_hp=120,
        core_stats={
            "STR": 50,
            "AGI": 50,
            "STA": 50,
            "DUR": 50,
            "SENSE": 50,
        },
        xp={"STA": 75},
    )
    updated = apply_core_stat_xp(
        original, stat_name="STA", gained_xp=25,
    )
    assert updated.core_stats["STA"] == 51
    assert updated.max_hp == 122
    assert updated.hp == 62
    assert original.max_hp == 120
    assert original.hp == 60


def test_core_stat_xp_blocks_over_100_without_verified_permanent_enhancement():
    with pytest.raises(ValueError, match="permanent enhancement"):
        apply_core_stat_xp(
            character(strength=100, strength_xp=75),
            stat_name="STR",
            gained_xp=50,
        )


def test_core_stat_xp_allows_over_100_only_with_explicit_confirmation():
    updated = apply_core_stat_xp(
        character(strength=100, strength_xp=75),
        stat_name="STR",
        gained_xp=50,
        permanent_enhancement_confirmed=True,
    )
    assert updated.core_stats["STR"] == 101
    assert updated.xp["STR"] == 25


def test_core_stat_xp_rejects_unknown_stat_and_incomplete_character():
    with pytest.raises(ValueError, match="unknown core stat"):
        apply_core_stat_xp(character(), stat_name="FLEX", gained_xp=10)
    incomplete = CharacterRecord(character_id="npc-1", name="불완전 NPC")
    with pytest.raises(ValueError, match="complete five-stat"):
        apply_core_stat_xp(incomplete, stat_name="STR", gained_xp=10)


def test_core_stat_xp_rejects_invalid_saved_xp_remainder():
    with pytest.raises(ValidationError, match="0 to 99"):
        CharacterRecord(
            character_id="player-bad-xp",
            name="잘못된 XP",
            core_stats={
                "STR": 50,
                "AGI": 50,
                "STA": 50,
                "DUR": 50,
                "SENSE": 50,
            },
            xp={"STR": 100},
        )



def martial_character():
    return CharacterRecord(
        character_id="player-martial",
        name="무공 수련자",
        martial_arts=[
            MartialArtRecord(
                martial_art_id="art-1",
                name="검법",
                overall_mastery_stars=3,
                overall_mastery_xp=75,
                overall_mastered=False,
                techniques=[
                    TechniqueRecord(
                        technique_id="tech-1",
                        name="기본 초식",
                        kind="공격",
                        mastery_stars=1,
                        mastery_xp=80,
                        mastered=False,
                    )
                ],
            )
        ],
    )


def test_overall_martial_mastery_xp_advances_stars_and_carries_remainder():
    original = martial_character()
    updated = apply_martial_art_mastery_xp(
        original,
        martial_art_id="art-1",
        gained_xp=50,
    )
    art = updated.martial_arts[0]
    assert art.overall_mastery_stars == 4
    assert art.overall_mastery_xp == 25
    assert art.overall_mastered is False
    assert original.martial_arts[0].overall_mastery_stars == 3


def test_technique_mastery_xp_is_independent_from_overall_mastery():
    updated = apply_martial_art_mastery_xp(
        martial_character(),
        martial_art_id="art-1",
        technique_id="tech-1",
        gained_xp=25,
    )
    art = updated.martial_arts[0]
    assert art.overall_mastery_stars == 3
    assert art.techniques[0].mastery_stars == 2
    assert art.techniques[0].mastery_xp == 5
    assert art.techniques[0].mastered is False


def test_ten_star_mastery_blocks_undefined_deepening_track():
    character = CharacterRecord(
        character_id="player-cap",
        name="십성 수련자",
        martial_arts=[
            MartialArtRecord(
                martial_art_id="art-cap",
                name="완성된 무공",
                overall_mastery_stars=10,
                overall_mastery_xp=90,
            )
        ],
    )
    with pytest.raises(ValueError, match="deepening data is not defined"):
        apply_martial_art_mastery_xp(
            character,
            martial_art_id="art-cap",
            gained_xp=20,
        )



def test_stat_xp_progress_rejects_zero_permanent_stat():
    with pytest.raises(ValueError, match="positive integer"):
        calculate_stat_xp_progress(0, 0, 0)



def test_calculated_max_hp_is_persisted_and_applies_permanent_delta():
    original = CharacterRecord(
        character_id="calculated-hp",
        name="최대 HP 계산",
        realm="삼류",
        realm_stage="초입",
        hp=50,
        max_hp=100,
        core_stats={
            "STR": 20,
            "AGI": 20,
            "STA": 20,
            "DUR": 20,
            "SENSE": 20,
        },
    )
    updated = apply_calculated_max_hp(
        original, constitution_bonus=0, permanent_hp_bonus=0,
    )
    assert updated.max_hp == 140
    assert updated.hp == 90
    assert original.max_hp == 100
    assert original.hp == 50


def test_calculated_max_mp_is_persisted_from_explicit_capacities_or_method_override():
    original = CharacterRecord(
        character_id="calculated-mp",
        name="최대 MP 계산",
        realm="이류",
        realm_stage="완숙",
        mp=20,
    )
    calculated = apply_calculated_max_mp(
        original, meridian_capacity=10, dantian_capacity=15,
    )
    assert calculated.max_mp == 115
    method_override = apply_calculated_max_mp(
        original, meridian_capacity=None, dantian_capacity=None,
        specific_meditation_max_mp=180,
    )
    assert method_override.max_mp == 180
    assert original.max_mp is None


def test_permanent_max_hp_increase_applies_same_delta_to_current_hp():
    original = CharacterRecord(
        character_id="hp-increase",
        name="최대 HP 증가",
        hp=50,
    )
    updated = apply_permanent_max_hp_change(
        original,
        old_max_hp=100,
        new_max_hp=120,
    )
    assert updated.hp == 70
    assert updated.max_hp == 120
    assert original.hp == 50


def test_permanent_max_hp_reduction_applies_delta_and_caps_at_new_maximum():
    original = CharacterRecord(
        character_id="hp-decrease",
        name="최대 HP 감소",
        hp=100,
    )
    updated = apply_permanent_max_hp_change(
        original,
        old_max_hp=120,
        new_max_hp=80,
    )
    assert updated.hp == 60
    assert updated.max_hp == 80


def test_permanent_max_hp_change_rejects_unknown_or_inconsistent_current_hp():
    with pytest.raises(ValueError, match="must be known"):
        apply_permanent_max_hp_change(
            CharacterRecord(character_id="hp-unknown", name="미확정 HP"),
            old_max_hp=100,
            new_max_hp=120,
        )
    with pytest.raises(ValueError, match="old maximum HP must match"):
        apply_permanent_max_hp_change(
            CharacterRecord(character_id="hp-stale-max", name="오래된 최대 HP", hp=80, max_hp=90),
            old_max_hp=100,
            new_max_hp=120,
        )
    with pytest.raises(ValueError, match="cannot exceed old maximum"):
        apply_permanent_max_hp_change(
            CharacterRecord(character_id="hp-invalid", name="잘못된 HP", hp=110),
            old_max_hp=100,
            new_max_hp=120,
        )


def test_hp_recovery_updates_character_and_preserves_injury_records():
    original = CharacterRecord(
        character_id="hp-rest",
        name="휴식 회복",
        hp=40,
        injuries=[{"severity": "중상"}],
    )
    updated = apply_hp_recovery(
        original,
        max_hp=100,
        activity="rest",
        duration_shijin=3,
    )
    assert updated.hp == 46
    assert updated.max_hp == 100
    assert updated.injuries == original.injuries
    assert original.hp == 40


def test_hp_recovery_caps_at_maximum_and_rejects_unknown_current_hp():
    character = CharacterRecord(
        character_id="hp-cap",
        name="최대치 회복",
        hp=98,
    )
    assert apply_hp_recovery(
        character,
        max_hp=100,
        activity="sleep",
        duration_shijin=2,
    ).hp == 100
    with pytest.raises(ValueError, match="must be known"):
        apply_hp_recovery(
            CharacterRecord(character_id="hp-unknown-recovery", name="미확정 HP"),
            max_hp=100,
            activity="rest",
        )



def test_mp_recovery_applies_default_per_shijin_rates():
    character = CharacterRecord(
        character_id="mp-rest",
        name="내공 회복",
        mp=20,
    )
    rested = apply_mp_recovery(
        character,
        max_mp=100,
        activity="rest",
        duration_shijin=3,
    )
    meditated = apply_mp_recovery(
        character,
        max_mp=100,
        activity="meditation",
        duration_shijin=3,
    )
    assert rested.mp == 35
    assert rested.max_mp == 100
    assert meditated.mp == 50
    assert meditated.max_mp == 100
    assert character.mp == 20


def test_mp_recovery_has_no_combat_regeneration_and_caps_at_maximum():
    character = CharacterRecord(
        character_id="mp-cap",
        name="내공 최대치",
        mp=98,
    )
    assert apply_mp_recovery(
        character,
        max_mp=100,
        activity="meditation",
        duration_shijin=3,
    ).mp == 100
    assert apply_mp_recovery(
        character,
        max_mp=100,
        activity="combat",
        duration_shijin=3,
    ).mp == 98


def test_mp_recovery_rejects_unknown_or_over_maximum_current_mp():
    with pytest.raises(ValueError, match="must be known"):
        apply_mp_recovery(
            CharacterRecord(character_id="mp-unknown", name="미확정 MP"),
            max_mp=100,
            activity="rest",
        )
    with pytest.raises(ValueError, match="cannot exceed maximum"):
        apply_mp_recovery(
            CharacterRecord(character_id="mp-invalid", name="잘못된 MP", mp=101),
            max_mp=100,
            activity="rest",
        )



def cultivated_character(*, realm="삼류", stage="초입", hp=50):
    return CharacterRecord(
        character_id="cultivation-player",
        name="경지 수련자",
        realm=realm,
        realm_stage=stage,
        hp=hp,
        core_stats={
            "STR": 20,
            "AGI": 21,
            "STA": 12,
            "DUR": 23,
            "SENSE": 24,
        },
    )


def test_substage_advancement_applies_one_to_all_stats_and_hp_max_delta():
    original = cultivated_character()
    advanced = advance_cultivation_substage(
        original,
        advancement_confirmed=True,
        constitution_bonus=0,
        permanent_hp_bonus=0,
    )
    assert advanced.realm_stage == "완숙"
    assert advanced.core_stats == {
        "STR": 21,
        "AGI": 22,
        "STA": 13,
        "DUR": 24,
        "SENSE": 25,
    }
    # STA +1 and the 삼류 초입→완숙 HP substage bonus are both reflected.
    assert advanced.hp == 57
    assert original.realm_stage == "초입"
    assert original.hp == 50
    assert original.xp == advanced.xp


def test_unconfirmed_substage_advancement_leaves_character_unchanged():
    original = cultivated_character()
    unchanged = advance_cultivation_substage(
        original,
        advancement_confirmed=False,
        constitution_bonus=0,
        permanent_hp_bonus=0,
    )
    assert unchanged.model_dump() == original.model_dump()


def test_substage_cannot_advance_past_peak_without_major_breakthrough():
    with pytest.raises(ValueError, match="major-realm breakthrough"):
        advance_cultivation_substage(
            cultivated_character(stage="극의"),
            advancement_confirmed=True,
            constitution_bonus=0,
            permanent_hp_bonus=0,
        )


def test_major_realm_breakthrough_updates_realm_stats_and_current_hp():
    original = cultivated_character(stage="극의")
    advanced = resolve_character_realm_breakthrough(
        original,
        breakthrough_basis_confirmed=True,
        succeeded=True,
        constitution_bonus=0,
        permanent_hp_bonus=0,
    )
    assert advanced.realm == "이류"
    assert advanced.realm_stage == "초입"
    assert advanced.core_stats == {
        "STR": 22,
        "AGI": 23,
        "STA": 14,
        "DUR": 25,
        "SENSE": 26,
    }
    assert advanced.hp == 64
    assert original.realm == "삼류"
    assert original.hp == 50


def test_failed_major_realm_breakthrough_preserves_character_state():
    original = cultivated_character(stage="극의")
    unchanged = resolve_character_realm_breakthrough(
        original,
        breakthrough_basis_confirmed=True,
        succeeded=False,
        constitution_bonus=0,
        permanent_hp_bonus=0,
    )
    assert unchanged.model_dump() == original.model_dump()



def test_independent_attribute_xp_advances_each_hundred_and_carries_remainder():
    assert calculate_independent_xp_progress(12, 75, 50) == (13, 25)
    assert calculate_independent_xp_progress(12, 0, 250) == (14, 50)


def test_independent_attribute_xp_rejects_invalid_values():
    with pytest.raises(ValueError, match="current_xp"):
        calculate_independent_xp_progress(12, 100, 0)
    with pytest.raises(ValueError):
        calculate_independent_xp_progress(12, 0, True)


def test_mp_recovery_uses_explicit_verified_method_rate_instead_of_default():
    character = CharacterRecord(
        character_id="mp-special-method", name="특수 심법 수련자", mp=20,
    )
    updated = apply_mp_recovery(
        character, max_mp=100, activity="meditation", duration_shijin=3,
        verified_method_recovery_per_shijin=7,
    )
    assert updated.mp == 41
    assert character.mp == 20


@pytest.mark.parametrize("rate", [True, -1, 1.5])
def test_mp_recovery_rejects_invalid_method_specific_rate(rate):
    with pytest.raises(ValueError, match="non-negative integer"):
        apply_mp_recovery(
            CharacterRecord(character_id="mp-invalid-method", name="잘못된 심법", mp=10),
            max_mp=100, activity="meditation",
            verified_method_recovery_per_shijin=rate,
        )


def test_mp_recovery_does_not_allow_method_override_during_combat():
    with pytest.raises(ValueError, match="no combat regeneration"):
        apply_mp_recovery(
            CharacterRecord(character_id="mp-combat-override", name="전투 중", mp=10),
            max_mp=100, activity="combat",
            verified_method_recovery_per_shijin=10,
        )
