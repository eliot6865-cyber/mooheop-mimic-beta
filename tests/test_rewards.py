from decimal import Decimal

import pytest

from app.services.rewards import (
    calculate_contribution_score,
    calculate_reward_shares,
    distribute_integer_reward,
)


def test_combat_is_largest_reward_contribution_category():
    combat_only = calculate_contribution_score({
        "combat": {
            "damage": 100,
            "kills": 100,
            "ally_protection": 100,
            "suppression": 100,
            "dangerous_engagement": 100,
            "outcome_impact": 100,
        }
    })
    intelligence_only = calculate_contribution_score({"intelligence": 100})
    assert combat_only == Decimal("50.00")
    assert intelligence_only == Decimal("20.00")
    assert combat_only > intelligence_only


def test_reward_shares_normalize_weighted_contribution():
    shares = calculate_reward_shares({
        "fighter": {"combat": {"damage": 100}},
        "scout": {"intelligence": 100, "investigation": 100},
        "support": {"material_support": 100},
    })
    assert sum(shares.values(), Decimal(0)) == Decimal(1)
    assert shares["fighter"] > shares["support"]
    assert shares["scout"] > shares["support"]


def test_integer_reward_allocation_preserves_total_and_is_deterministic():
    contributions = {
        "npc-b": {"combat": {"damage": 100}},
        "npc-a": {"combat": {"damage": 100}},
        "npc-c": {"investigation": 100},
    }
    first = distribute_integer_reward(102, contributions)
    second = distribute_integer_reward(102, contributions)
    assert first == second
    assert sum(first.values()) == 102
    assert first["npc-a"] == first["npc-b"]


def test_zero_contribution_cannot_claim_a_shared_reward():
    with pytest.raises(ValueError, match="without recorded contribution"):
        calculate_reward_shares({"npc-a": {}, "npc-b": {}})


@pytest.mark.parametrize("bad", [True, -1, 101, float("nan"), float("inf")])
def test_contribution_ratings_reject_invalid_values(bad):
    with pytest.raises(ValueError):
        calculate_contribution_score({"intelligence": bad})


def test_unknown_contribution_fields_are_rejected():
    with pytest.raises(ValueError, match="unknown contribution"):
        calculate_contribution_score({"combat": {}, "stealth": 50})
