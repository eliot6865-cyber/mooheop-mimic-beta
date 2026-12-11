"""Pure character progression state transitions based on explicit XP inputs."""

from app.domain.models import CharacterRecord
from app.rules.calculations import (
    CORE_STATS,
    adjust_current_hp_for_max_change,
    calculate_hp_recovery_amount,
    calculate_default_mp_recovery,
    calculate_stat_xp_progress,
)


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



def apply_permanent_max_hp_change(
    character: CharacterRecord,
    *,
    old_max_hp: int,
    new_max_hp: int,
) -> CharacterRecord:
    """Apply the canonical max-HP delta to current HP as one character update."""
    if character.hp is None:
        raise ValueError("current HP must be known before changing maximum HP")
    next_hp = adjust_current_hp_for_max_change(
        character.hp,
        old_max_hp,
        new_max_hp,
    )
    if character.hp > old_max_hp:
        raise ValueError("current HP cannot exceed old maximum HP before the change")
    payload = character.model_dump()
    payload["hp"] = next_hp
    return CharacterRecord.model_validate(payload)


def apply_hp_recovery(
    character: CharacterRecord,
    *,
    max_hp: int,
    activity: str,
    duration_shijin: int = 1,
) -> CharacterRecord:
    """Apply documented rest/sleep recovery without treating injuries or statuses."""
    if character.hp is None:
        raise ValueError("current HP must be known before recovery")
    if isinstance(max_hp, bool) or not isinstance(max_hp, int) or max_hp <= 0:
        raise ValueError("max_hp must be a positive integer")
    if character.hp > max_hp:
        raise ValueError("current HP cannot exceed maximum HP before recovery")
    recovered = calculate_hp_recovery_amount(
        max_hp,
        activity,
        duration_shijin,
    )
    payload = character.model_dump()
    payload["hp"] = min(max_hp, character.hp + recovered)
    return CharacterRecord.model_validate(payload)



def apply_mp_recovery(
    character: CharacterRecord,
    *,
    max_mp: int,
    activity: str,
    duration_shijin: int = 1,
) -> CharacterRecord:
    """Apply documented default MP recovery per shijin without combat regen."""
    if character.mp is None:
        raise ValueError("current MP must be known before recovery")
    if isinstance(max_mp, bool) or not isinstance(max_mp, int) or max_mp < 0:
        raise ValueError("max_mp must be a non-negative integer")
    if character.mp > max_mp:
        raise ValueError("current MP cannot exceed maximum MP before recovery")
    if isinstance(duration_shijin, bool) or not isinstance(duration_shijin, int) or duration_shijin < 0:
        raise ValueError("duration_shijin must be a non-negative integer")
    per_shijin = calculate_default_mp_recovery(max_mp, activity)
    recovered = per_shijin * duration_shijin
    payload = character.model_dump()
    payload["mp"] = min(max_mp, character.mp + recovered)
    return CharacterRecord.model_validate(payload)


def apply_martial_art_mastery_xp(
    character: CharacterRecord,
    *,
    martial_art_id: str,
    gained_xp: int,
    technique_id: str | None = None,
) -> CharacterRecord:
    """Apply explicit XP to overall art mastery or one technique mastery.

    Each 100 XP advances the selected mastery track by one star. The mastered
    flag is deliberately unchanged: ten stars do not automatically confer
    mastery. XP beyond ten stars is rejected because the separate post-mastery
    deepening track has not yet been defined in the canonical data contract.
    """
    if isinstance(gained_xp, bool) or not isinstance(gained_xp, int) or gained_xp < 0:
        raise ValueError("gained_xp must be a non-negative integer")
    payload = character.model_dump()
    arts = payload["martial_arts"]
    art = next((item for item in arts if item["martial_art_id"] == martial_art_id), None)
    if art is None:
        raise ValueError("unknown martial art")

    if technique_id is None:
        stars = art["overall_mastery_stars"]
        current_xp = art["overall_mastery_xp"]
        if stars is None or current_xp is None:
            raise ValueError("overall mastery stars and XP must be known before progression")
        increase, remainder = divmod(current_xp + gained_xp, 100)
        if stars + increase > 10:
            raise ValueError("post-ten-star deepening data is not defined")
        art["overall_mastery_stars"] = stars + increase
        art["overall_mastery_xp"] = remainder
    else:
        technique = next(
            (item for item in art["techniques"] if item["technique_id"] == technique_id),
            None,
        )
        if technique is None:
            raise ValueError("unknown technique in the selected martial art")
        stars = technique["mastery_stars"]
        current_xp = technique["mastery_xp"]
        if stars is None or current_xp is None:
            raise ValueError("technique mastery stars and XP must be known before progression")
        increase, remainder = divmod(current_xp + gained_xp, 100)
        if stars + increase > 10:
            raise ValueError("post-ten-star deepening data is not defined")
        technique["mastery_stars"] = stars + increase
        technique["mastery_xp"] = remainder

    return CharacterRecord.model_validate(payload)


__all__ = [
    "apply_core_stat_xp",
    "apply_permanent_max_hp_change",
    "apply_hp_recovery",
    "apply_mp_recovery",
    "apply_martial_art_mastery_xp",
]
