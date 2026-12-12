"""Character-creation rules with explicit D100 bands from GAME_RULEBOOK.md.

Random numbers are supplied by the caller; this module never rolls dice.
"""
from dataclasses import dataclass
from enum import Enum

from app.rules.calculations import CORE_STATS, apply_realm_advancement, validate_d100_roll


class ConstitutionRarity(str, Enum):
    COMMON = "일반"
    RARE = "희귀"
    SPECIAL = "특수"
    EXTREMELY_RARE = "극희귀"
    LEGENDARY = "전설"


def classify_constitution_rarity_roll(roll: int) -> ConstitutionRarity:
    """Classify approved weighted D1000 rarity bands, not subtype or effect."""
    if isinstance(roll, bool) or not isinstance(roll, int) or not 1 <= roll <= 1000:
        raise ValueError("constitution rarity roll must be an integer from 1 to 1000")
    if roll <= 700:
        return ConstitutionRarity.COMMON
    if roll <= 900:
        return ConstitutionRarity.RARE
    if roll <= 980:
        return ConstitutionRarity.SPECIAL
    if roll <= 998:
        return ConstitutionRarity.EXTREMELY_RARE
    return ConstitutionRarity.LEGENDARY


class YinYangTendency(str, Enum):
    BALANCED = "중화"
    PARTIAL_YIN = "편음"
    PARTIAL_YANG = "편양"
    PURE_YIN = "순음"
    PURE_YANG = "순양"
    EXTREME_YIN = "극음"
    EXTREME_YANG = "극양"
    DUAL_HARMONY = "음양동체"


YIN_YANG_RARITY = {
    YinYangTendency.BALANCED: "일반",
    YinYangTendency.PARTIAL_YIN: "일반~희귀",
    YinYangTendency.PARTIAL_YANG: "일반~희귀",
    YinYangTendency.PURE_YIN: "희귀~특수",
    YinYangTendency.PURE_YANG: "희귀~특수",
    YinYangTendency.EXTREME_YIN: "극희귀",
    YinYangTendency.EXTREME_YANG: "극희귀",
    YinYangTendency.DUAL_HARMONY: "전설",
}


def classify_yin_yang_roll(roll: int) -> YinYangTendency:
    """Classify D100 tendency using a symmetric, rarity-weighted distribution."""
    validate_d100_roll(roll)
    if roll <= 48:
        return YinYangTendency.BALANCED
    if roll <= 66:
        return YinYangTendency.PARTIAL_YIN
    if roll <= 84:
        return YinYangTendency.PARTIAL_YANG
    if roll <= 90:
        return YinYangTendency.PURE_YIN
    if roll <= 96:
        return YinYangTendency.PURE_YANG
    if roll == 97:
        return YinYangTendency.EXTREME_YIN
    if roll == 98:
        return YinYangTendency.EXTREME_YANG
    return YinYangTendency.DUAL_HARMONY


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
    TalentGrade.MARTIAL_PRODIGY: 4,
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
    return TalentGrade.MARTIAL_PRODIGY


def simultaneous_meditation_method_limit(talent: TalentGrade | str) -> int:
    """Return the canonical concurrent cultivation-method limit for talent."""
    try:
        grade = talent if isinstance(talent, TalentGrade) else TalentGrade(talent)
    except ValueError as exc:
        raise ValueError(f"unknown talent grade: {talent}") from exc
    return TALENT_METHOD_LIMITS[grade]



def resolve_initial_core_stats(rolls: dict[str, int]) -> dict[str, int]:
    """Resolve the five independent initial D100 core-stat rolls without rerolling."""
    if not isinstance(rolls, dict) or set(rolls) != set(CORE_STATS):
        raise ValueError("exactly STR, AGI, STA, DUR, and SENSE rolls are required")
    return {stat: validate_d100_roll(rolls[stat]) for stat in CORE_STATS}


CULTIVATION_REALMS = (
    "삼류", "이류", "일류", "절정", "초절정", "화경", "현경", "생사경"
)


@dataclass(frozen=True)
class RealmBreakthroughResult:
    realm: str
    substage: str
    core_stats: dict[str, int]
    advanced: bool


def resolve_realm_breakthrough(
    *,
    realm: str,
    substage: str,
    core_stats: dict[str, int],
    breakthrough_basis_confirmed: bool,
    succeeded: bool,
) -> RealmBreakthroughResult:
    """Apply only the canonical breakthrough gate and supplied outcome.

    This function does not invent a success probability, roll dice, consume an
    item, or determine what qualifies as breakthrough evidence. Those facts
    must be established by the caller from the current game state.
    """
    if realm not in CULTIVATION_REALMS:
        raise ValueError("unknown cultivation realm")
    if substage not in ("초입", "완숙", "극의"):
        raise ValueError("unknown cultivation substage")
    if substage != "극의":
        raise ValueError("major-realm breakthrough requires the current realm's 극의 stage")
    if breakthrough_basis_confirmed is not True:
        raise ValueError("a special pill or equivalent verified insight/opportunity is required")
    if not isinstance(succeeded, bool):
        raise ValueError("breakthrough outcome must be boolean")
    validated_stats = apply_realm_advancement(core_stats)
    if not succeeded:
        return RealmBreakthroughResult(
            realm=realm,
            substage=substage,
            core_stats=validated_stats,
            advanced=False,
        )
    index = CULTIVATION_REALMS.index(realm)
    if index == len(CULTIVATION_REALMS) - 1:
        raise ValueError("there is no cultivation realm beyond 생사경")
    next_realm = CULTIVATION_REALMS[index + 1]
    next_stats = apply_realm_advancement(
        core_stats,
        major_realm_advancements=1,
    )
    return RealmBreakthroughResult(
        realm=next_realm,
        substage="초입",
        core_stats=next_stats,
        advanced=True,
    )
