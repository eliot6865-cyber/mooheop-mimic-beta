"""Deterministic contribution scoring and integer reward allocation.

Weights are the delegated balancing policy: combat is the largest category.
Inputs are normalized contribution ratings (0..100), not raw incomparable
units such as damage, currency, or investigation minutes.
"""
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from typing import Mapping

D = Decimal

CATEGORY_WEIGHTS = {
    "combat": D("0.50"),
    "intelligence": D("0.20"),
    "investigation": D("0.15"),
    "negotiation": D("0.10"),
    "material_support": D("0.05"),
}
COMBAT_WEIGHTS = {
    "damage": D("0.25"),
    "kills": D("0.15"),
    "ally_protection": D("0.15"),
    "suppression": D("0.15"),
    "dangerous_engagement": D("0.15"),
    "outcome_impact": D("0.15"),
}


def _rating(name: str, value: int | float | Decimal) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite rating from 0 to 100")
    try:
        result = D(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite rating from 0 to 100") from exc
    if not result.is_finite() or not D(0) <= result <= D(100):
        raise ValueError(f"{name} must be a finite rating from 0 to 100")
    return result


def calculate_contribution_score(contribution: Mapping[str, object]) -> Decimal:
    """Calculate one participant's weighted score from normalized ratings.

    Missing categories/components mean no recorded contribution (zero).
    Unknown keys are rejected so misspelled evidence cannot silently vanish.
    """
    unknown = set(contribution) - set(CATEGORY_WEIGHTS)
    if unknown:
        raise ValueError(f"unknown contribution categories: {sorted(unknown)}")

    total = D(0)
    for category, category_weight in CATEGORY_WEIGHTS.items():
        raw = contribution.get(category, {} if category == "combat" else 0)
        if category == "combat":
            if not isinstance(raw, Mapping):
                raise ValueError("combat contribution must be a component mapping")
            unknown_combat = set(raw) - set(COMBAT_WEIGHTS)
            if unknown_combat:
                raise ValueError(f"unknown combat contribution components: {sorted(unknown_combat)}")
            combat_score = sum(
                (_rating(f"combat.{name}", raw.get(name, 0)) * weight
                 for name, weight in COMBAT_WEIGHTS.items()),
                D(0),
            )
            total += combat_score * category_weight
        else:
            if isinstance(raw, Mapping):
                raise ValueError(f"{category} contribution must be a numeric rating")
            total += _rating(category, raw) * category_weight
    return total


def calculate_reward_shares(
    contributions: Mapping[str, Mapping[str, object]],
) -> dict[str, Decimal]:
    """Return normalized fractional shares; no contribution means no allocation."""
    if not contributions:
        raise ValueError("at least one participant contribution is required")
    scores: dict[str, Decimal] = {}
    for character_id, contribution in contributions.items():
        if not isinstance(character_id, str) or not character_id.strip():
            raise ValueError("participant IDs must be non-empty strings")
        scores[character_id] = calculate_contribution_score(contribution)
    total = sum(scores.values(), D(0))
    if total <= 0:
        raise ValueError("cannot distribute rewards without recorded contribution")
    return {character_id: score / total for character_id, score in scores.items()}


def distribute_integer_reward(
    total_units: int,
    contributions: Mapping[str, Mapping[str, object]],
) -> dict[str, int]:
    """Allocate indivisible currency/quantity units by largest remainder.

    The returned integer amounts always sum to total_units. Equal remainders
    are resolved by character ID for reproducible results.
    """
    if isinstance(total_units, bool) or not isinstance(total_units, int) or total_units < 0:
        raise ValueError("total_units must be a non-negative integer")
    shares = calculate_reward_shares(contributions)
    exact = {key: D(total_units) * share for key, share in shares.items()}
    allocated = {
        key: int(value.to_integral_value(rounding=ROUND_FLOOR))
        for key, value in exact.items()
    }
    remaining = total_units - sum(allocated.values())
    order = sorted(
        exact,
        key=lambda key: (-(exact[key] - D(allocated[key])), key),
    )
    for character_id in order[:remaining]:
        allocated[character_id] += 1
    return allocated


__all__ = [
    "CATEGORY_WEIGHTS",
    "COMBAT_WEIGHTS",
    "calculate_contribution_score",
    "calculate_reward_shares",
    "distribute_integer_reward",
]
