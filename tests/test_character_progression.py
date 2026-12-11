import pytest
from pydantic import ValidationError

from app.domain.models import CharacterRecord
from app.services.character_progression import apply_core_stat_xp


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


def test_core_stat_xp_blocks_over_100_without_verified_permanent_enhancement():
    with pytest.raises(ValueError, match="permanent enhancement"):
        apply_core_stat_xp(
            character(strength=100, strength_xp=75),
            stat_name="STR",
            gained_xp=50,
        )


def test_core_stat_xp_allows_over_100_only_with_explicit_confirmation():
    updated = apply_core_stat_xp(
        character(strength=99, strength_xp=75),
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
