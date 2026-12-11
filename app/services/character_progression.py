"""Pure character progression state transitions based on explicit XP inputs."""

from app.domain.models import CharacterRecord
from app.rules.calculations import CORE_STATS, calculate_stat_xp_progress


def apply_core_stat_xp(
    character: CharacterRecord,
    *,
    stat_name: str,
    gained_xp: int,
    permanent_enhancement_confirmed: bool = False,
) -> CharacterRecord:
    """Apply caller-awarded XP to one core stat and carry the remainder.

    This function does not award XP, infer training quality, or decide whether
    a permanent enhancement occurred. Above-100 growth requires explicit
    confirmation from the caller and is still bounded by the supplied stat XP.
    """
    if stat_name not in CORE_STATS:
        raise ValueError(f"unknown core stat: {stat_name}")
    if not isinstance(permanent_enhancement_confirmed, bool):
        raise ValueError("permanent_enhancement_confirmed must be boolean")
    if set(character.core_stats) != set(CORE_STATS):
        raise ValueError("complete five-stat character data is required")
    current_stat = character.core_stats[stat_name]
    current_xp = character.xp.get(stat_name, 0)
    next_stat, next_xp = calculate_stat_xp_progress(
        current_stat,
        current_xp,
        gained_xp,
        allow_over_100=permanent_enhancement_confirmed,
    )
    payload = character.model_dump()
    payload["core_stats"] = {**character.core_stats, stat_name: next_stat}
    payload["xp"] = {**character.xp, stat_name: next_xp}
    return CharacterRecord.model_validate(payload)


__all__ = ["apply_core_stat_xp"]
