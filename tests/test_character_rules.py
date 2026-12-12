import pytest

from app.rules.character import (
    ConstitutionRarity,
    classify_constitution_rarity_roll,
    YinYangTendency,
    classify_yin_yang_roll,
    apply_character_reroll,
    TalentGrade,
    classify_talent_roll,
    simultaneous_meditation_method_limit,
    resolve_realm_breakthrough,
    resolve_initial_core_stats,
)


@pytest.mark.parametrize(
    ("roll", "expected"),
    [
        (1, TalentGrade.COMMON),
        (55, TalentGrade.COMMON),
        (56, TalentGrade.GIFTED),
        (85, TalentGrade.GIFTED),
        (86, TalentGrade.GENIUS),
        (96, TalentGrade.GENIUS),
        (97, TalentGrade.PEERLESS_GENIUS),
        (99, TalentGrade.PEERLESS_GENIUS),
        (100, TalentGrade.MARTIAL_PRODIGY),
    ],
)
def test_talent_d100_uses_canonical_five_bands(roll, expected):
    assert classify_talent_roll(roll) is expected


@pytest.mark.parametrize(
    ("grade", "expected_limit"),
    [
        (TalentGrade.COMMON, 1),
        (TalentGrade.GIFTED, 2),
        (TalentGrade.GENIUS, 2),
        (TalentGrade.PEERLESS_GENIUS, 3),
        (TalentGrade.MARTIAL_PRODIGY, 4),
    ],
)
def test_talent_controls_simultaneous_meditation_method_limit(grade, expected_limit):
    assert simultaneous_meditation_method_limit(grade) == expected_limit


@pytest.mark.parametrize("roll", [0, 101, True, 1.5])
def test_talent_roll_rejects_invalid_d100_values(roll):
    with pytest.raises(ValueError):
        classify_talent_roll(roll)



def _stats():
    return {"STR": 10, "AGI": 11, "STA": 12, "DUR": 13, "SENSE": 14}


def test_realm_breakthrough_requires_peak_and_verified_basis():
    with pytest.raises(ValueError, match="극의"):
        resolve_realm_breakthrough(
            realm="삼류",
            substage="완숙",
            core_stats=_stats(),
            breakthrough_basis_confirmed=True,
            succeeded=True,
        )
    with pytest.raises(ValueError, match="special pill"):
        resolve_realm_breakthrough(
            realm="삼류",
            substage="극의",
            core_stats=_stats(),
            breakthrough_basis_confirmed=False,
            succeeded=True,
        )


def test_failed_realm_breakthrough_does_not_change_state():
    stats = _stats()
    result = resolve_realm_breakthrough(
        realm="삼류",
        substage="극의",
        core_stats=stats,
        breakthrough_basis_confirmed=True,
        succeeded=False,
    )
    assert result.realm == "삼류"
    assert result.substage == "극의"
    assert result.core_stats == stats
    assert result.advanced is False
    assert stats["STR"] == 10


def test_successful_realm_breakthrough_advances_one_realm_and_adds_two_stats():
    result = resolve_realm_breakthrough(
        realm="삼류",
        substage="극의",
        core_stats=_stats(),
        breakthrough_basis_confirmed=True,
        succeeded=True,
    )
    assert result.realm == "이류"
    assert result.substage == "초입"
    assert result.core_stats == {
        "STR": 12, "AGI": 13, "STA": 14, "DUR": 15, "SENSE": 16
    }
    assert result.advanced is True


def test_realm_breakthrough_cannot_advance_beyond_final_realm():
    with pytest.raises(ValueError):
        resolve_realm_breakthrough(
            realm="생사경",
            substage="극의",
            core_stats=_stats(),
            breakthrough_basis_confirmed=True,
            succeeded=True,
        )



def test_initial_core_stats_use_five_independent_supplied_d100_values():
    rolls = {"STR": 1, "AGI": 25, "STA": 50, "DUR": 75, "SENSE": 100}
    assert resolve_initial_core_stats(rolls) == rolls


@pytest.mark.parametrize(
    "rolls",
    [
        {"STR": 1, "AGI": 2, "STA": 3, "DUR": 4},
        {"STR": 1, "AGI": 2, "STA": 3, "DUR": 4, "SENSE": 5, "EXTRA": 6},
        {"STR": 1, "AGI": 2, "STA": 3, "DUR": 4, "SENSE": 101},
        {"STR": 1, "AGI": 2, "STA": 3, "DUR": True, "SENSE": 5},
    ],
)
def test_initial_core_stats_reject_missing_extra_or_invalid_rolls(rolls):
    with pytest.raises(ValueError):
        resolve_initial_core_stats(rolls)



def test_failed_breakthrough_still_rejects_invalid_core_stats():
    stats = _stats()
    stats["STR"] = 0
    with pytest.raises(ValueError, match="positive core stat"):
        resolve_realm_breakthrough(
            realm="삼류",
            substage="극의",
            core_stats=stats,
            breakthrough_basis_confirmed=True,
            succeeded=False,
        )


@pytest.mark.parametrize(
    ("roll", "expected"),
    [
        (1, ConstitutionRarity.COMMON),
        (700, ConstitutionRarity.COMMON),
        (701, ConstitutionRarity.RARE),
        (900, ConstitutionRarity.RARE),
        (901, ConstitutionRarity.SPECIAL),
        (980, ConstitutionRarity.SPECIAL),
        (981, ConstitutionRarity.EXTREMELY_RARE),
        (998, ConstitutionRarity.EXTREMELY_RARE),
        (999, ConstitutionRarity.LEGENDARY),
        (1000, ConstitutionRarity.LEGENDARY),
    ],
)
def test_constitution_d1000_classifies_approved_rarity_weights(roll, expected):
    assert classify_constitution_rarity_roll(roll) is expected


@pytest.mark.parametrize("roll", [0, 1001, True, 1.5, "700"])
def test_constitution_rarity_rejects_invalid_d1000_rolls(roll):
    with pytest.raises(ValueError):
        classify_constitution_rarity_roll(roll)


@pytest.mark.parametrize(
    ("roll", "expected"),
    [
        (1, YinYangTendency.BALANCED),
        (49, YinYangTendency.BALANCED),
        (50, YinYangTendency.PARTIAL_YIN),
        (67, YinYangTendency.PARTIAL_YIN),
        (68, YinYangTendency.PARTIAL_YANG),
        (85, YinYangTendency.PARTIAL_YANG),
        (86, YinYangTendency.PURE_YIN),
        (91, YinYangTendency.PURE_YIN),
        (92, YinYangTendency.PURE_YANG),
        (97, YinYangTendency.PURE_YANG),
        (98, YinYangTendency.EXTREME_YIN),
        (99, YinYangTendency.EXTREME_YANG),
        (100, YinYangTendency.DUAL_HARMONY),
    ],
)
def test_yin_yang_d100_uses_rarity_weighted_symmetric_bands(roll, expected):
    assert classify_yin_yang_roll(roll) is expected


@pytest.mark.parametrize("roll", [0, 101, True, 1.5])
def test_yin_yang_roll_rejects_invalid_d100_values(roll):
    with pytest.raises(ValueError):
        classify_yin_yang_roll(roll)


def test_character_reroll_replaces_original_roll_and_tracks_field_once():
    rolls = {
        "talent_roll": 40,
        "STR": 10,
        "constitution_roll": 964,
    }
    updated, used = apply_character_reroll(
        rolls, field="talent_roll", new_roll=99
    )
    assert updated["talent_roll"] == 99
    assert rolls["talent_roll"] == 40
    assert used == frozenset({"talent_roll"})


def test_character_reroll_allows_two_distinct_fields_only():
    rolls = {"talent_roll": 40, "constitution_roll": 500, "yin_yang_roll": 50}
    updated, used = apply_character_reroll(
        rolls, field="talent_roll", new_roll=99
    )
    updated, used = apply_character_reroll(
        updated, field="constitution_roll", new_roll=999, rerolled_fields=used
    )
    assert updated["talent_roll"] == 99
    assert updated["constitution_roll"] == 999
    assert used == frozenset({"talent_roll", "constitution_roll"})
    with pytest.raises(ValueError, match="allowance has been exhausted"):
        apply_character_reroll(
            updated, field="yin_yang_roll", new_roll=100, rerolled_fields=used
        )


def test_character_reroll_rejects_reusing_a_field_or_invalid_die_result():
    rolls = {"constitution_roll": 500, "STR": 20}
    updated, used = apply_character_reroll(
        rolls, field="constitution_roll", new_roll=999
    )
    with pytest.raises(ValueError, match="only once"):
        apply_character_reroll(
            updated, field="constitution_roll", new_roll=1000, rerolled_fields=used
        )
    with pytest.raises(ValueError, match="from 1 to 1000"):
        apply_character_reroll(
            rolls, field="constitution_roll", new_roll=1001
        )
    with pytest.raises(ValueError, match="eligible character roll"):
        apply_character_reroll(
            rolls, field="name", new_roll=1
        )
