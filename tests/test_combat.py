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
    assert result == Decimal("269.354500")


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
