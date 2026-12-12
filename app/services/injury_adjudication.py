"""Server-authoritative combat injury adjudication.

The canonical rulebook allows repeated hits to worsen injuries and distinguishes
incapacitation from death. This module records evidence only; it never changes
life_status or treats HP zero as death.
"""
from app.domain.models import CharacterRecord, EventRecord, InjuryRecord

_SEVERITIES = ("경미", "중상", "중증", "위중")


def _body_part(roll: int) -> str:
    if isinstance(roll, bool) or not isinstance(roll, int) or not 1 <= roll <= 100:
        raise ValueError("body-part roll must be a D100 result")
    if roll <= 10:
        return "머리"
    if roll <= 45:
        return "몸통"
    if roll <= 60:
        return "왼팔"
    if roll <= 75:
        return "오른팔"
    if roll <= 88:
        return "왼다리"
    return "오른다리"


def _severity(damage_percent: int, critical: bool) -> str:
    index = (
        0 if damage_percent < 20 else
        1 if damage_percent < 35 else
        2 if damage_percent < 50 else
        3
    )
    if critical:
        index = min(3, index + 1)
    return _SEVERITIES[index]


def adjudicate_combat_injury(
    character: CharacterRecord,
    *,
    damage: int,
    critical: bool,
    injury_roll: int,
    body_part_roll: int,
    action_id: str,
    combat_event_id: str,
    occurred_at: str,
    occurred_at_shijin: int,
    location: str,
    attacker_id: str,
    attacker_name: str,
) -> tuple[CharacterRecord, EventRecord | None]:
    """Resolve one hit's injury chance and location using server-generated D100s.

    A hit must remove at least 12% of maximum HP before it can cause a
    structured injury. The chance then scales with the actual HP percentage,
    with a critical-hit bonus. Repeated active injuries to the same body part
    advance severity by one grade, up to 위중.
    """
    for label, value in (("injury roll", injury_roll), ("body-part roll", body_part_roll)):
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
            raise ValueError(f"{label} must be a D100 result")
    if isinstance(damage, bool) or not isinstance(damage, int) or damage < 0:
        raise ValueError("damage must be a non-negative integer")
    if not isinstance(critical, bool):
        raise ValueError("critical must be boolean")
    if damage == 0 or character.max_hp is None or character.max_hp <= 0:
        return character, None

    damage_percent = damage * 100 // character.max_hp
    if damage_percent < 12:
        return character, None
    chance = min(70, 5 + damage_percent + (10 if critical else 0))
    if injury_roll > chance:
        return character, None

    body_part = _body_part(body_part_roll)
    severity = _severity(damage_percent, critical)
    existing = []
    for raw in character.injuries:
        raw_id = raw.get("injury_id") if isinstance(raw, dict) else getattr(raw, "injury_id", None)
        if raw_id is None:
            continue
        item = InjuryRecord.model_validate(raw)
        if item.body_part == body_part and item.status in ("진행중", "치료중") and item.severity in _SEVERITIES:
            existing.append(item)
    if existing:
        prior_rank = max(_SEVERITIES.index(item.severity) for item in existing if item.severity in _SEVERITIES)
        current_rank = _SEVERITIES.index(severity)
        severity = _SEVERITIES[min(3, max(current_rank, prior_rank + 1))]

    incapacitated = severity == "위중" or (
        severity == "중증" and body_part in ("머리", "몸통")
    )
    injury_id = f"injury:{action_id}"
    affected_stat = {
        "머리": "SENSE",
        "몸통": "DUR",
        "왼팔": "STR",
        "오른팔": "STR",
        "왼다리": "AGI",
        "오른다리": "AGI",
    }[body_part]
    injury = InjuryRecord(
        injury_id=injury_id,
        name=f"{body_part} {severity} 부상",
        severity=severity,
        body_part=body_part,
        description=f"{attacker_name}의 공격으로 발생한 {body_part} 부상",
        effects={"stat_penalties": {affected_stat: _SEVERITIES.index(severity) + 1}},
        status="진행중",
        incapacitated=incapacitated,
        cause_event_id=combat_event_id,
        occurred_at_shijin=occurred_at_shijin,
    )
    updated = character.model_copy(update={"injuries": [*character.injuries, injury.model_dump()]})
    event = EventRecord(
        event_id=f"injury-event:{action_id}",
        occurred_at=occurred_at,
        location=location,
        cause=f"{attacker_name}의 공격으로 {character.name}에게 부상 발생",
        related_entities=[injury_id, action_id, attacker_id, character.character_id],
        actor_id=attacker_id,
        event_type="부상 발생",
        conditions={
            "injury_id": injury_id,
            "body_part": body_part,
            "severity": severity,
            "damage": damage,
            "damage_percent_of_max_hp": damage_percent,
            "injury_chance_percent": chance,
            "injury_roll": injury_roll,
            "body_part_roll": body_part_roll,
            "critical": critical,
            "incapacitated": incapacitated,
        },
        result=f"{character.name}에게 {body_part} {severity} 부상 발생",
    )
    return updated, event



def calculate_injury_stat_penalties(character: CharacterRecord) -> dict[str, int]:
    """Return the strongest active structured injury penalty for each core stat."""
    allowed = {"STR", "AGI", "STA", "DUR", "SENSE"}
    penalties: dict[str, int] = {}
    for raw in character.injuries:
        raw_id = raw.get("injury_id") if isinstance(raw, dict) else getattr(raw, "injury_id", None)
        if raw_id is None:
            continue
        injury = InjuryRecord.model_validate(raw)
        if injury.status not in ("진행중", "치료중", "영구"):
            continue
        values = injury.effects.get("stat_penalties", {})
        if not isinstance(values, dict):
            raise ValueError("injury stat penalties must be a mapping")
        for stat, amount in values.items():
            if stat not in allowed or isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
                raise ValueError("injury stat penalties must use non-negative integer core-stat values")
            penalties[stat] = max(penalties.get(stat, 0), amount)
    return penalties


__all__ = ["adjudicate_combat_injury", "calculate_injury_stat_penalties"]
