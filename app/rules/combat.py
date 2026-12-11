"""Combat helpers constrained by GAME_RULEBOOK.md.

Missing technique costs/effects and unquantified weapon-affinity effects are
rejected or left as descriptive data; no values are synthesized here.
"""

from dataclasses import dataclass
from enum import Enum

from app.rules.calculations import (
    calculate_critical_chance_percent,
    calculate_critical_damage,
    calculate_damage,
    calculate_evasion_threshold,
    calculate_final_damage_after_defense,
    calculate_hit_threshold,
    calculate_manual_defense_bonus,
    calculate_mp_cost,
    calculate_critical_chance_percent,
    validate_d100_roll,
    is_evasion_success,
    is_hit,
)


class CultivationRealm(str, Enum):
    SAMRYU = "삼류"
    IRYU = "이류"
    ILLYU = "일류"
    JEOLJEONG = "절정"
    CHOJEOLJEONG = "초절정"
    HWAGYEONG = "화경"
    HYEONGYEONG = "현경"
    SAENGSAGYEONG = "생사경"


class CultivationSubstage(str, Enum):
    BEGINNER = "초입"
    MATURE = "완숙"
    PEAK = "극의"


REALM_ORDER = tuple(CultivationRealm)
SUBSTAGE_ORDER = tuple(CultivationSubstage)


@dataclass(frozen=True)
class CultivationPosition:
    realm: CultivationRealm
    substage: CultivationSubstage

    @property
    def continuous_rank(self) -> int:
        realm_index = REALM_ORDER.index(self.realm)
        substage_index = SUBSTAGE_ORDER.index(self.substage)
        return realm_index * len(SUBSTAGE_ORDER) + substage_index


@dataclass(frozen=True)
class CombatRoundAP:
    lower_rank_ap: int
    higher_rank_ap: int
    rank_difference: int


def calculate_round_ap(
    first: CultivationPosition,
    second: CultivationPosition,
) -> tuple[int, int]:
    """Return (first AP, second AP) for one round.

    Equal continuous ranks receive 2 AP each. Otherwise the lower-ranked
    combatant receives 2 AP and the higher-ranked combatant receives
    2 + one AP per continuous substage of difference.
    """
    first_rank = first.continuous_rank
    second_rank = second.continuous_rank
    difference = abs(first_rank - second_rank)
    if difference == 0:
        return 2, 2
    higher_ap = 2 + difference
    if first_rank > second_rank:
        return higher_ap, 2
    return 2, higher_ap


def calculate_combat_hit_threshold(
    agi: int,
    sense: int,
    overall_mastery_stars: int,
    overall_mastered: bool,
    technique_mastery_stars: int,
    technique_mastered: bool,
) -> int:
    return calculate_hit_threshold(
        agi,
        sense,
        overall_mastery_stars,
        overall_mastered,
        technique_mastery_stars,
        technique_mastered,
    )


def calculate_combat_evasion_threshold(
    agi: int,
    sense: int,
    movement_mastery_stars: int,
    movement_mastered: bool,
) -> int:
    return calculate_evasion_threshold(
        agi, sense, movement_mastery_stars, movement_mastered
    )


def resolve_hit(roll: int, threshold: int) -> bool:
    return is_hit(roll, threshold)


def resolve_evasion(roll: int, threshold: int) -> bool:
    return is_evasion_success(roll, threshold)


def calculate_attack_damage(
    base_damage: int,
    martial_realm_stars: int,
    martial_realm_mastered: bool,
    overall_mastery_stars: int,
    overall_mastered: bool,
    technique_mastery_stars: int,
    technique_mastered: bool,
    critical: bool = False,
):
    damage = calculate_damage(
        base_damage,
        martial_realm_stars,
        martial_realm_mastered,
        overall_mastery_stars,
        overall_mastered,
        technique_mastery_stars,
        technique_mastered,
    )
    return calculate_critical_damage(damage) if critical else damage


def calculate_total_manual_defense(
    dur: int,
    martial_grade: str,
    overall_mastery_stars: int,
    overall_mastered: bool,
    technique_mastery_stars: int,
    technique_mastered: bool,
):
    additional = calculate_manual_defense_bonus(
        dur,
        martial_grade,
        overall_mastery_stars,
        overall_mastered,
        technique_mastery_stars,
        technique_mastered,
    )
    return dur + additional


def resolve_damage_after_defense(
    attack_damage,
    attack_base_damage: int,
    defense_value,
):
    return calculate_final_damage_after_defense(
        attack_damage, attack_base_damage, defense_value
    )


def calculate_critical_chance(agi: int, sense: int) -> int:
    return calculate_critical_chance_percent(agi, sense)


def calculate_technique_mp_cost(
    base_cost: int | None,
    overall_mastery_stars: int,
    overall_mastered: bool,
    additional_discount_percentages=(),
) -> int:
    if base_cost is None:
        raise ValueError("technique MP cost is not specified in its data")
    return calculate_mp_cost(
        base_cost,
        overall_mastery_stars,
        overall_mastered,
        additional_discount_percentages,
    )


def validate_technique_ap_cost(ap_cost: int | None) -> int:
    if ap_cost is None:
        raise ValueError("technique AP cost is not specified in its data")
    if isinstance(ap_cost, bool) or not isinstance(ap_cost, int) or ap_cost < 0:
        raise ValueError("technique AP cost must be a non-negative integer")
    return ap_cost


def spend_action_points(current_ap: int, ap_cost: int | None) -> int:
    if isinstance(current_ap, bool) or not isinstance(current_ap, int) or current_ap < 0:
        raise ValueError("current AP must be a non-negative integer")
    cost = validate_technique_ap_cost(ap_cost)
    if cost > current_ap:
        raise ValueError("insufficient AP")
    return current_ap - cost


def weapon_affinity_numeric_modifier(*_args, **_kwargs):
    """No canonical numeric weapon-affinity modifier is specified."""
    raise NotImplementedError(
        "weapon-affinity numeric effect is not defined in canonical specifications"
    )


@dataclass(frozen=True)
class AttackResolution:
    hit: bool
    critical: bool
    critical_chance_percent: int
    calculated_attack_damage: int | object
    final_damage: object


def resolve_attack(
    *,
    hit_roll: int,
    critical_roll: int | None,
    hit_threshold: int,
    attacker_agi: int,
    attacker_sense: int,
    base_damage: int,
    martial_realm_stars: int,
    martial_realm_mastered: bool,
    overall_mastery_stars: int,
    overall_mastered: bool,
    technique_mastery_stars: int,
    technique_mastered: bool,
    target_defense: int | object,
):
    """Resolve one attack from supplied D100 results; never rolls randomness.

    A critical roll is only required after a successful hit. Critical damage is
    multiplied before the target's normal defense is applied.
    """
    from decimal import Decimal

    validate_d100_roll(hit_roll)
    hit = is_hit(hit_roll, hit_threshold)
    chance = calculate_critical_chance_percent(attacker_agi, attacker_sense)
    if not hit:
        return AttackResolution(False, False, chance, 0, Decimal("0"))
    if critical_roll is None:
        raise ValueError("critical D100 result is required after a hit")
    validate_d100_roll(critical_roll)
    critical = critical_roll <= chance
    attack_damage = calculate_attack_damage(
        base_damage,
        martial_realm_stars,
        martial_realm_mastered,
        overall_mastery_stars,
        overall_mastered,
        technique_mastery_stars,
        technique_mastered,
        critical,
    )
    final_damage = resolve_damage_after_defense(
        attack_damage, base_damage, target_defense
    )
    return AttackResolution(hit, critical, chance, attack_damage, final_damage)
