import pytest

from app.services.character_creation import (
    STARTING_BACKGROUNDS,
    available_starting_backgrounds,
    create_initial_campaign,
)


def _create(background_id="wudang_outer_disciple"):
    return create_initial_campaign(
        background_id=background_id,
        ids={
            "character_id": "player-1",
            "martial_art_id": "martial-1",
            "starting_event_id": "event-1",
            "weapon_item_id": "item-weapon-1",
            "clothing_item_id": "item-clothing-1",
        },
        name="테스트 인물",
        age=20,
        gender="남성",
        talent_roll=56,
        core_stat_rolls={"STR": 50, "AGI": 60, "STA": 70, "DUR": 80, "SENSE": 90},
        weapon_affinity_roll=75,
        constitution_roll=701,
        yin_yang_roll=50,
    )


def test_starting_background_catalog_is_public_and_complete():
    choices = available_starting_backgrounds()
    assert len(choices) == len(STARTING_BACKGROUNDS) == 8
    assert {item["background_id"] for item in choices} == set(STARTING_BACKGROUNDS)


def test_campaign_creation_uses_canonical_start_time_and_resolved_rules():
    state = _create()
    player = state.player
    assert state.world_tick_shijin == 0
    assert player.name == "테스트 인물"
    assert player.talent == "수재"
    assert player.core_stats == {
        "STR": 50, "AGI": 60, "STA": 70, "DUR": 80, "SENSE": 90
    }
    assert player.realm == "삼류"
    assert player.realm_stage == "초입"
    assert player.max_hp == 240
    assert player.hp == 240
    assert player.max_mp == 90
    assert player.mp == 90
    assert player.constitution == {
        "rarity": "희귀", "roll": 701, "subtype": None, "effect_status": "미확정"
    }
    assert player.yin_yang["type"] == "편음"
    assert player.yin_yang["effect_status"] == "미확정"
    assert player.meridians_dantian["meridian_capacity"] == 10
    assert player.meridians_dantian["dantian_capacity"] == 10


def test_starting_items_have_owner_holder_and_one_acquisition_event():
    state = _create()
    player_id = state.player.character_id
    assert len(state.items) == 2
    assert len(state.events) == 1
    event_id = state.events[0].event_id
    assert {item.acquisition_event_id for item in state.items} == {event_id}
    assert all(item.owner_id == player_id and item.holder_id == player_id for item in state.items)
    assert all(item.quantity == 1 for item in state.items)


@pytest.mark.parametrize("background_id", sorted(STARTING_BACKGROUNDS))
def test_each_background_creates_a_valid_basic_starting_package(background_id):
    state = _create(background_id)
    background = STARTING_BACKGROUNDS[background_id]
    assert state.player.origin["background_id"] == background_id
    assert state.player.faction == background.faction
    assert state.player.location["place"] == background.location
    assert state.player.weapon_affinity.weapon_type == background.weapon_type
    assert state.player.currency_wen == background.currency_wen
    assert state.player.martial_arts[0].grade == "기본"
    assert state.player.martial_arts[0].techniques == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"background_id": "not-a-background"},
        {"name": "   "},
        {"age": True},
        {"gender": ""},
        {"ids": {"character_id": "same", "martial_art_id": "same",
                 "starting_event_id": "event-1", "weapon_item_id": "item-1",
                 "clothing_item_id": "item-2"}},
        {"constitution_roll": 1001},
        {"yin_yang_roll": 101},
        {"weapon_affinity_roll": 101},
    ],
)
def test_campaign_creation_rejects_invalid_inputs(overrides):
    arguments = {
        "background_id": "wudang_outer_disciple",
        "ids": {
            "character_id": "player-1",
            "martial_art_id": "martial-1",
            "starting_event_id": "event-1",
            "weapon_item_id": "item-weapon-1",
            "clothing_item_id": "item-clothing-1",
        },
        "name": "테스트 인물",
        "age": 20,
        "gender": "남성",
        "talent_roll": 56,
        "core_stat_rolls": {"STR": 50, "AGI": 60, "STA": 70, "DUR": 80, "SENSE": 90},
        "weapon_affinity_roll": 75,
        "constitution_roll": 701,
        "yin_yang_roll": 50,
    }
    arguments.update(overrides)
    with pytest.raises((ValueError, TypeError)):
        create_initial_campaign(**arguments)
