"""Pure character progression state transitions based on explicit XP inputs."""

from app.domain.models import CharacterRecord
from app.rules.character import resolve_realm_breakthrough
from app.rules.calculations import (
    CORE_STATS,
    adjust_current_hp_for_max_change,
    calculate_hp_recovery_amount,
    calculate_default_mp_recovery,
    calculate_max_hp_for_cultivation,
    calculate_max_mp,
    apply_realm_advancement,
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
    if stat_name == "STA" and character.max_hp is not None:
        next_max_hp = character.max_hp + (2 * (next_stat - current_stat))
        if character.hp is not None:
            if character.hp > character.max_hp:
                raise ValueError("current HP cannot exceed recorded maximum HP before STA growth")
            payload["hp"] = adjust_current_hp_for_max_change(
                character.hp, character.max_hp, next_max_hp,
            )
        payload["max_hp"] = next_max_hp
    return CharacterRecord.model_validate(payload)



def apply_calculated_max_hp(
    character: CharacterRecord,
    *,
    constitution_bonus: int,
    permanent_hp_bonus: int,
) -> CharacterRecord:
    """Persist the canonical maximum HP calculated from the character's current cultivation."""
    if character.realm is None or character.realm_stage is None:
        raise ValueError("known cultivation realm and substage are required")
    if "STA" not in character.core_stats:
        raise ValueError("STA is required to calculate maximum HP")
    next_max_hp = calculate_max_hp_for_cultivation(
        character.core_stats["STA"],
        character.realm,
        character.realm_stage,
        constitution_bonus,
        permanent_hp_bonus,
    )
    if character.max_hp is not None:
        return apply_permanent_max_hp_change(
            character,
            old_max_hp=character.max_hp,
            new_max_hp=next_max_hp,
        )
    if character.hp is not None and character.hp > next_max_hp:
        raise ValueError("current HP cannot exceed calculated maximum HP")
    payload = character.model_dump()
    payload["max_hp"] = next_max_hp
    return CharacterRecord.model_validate(payload)


def apply_calculated_max_mp(
    character: CharacterRecord,
    *,
    meridian_capacity: int | None,
    dantian_capacity: int | None,
    specific_meditation_max_mp: int | None = None,
) -> CharacterRecord:
    """Persist the documented maximum MP using explicit capacity and realm inputs."""
    if character.realm is None or character.realm_stage is None:
        raise ValueError("known cultivation realm and substage are required")
    next_max_mp = calculate_max_mp(
        meridian_capacity,
        dantian_capacity,
        character.realm,
        character.realm_stage,
        specific_meditation_max_mp,
    )
    if character.mp is not None and character.mp > next_max_mp:
        raise ValueError("current MP cannot exceed calculated maximum MP")
    payload = character.model_dump()
    payload["max_mp"] = next_max_mp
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
    if character.max_hp is not None and character.max_hp != old_max_hp:
        raise ValueError("old maximum HP must match the character record")
    next_hp = adjust_current_hp_for_max_change(
        character.hp,
        old_max_hp,
        new_max_hp,
    )
    if character.hp > old_max_hp:
        raise ValueError("current HP cannot exceed old maximum HP before the change")
    payload = character.model_dump()
    payload["hp"] = next_hp
    payload["max_hp"] = new_max_hp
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
    if character.max_hp is not None and character.max_hp != max_hp:
        raise ValueError("maximum HP must match the character record")
    recovered = calculate_hp_recovery_amount(
        max_hp,
        activity,
        duration_shijin,
    )
    payload = character.model_dump()
    payload["hp"] = min(max_hp, character.hp + recovered)
    payload["max_hp"] = max_hp
    return CharacterRecord.model_validate(payload)



def apply_mp_recovery(
    character: CharacterRecord,
    *,
    max_mp: int,
    activity: str,
    duration_shijin: int = 1,
    verified_method_recovery_per_shijin: int | None = None,
) -> CharacterRecord:
    """Apply default or explicitly supplied method-specific MP recovery.

    Method-specific values are accepted only as explicit verified inputs; this
    function does not infer or persist a meditation method's recovery data.
    Combat has no automatic recovery and cannot use this override.
    """
    if character.mp is None:
        raise ValueError("current MP must be known before recovery")
    if isinstance(max_mp, bool) or not isinstance(max_mp, int) or max_mp <= 0:
        raise ValueError("max_mp must be a positive integer")
    if character.mp > max_mp:
        raise ValueError("current MP cannot exceed maximum MP before recovery")
    if character.max_mp is not None and character.max_mp != max_mp:
        raise ValueError("maximum MP must match the character record")
    if isinstance(duration_shijin, bool) or not isinstance(duration_shijin, int) or duration_shijin < 0:
        raise ValueError("duration_shijin must be a non-negative integer")
    if verified_method_recovery_per_shijin is not None:
        if (
            isinstance(verified_method_recovery_per_shijin, bool)
            or not isinstance(verified_method_recovery_per_shijin, int)
            or verified_method_recovery_per_shijin < 0
        ):
            raise ValueError("verified method recovery must be a non-negative integer")
        if activity == "combat":
            raise ValueError("method-specific recovery cannot override no combat regeneration")
        per_shijin = verified_method_recovery_per_shijin
    else:
        per_shijin = calculate_default_mp_recovery(max_mp, activity)
    recovered = per_shijin * duration_shijin
    payload = character.model_dump()
    payload["mp"] = min(max_mp, character.mp + recovered)
    payload["max_mp"] = max_mp
    return CharacterRecord.model_validate(payload)



SUBSTAGE_ORDER = ("초입", "완숙", "극의")


def advance_cultivation_substage(
    character: CharacterRecord,
    *,
    advancement_confirmed: bool,
    constitution_bonus: int,
    permanent_hp_bonus: int,
) -> CharacterRecord:
    """Apply one confirmed substage advance, its +1 stats, and HP max delta."""
    if not isinstance(advancement_confirmed, bool):
        raise ValueError("advancement_confirmed must be boolean")
    if character.realm is None or character.realm_stage is None:
        raise ValueError("known cultivation realm and substage are required")
    if set(character.core_stats) != set(CORE_STATS):
        raise ValueError("complete five-stat character data is required")
    if character.realm_stage not in SUBSTAGE_ORDER:
        raise ValueError("unknown cultivation substage")
    if not advancement_confirmed:
        return character.model_copy(deep=True)
    current_index = SUBSTAGE_ORDER.index(character.realm_stage)
    if current_index >= len(SUBSTAGE_ORDER) - 1:
        raise ValueError("major-realm breakthrough is required after 극의")

    next_stage = SUBSTAGE_ORDER[current_index + 1]
    next_stats = apply_realm_advancement(
        character.core_stats,
        substage_advancements=1,
    )
    old_max_hp = calculate_max_hp_for_cultivation(
        character.core_stats["STA"],
        character.realm,
        character.realm_stage,
        constitution_bonus,
        permanent_hp_bonus,
    )
    new_max_hp = calculate_max_hp_for_cultivation(
        next_stats["STA"],
        character.realm,
        next_stage,
        constitution_bonus,
        permanent_hp_bonus,
    )
    payload = character.model_dump()
    payload["core_stats"] = next_stats
    payload["realm_stage"] = next_stage
    advanced = CharacterRecord.model_validate(payload)
    return apply_permanent_max_hp_change(
        advanced,
        old_max_hp=old_max_hp,
        new_max_hp=new_max_hp,
    )


def resolve_character_realm_breakthrough(
    character: CharacterRecord,
    *,
    breakthrough_basis_confirmed: bool,
    succeeded: bool,
    constitution_bonus: int,
    permanent_hp_bonus: int,
) -> CharacterRecord:
    """Apply a confirmed major-realm outcome and the resulting permanent HP delta."""
    if character.realm is None or character.realm_stage is None:
        raise ValueError("known cultivation realm and substage are required")
    result = resolve_realm_breakthrough(
        realm=character.realm,
        substage=character.realm_stage,
        core_stats=character.core_stats,
        breakthrough_basis_confirmed=breakthrough_basis_confirmed,
        succeeded=succeeded,
    )
    if not result.advanced:
        return character.model_copy(deep=True)

    old_max_hp = calculate_max_hp_for_cultivation(
        character.core_stats["STA"],
        character.realm,
        character.realm_stage,
        constitution_bonus,
        permanent_hp_bonus,
    )
    new_max_hp = calculate_max_hp_for_cultivation(
        result.core_stats["STA"],
        result.realm,
        result.substage,
        constitution_bonus,
        permanent_hp_bonus,
    )
    payload = character.model_dump()
    payload["realm"] = result.realm
    payload["realm_stage"] = result.substage
    payload["core_stats"] = result.core_stats
    advanced = CharacterRecord.model_validate(payload)
    return apply_permanent_max_hp_change(
        advanced,
        old_max_hp=old_max_hp,
        new_max_hp=new_max_hp,
    )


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
    "apply_calculated_max_hp",
    "apply_calculated_max_mp",
    "apply_permanent_max_hp_change",
    "apply_hp_recovery",
    "apply_mp_recovery",
    "advance_cultivation_substage",
    "resolve_character_realm_breakthrough",
    "apply_martial_art_mastery_xp",
]
