from decimal import Decimal

from app.domain.models import CharacterRecord, ItemRecord
from app.services.encumbrance import calculate_encumbrance


def character(strength=20):
    return CharacterRecord(
        character_id="p",
        name="주인공",
        core_stats={"STR": strength, "AGI": 30, "STA": 30, "DUR": 30, "SENSE": 30},
    )


def item(item_id, weight, quantity=1, owner="p", holder="p", status=None):
    return ItemRecord(
        item_id=item_id,
        category="물품",
        name=item_id,
        quantity=quantity,
        weight=weight,
        owner_id=owner,
        holder_id=holder,
        current_location="장안",
        status=status,
        acquisition_event_id=f"acq-{item_id}",
    )


def test_carry_capacity_is_half_kilogram_per_strength():
    result = calculate_encumbrance(character(20), [])
    assert result["capacity_kg"] == "10"
    assert result["carried_weight_kg"] == "0"
    assert result["band"] == "정상"
    assert result["agi_penalty"] == 0


def test_only_owned_held_unequipped_items_contribute_to_carried_weight():
    result = calculate_encumbrance(character(), [
        item("counted", Decimal("2.5"), quantity=2),
        item("stored", 100, owner="p", holder="npc"),
        item("borrowed", 100, owner="npc", holder="p"),
        item("equipped", 100, status={"equipped": True}),
    ])
    assert result["carried_weight_kg"] == "5"
    assert result["counted_item_ids"] == ["counted"]
    assert result["band"] == "정상"


def test_overweight_bands_apply_speed_and_agility_penalties():
    light = calculate_encumbrance(character(), [item("light", Decimal("11.5"))])
    assert light["band"] == "경량 초과"
    assert light["movement_speed_multiplier"] == "0.9"
    assert light["agi_penalty"] == 5

    medium = calculate_encumbrance(character(), [item("medium", 13)])
    assert medium["band"] == "중량 초과"
    assert medium["movement_speed_multiplier"] == "0.75"
    assert medium["agi_penalty"] == 10

    heavy = calculate_encumbrance(character(), [item("heavy", 18)])
    assert heavy["band"] == "과중"
    assert heavy["movement_speed_multiplier"] == "0.6"
    assert heavy["agi_penalty"] == 20

    extreme = calculate_encumbrance(character(), [item("extreme", 21)])
    assert extreme["band"] == "한계 초과"
    assert extreme["movement_speed_multiplier"] == "0.4"
    assert extreme["agi_penalty"] == 30


def test_unknown_weight_prevents_false_clear_encumbrance_result():
    result = calculate_encumbrance(character(), [item("unknown", "미확인")])
    assert result["status"] == "미확정"
    assert result["band"] == "미확정"
    assert result["agi_penalty"] is None
    assert result["unknown_weight_item_ids"] == ["unknown"]


def test_equipped_item_string_status_is_excluded():
    result = calculate_encumbrance(character(), [item("sword", 20, status="장착")])
    assert result["carried_weight_kg"] == "0"
    assert result["band"] == "정상"
