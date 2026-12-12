"""Canonical carry-weight calculation and encumbrance penalties."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from app.domain.models import CharacterRecord, ItemRecord

KG_PER_STRENGTH = Decimal("0.5")
_BANDS = (
    (Decimal("100"), "정상", Decimal("1.0"), 0),
    (Decimal("120"), "경량 초과", Decimal("0.9"), 5),
    (Decimal("150"), "중량 초과", Decimal("0.75"), 10),
    (Decimal("200"), "과중", Decimal("0.6"), 20),
    (None, "한계 초과", Decimal("0.4"), 30),
)


def _is_equipped(item: ItemRecord) -> bool:
    status: Any = item.status
    if isinstance(status, str) and status in {"장착", "장착중"}:
        return True
    if isinstance(status, dict):
        return (
            status.get("equipped") is True
            or status.get("equipment_status") in {"장착", "장착중"}
            or status.get("상태") in {"장착", "장착중"}
        )
    return False


def calculate_encumbrance(
    character: CharacterRecord,
    items: Iterable[ItemRecord],
) -> dict[str, Any]:
    """Calculate carried weight for a character without mutating canonical state.

    Only items both owned and physically held by this character count.
    Explicitly equipped items and items with unknown/non-numeric weight are
    excluded from the sum; unknown weights make the final burden judgement
    indeterminate rather than silently treating them as zero.
    """
    strength = character.core_stats.get("STR")
    if isinstance(strength, bool) or not isinstance(strength, int) or strength < 1:
        return {
            "status": "미확정",
            "capacity_kg": None,
            "carried_weight_kg": None,
            "load_ratio_percent": None,
            "band": "미확정",
            "movement_speed_multiplier": None,
            "movement_speed_penalty_percent": None,
            "agi_penalty": None,
            "counted_item_ids": [],
            "unknown_weight_item_ids": [],
        }

    character_id = character.character_id
    capacity = Decimal(strength) * KG_PER_STRENGTH
    carried = Decimal("0")
    counted_ids: list[str] = []
    unknown_ids: list[str] = []

    for item in items:
        if item.owner_id != character_id or item.holder_id != character_id or _is_equipped(item):
            continue
        try:
            weight = Decimal(str(item.weight))
        except (InvalidOperation, TypeError, ValueError):
            unknown_ids.append(item.item_id)
            continue
        if not weight.is_finite() or weight < 0:
            unknown_ids.append(item.item_id)
            continue
        carried += weight * item.quantity
        counted_ids.append(item.item_id)

    base = {
        "capacity_kg": format(capacity.normalize(), "f"),
        "carried_weight_kg": format(carried.normalize(), "f"),
        "counted_item_ids": counted_ids,
        "unknown_weight_item_ids": unknown_ids,
    }
    if unknown_ids:
        return {
            **base,
            "status": "미확정",
            "load_ratio_percent": None,
            "band": "미확정",
            "movement_speed_multiplier": None,
            "movement_speed_penalty_percent": None,
            "agi_penalty": None,
        }

    ratio = carried / capacity * Decimal("100")
    for upper, band, speed, agi_penalty in _BANDS:
        if upper is None or ratio <= upper:
            return {
                **base,
                "status": "확정",
                "load_ratio_percent": str(ratio.quantize(Decimal("0.1"))),
                "band": band,
                "movement_speed_multiplier": str(speed),
                "movement_speed_penalty_percent": int((Decimal("1") - speed) * 100),
                "agi_penalty": agi_penalty,
            }
    raise AssertionError("encumbrance band table must be exhaustive")


__all__ = ["KG_PER_STRENGTH", "calculate_encumbrance"]
