from decimal import Decimal

import pytest

from app.rules.combat import (
    CultivationPosition,
    CultivationRealm,
    CultivationSubstage,
    calculate_attack_damage,
    calculate_round_ap,
    calculate_total_manual_defense,
    resolve_damage_after_defense,
    spend_action_points,
    validate_technique_ap_cost,
    weapon_affinity_numeric_modifier,
)


def pos(realm, substage):
    return CultivationPosition(realm, substage)


def test_equal_cultivation_position_grants_two_ap_each():
    assert calculate_round_ap(
        pos(CultivationRealm.SAMRYU, CultivationSubstage.BEGINNER),
        pos(CultivationRealm.SAMRYU, CultivationSubstage.BEGINNER),
    ) == (2, 2)


def test_ap_uses_continuous_substage_rank_across_major_realms():
    first = pos(CultivationRealm.SAMRYU, CultivationSubstage.PEAK)
    second = pos(CultivationRealm.IRYU, CultivationSubstage.BEGINNER)
    assert calculate_round_ap(first, second) == (2, 3)


def test_ap_difference_counts_all_intervening_substages():
    lower = pos(CultivationRealm.SAMRYU, CultivationSubstage.BEGINNER)
    higher = pos(CultivationRealm.IRYU, CultivationSubstage.PEAK)
    assert calculate_round_ap(lower, higher) == (2, 7)


def test_higher_first_argument_receives_higher_ap():
    lower = pos(CultivationRealm.ILLYU, CultivationSubstage.MATURE)
    higher = pos(CultivationRealm.JEOLJEONG, CultivationSubstage.BEGINNER)
    assert calculate_round_ap(higher, lower) == (4, 2)


def test_attack_damage_uses_martial_art_and_technique_mastery():
    assert calculate_attack_damage(100, 2, False, 3, False, 1, False) == 106


def test_manual_defense_adds_base_dur_to_manual_defense_bonus():
    result = calculate_total_manual_defense(100, "기본", 1, False, 1, False)
    assert result == Decimal("209.242")


def test_final_damage_keeps_ten_percent_floor_after_defense():
    assert resolve_damage_after_defense(100, 100, 200) == Decimal("10.0")


def test_ap_spend_rejects_missing_or_insufficient_cost():
    assert spend_action_points(2, 1) == 1
    with pytest.raises(ValueError, match="not specified"):
        validate_technique_ap_cost(None)
    with pytest.raises(ValueError, match="insufficient AP"):
        spend_action_points(1, 2)


def test_weapon_affinity_numeric_effect_is_not_fabricated():
    with pytest.raises(NotImplementedError, match="not defined"):
        weapon_affinity_numeric_modifier("검", "검 적성")


def test_manual_defense_mastery_adds_twenty_five_percent_per_mastered_track():
    result = calculate_total_manual_defense(100, "기본", 1, True, 1, True)
    assert result == Decimal("269.354500")


def test_attack_pipeline_applies_critical_before_normal_defense():
    from app.rules.combat import resolve_attack

    result = resolve_attack(
        hit_roll=56,
        critical_roll=11,
        hit_threshold=56,
        attacker_agi=50,
        attacker_sense=40,
        base_damage=100,
        martial_realm_stars=2,
        martial_realm_mastered=False,
        overall_mastery_stars=3,
        overall_mastered=False,
        technique_mastery_stars=1,
        technique_mastered=False,
        target_defense=20,
    )
    assert result.hit is True
    assert result.critical is True
    assert result.calculated_attack_damage == Decimal("159.0")
    assert result.final_damage == Decimal("139.0")


def test_attack_pipeline_does_not_roll_critical_on_a_miss():
    from app.rules.combat import resolve_attack

    result = resolve_attack(
        hit_roll=55,
        critical_roll=None,
        hit_threshold=56,
        attacker_agi=50,
        attacker_sense=40,
        base_damage=100,
        martial_realm_stars=2,
        martial_realm_mastered=False,
        overall_mastery_stars=3,
        overall_mastered=False,
        technique_mastery_stars=1,
        technique_mastered=False,
        target_defense=20,
    )
    assert result.hit is False
    assert result.critical is False
    assert result.final_damage == Decimal("0")
