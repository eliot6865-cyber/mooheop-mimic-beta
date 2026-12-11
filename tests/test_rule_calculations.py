from decimal import Decimal

import pytest

from app.rules.calculations import (
    adjust_current_hp_for_max_change,
    apply_realm_advancement,
    calculate_critical_chance_percent,
    calculate_critical_damage,
    calculate_base_realm_hp_bonus,
    calculate_final_damage_after_defense,
    calculate_damage,
    calculate_default_mp_recovery,
    calculate_evasion_threshold,
    calculate_hit_threshold,
    calculate_manual_defense_bonus,
    calculate_max_hp,
    calculate_max_hp_for_cultivation,
    calculate_max_mp,
    calculate_hp_recovery_amount,
    calculate_substage_hp_bonus,
    calculate_mp_cost,
    calculate_mp_discount_percent,
    calculate_stat_xp_progress,
    calculate_status_recovery_chance_percent,
    is_evasion_success,
    is_hit,
    validate_d100_roll,
)


def test_d100_input_is_validated_without_generating_randomness() -> None:
    assert validate_d100_roll(100) == 100
    with pytest.raises(ValueError):
        validate_d100_roll(0)


def test_hit_threshold_uses_documented_modifiers_and_floor_clamps() -> None:
    assert calculate_hit_threshold(agi=50, sense=40, overall_mastery_stars=3,
        overall_mastered=False, technique_mastery_stars=2,
        technique_mastered=False) == 56
    assert is_hit(56, 56)
    assert not is_hit(55, 56)
    assert calculate_hit_threshold(999, 999, 10, True, 10, True) == 1


def test_evasion_threshold_and_roll_direction() -> None:
    threshold = calculate_evasion_threshold(agi=50, sense=40,
        movement_mastery_stars=2, movement_mastered=False)
    assert threshold == 66
    assert is_evasion_success(66, threshold)
    assert not is_evasion_success(65, threshold)


def test_critical_chance_is_capped_at_thirty_percent() -> None:
    assert calculate_critical_chance_percent(agi=50, sense=40) == 11
    assert calculate_critical_chance_percent(agi=999, sense=999) == 30


def test_damage_uses_multiplicative_bonuses_then_floors() -> None:
    result = calculate_damage(100, 2, False, 3, False, 1, False)
    assert result == 106


def test_mp_discount_cap_ceiling_and_zero_cost_exception() -> None:
    assert calculate_mp_discount_percent(10, True, [40]) == 50
    assert calculate_mp_cost(11, 2, False) == 11
    assert calculate_mp_cost(0, 10, True) == 0
    assert calculate_mp_cost(1, 10, True, [40]) == 1


def test_mp_recovery_defaults_and_no_combat_recovery() -> None:
    assert calculate_default_mp_recovery(101, "rest") == 5
    assert calculate_default_mp_recovery(101, "meditation") == 10
    assert calculate_default_mp_recovery(101, "combat") == 0


def test_hp_formula_and_permanent_delta_adjustment() -> None:
    assert calculate_max_hp(50, 20, 10, 5) == 235
    assert adjust_current_hp_for_max_change(60, 100, 120) == 80
    assert adjust_current_hp_for_max_change(110, 120, 100) == 90


def test_realm_advancement_increases_five_stats_without_touching_xp() -> None:
    stats = {"STR": 10, "AGI": 20, "STA": 30, "DUR": 40, "SENSE": 50}
    assert apply_realm_advancement(stats, substage_advancements=1,
        major_realm_advancements=1) == {
            "STR": 13, "AGI": 23, "STA": 33, "DUR": 43, "SENSE": 53,
        }
    assert stats["STR"] == 10


def test_stat_xp_carries_remainder_and_blocks_unapproved_overcap() -> None:
    assert calculate_stat_xp_progress(50, 75, 50) == (51, 25)
    with pytest.raises(ValueError, match="permanent enhancement"):
        calculate_stat_xp_progress(100, 90, 10)
    assert calculate_stat_xp_progress(100, 90, 10, allow_over_100=True) == (101, 0)


def test_manual_defense_uses_grade_and_separate_mastery_factors() -> None:
    result = calculate_manual_defense_bonus(100, "기본", 1, False, 1, False)
    assert result == Decimal("109.242")


def test_status_recovery_chance_increases_by_ten_points_to_eighty() -> None:
    assert calculate_status_recovery_chance_percent(0) == 30
    assert calculate_status_recovery_chance_percent(1) == 40
    assert calculate_status_recovery_chance_percent(99) == 80



def test_major_realm_hp_bonus_table():
    assert calculate_base_realm_hp_bonus("삼류") == 0
    assert calculate_base_realm_hp_bonus("생사경") == 230


def test_final_damage_respects_ten_percent_base_floor():
    assert calculate_final_damage_after_defense(100, 100, 200) == Decimal("10.0")
    assert calculate_final_damage_after_defense(100, 100, 25) == Decimal("75")


def test_critical_damage_uses_exact_one_point_five_multiplier():
    assert calculate_critical_damage(101) == Decimal("151.5")



def test_substage_hp_bonus_uses_only_the_current_major_realm():
    assert calculate_substage_hp_bonus("삼류", "극의") == 10
    assert calculate_substage_hp_bonus("일류", "완숙") == 8
    assert calculate_substage_hp_bonus("생사경", "극의") == 50
    assert calculate_max_hp_for_cultivation(50, "일류", "완숙") == 248


def test_max_mp_uses_meridian_dantian_and_cultivation_values():
    assert calculate_max_mp(10, 20, "절정", "극의") == 50 + 20 + 40 + 35 + 10
    assert calculate_max_mp(None, None, "절정", "초입", specific_meditation_max_mp=333) == 333
    with pytest.raises(ValueError, match="capacities are required"):
        calculate_max_mp(None, 20, "절정", "초입")


def test_hp_recovery_uses_rest_sleep_and_combat_rules():
    assert calculate_hp_recovery_amount(100, "rest") == 2
    assert calculate_hp_recovery_amount(100, "sleep") == 4
    assert calculate_hp_recovery_amount(100, "rest", duration_shijin=3) == 6
    assert calculate_hp_recovery_amount(100, "combat") == 0
    assert calculate_hp_recovery_amount(10, "rest") == 1



def test_hp_recovery_rounds_and_applies_minimum_per_shijin():
    assert calculate_hp_recovery_amount(75, "rest", duration_shijin=3) == 3
    assert calculate_hp_recovery_amount(75, "sleep", duration_shijin=3) == 6
    assert calculate_hp_recovery_amount(75, "rest", duration_shijin=0) == 0



@pytest.mark.parametrize("bad_value", [True, float("nan"), float("inf")])
def test_decimal_combat_helpers_reject_boolean_and_non_finite_values(bad_value):
    with pytest.raises(ValueError):
        calculate_critical_damage(bad_value)
    with pytest.raises(ValueError):
        calculate_final_damage_after_defense(bad_value, 100, 0)
    with pytest.raises(ValueError):
        calculate_final_damage_after_defense(100, 100, bad_value)
    with pytest.raises(ValueError):
        calculate_mp_discount_percent(1, False, [bad_value])



@pytest.mark.parametrize("threshold", [True, False])
def test_hit_threshold_rejects_boolean_values(threshold):
    with pytest.raises(ValueError, match="hit threshold"):
        is_hit(roll=50, threshold=threshold)


@pytest.mark.parametrize("threshold", [True, False])
def test_evasion_threshold_rejects_boolean_values(threshold):
    with pytest.raises(ValueError, match="evasion threshold"):
        is_evasion_success(roll=50, threshold=threshold)
