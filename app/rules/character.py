"""Character-creation rules with explicit D100 bands from GAME_RULEBOOK.md.

Random numbers are supplied by the caller; this module never rolls dice.
"""
from enum import Enum

from app.rules.calculations import validate_d100_roll


class TalentGrade(str, Enum):
    COMMON = "범부"
    GIFTED = "수재"
    GENIUS = "천재"
    PEERLESS_GENIUS = "절세천재"
    MARTIAL_PRODIGY = "무학의 기재"


TALENT_METHOD_LIMITS = {
    TalentGrade.COMMON: 1,
    TalentGrade.GIFTED: 2,
    TalentGrade.GENIUS: 2,
    TalentGrade.PEERLESS_GENIUS: 3,
    TalentGrade.MARTIAL prodigy: 4,
}


def classify_talent_roll(roll: int) -> TalentGrade:
    """Classify a supplied D100 roll using the canonical five talent bands."""
    validate_d100_roll(roll)
    if roll <= 55:
        return TalentGrade.COMMON
    if roll <= 85:
        return TalentGrade.GIFTED
    if roll <= 96:
        return TalentGrade.GENIUS
    if roll <= 99:
        return TalentGrade.PEERLESS_GENIUS
    return TalentGrade.MARTIAL prodigy


def simultaneous_meditation_method_limit(talent: TalentGrade | str) -> int:
    """Return the canonical concurrent cultivation-method limit for talent."""
    try:
        grade = talent if isinstance(talent, TalentGrade) else TalentGrade(talent)
    except ValueError as exc:
        raise ValueError(f"unknown talent grade: {talent}") from exc
    return TALENT_METHOD_LIMITS[grade]
