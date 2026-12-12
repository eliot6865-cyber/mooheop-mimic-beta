"""NPC death, family succession, and inheritance invariants."""

import pytest

from app.domain.calendar import format_world_datetime
from app.domain.life_models import FamilyRecord, MarriageRecord, ParentChildRecord
from app.domain.models import CharacterRecord, EventRecord, GameState, ItemRecord
from app.domain.npc_models import NpcTravelRecord, TravelRouteRecord, TravelSegmentRecord
from app.services.inventory import record_item_acquisition
from app.services.life import advance_character_ages, record_npc_death
from app.services.npc_autonomy import advance_npc_travels


def death_fixture(*, include_heir=True, currency_wen=1200, include_item=True):
    head = CharacterRecord(
        character_id="npc-head",
        name="이안",
        age=50,
        birth_tick=0,
        hp=100,
        max_hp=100,
        currency_wen=currency_wen,
        location="장원",
    )
    npcs = [head]
    member_ids = ["npc-head"]
    marriages = []
    parent_child = []
    events = []
    if include_heir:
        spouse = CharacterRecord(
            character_id="npc-spouse",
            name="서린",
            age=46,
            birth_tick=None,
            hp=100,
            max_hp=100,
            location="장원",
        )
        child = CharacterRecord(
            character_id="npc-child",
            name="이청",
            age=0,
            birth_tick=0,
            hp=100,
            max_hp=100,
            location="장원",
        )
        npcs.extend([spouse, child])
        member_ids.extend(["npc-spouse", "npc-child"])
        marriages.append(
            MarriageRecord(
                marriage_id="marriage-head-spouse",
                partner_ids=["npc-head", "npc-spouse"],
                married_at_shijin=0,
                event_id="marriage-event",
                status="혼인",
            )
        )
        parent_child.append(
            ParentChildRecord(
                relation_id="head-child-relation",
                parent_ids=["npc-head", "npc-spouse"],
                child_id="npc-child",
                born_at_shijin=0,
                event_id="birth-event",
            )
        )
        events.extend([
            EventRecord(
                event_id="marriage-event",
                occurred_at=format_world_datetime(0),
                location="장원",
                cause="혼인",
                related_entities=["npc-head", "npc-spouse"],
                event_type="혼인",
                result="혼인 성립",
            ),
            EventRecord(
                event_id="birth-event",
                occurred_at=format_world_datetime(0),
                location="장원",
                cause="자녀 출생",
                related_entities=["npc-head", "npc-spouse", "npc-child"],
                event_type="출생",
                result="출생",
            ),
        ])
    family = FamilyRecord(
        family_id="family-head",
        name="이안 가문",
        member_ids=member_ids,
        founder_id="npc-head",
        head_id="npc-head",
        established_at_shijin=0,
        marriages=marriages,
        parent_child=parent_child,
    )
    state = GameState(
        npcs=npcs,
        families=[family],
        events=events,
    )
    if include_item:
        item = ItemRecord(
            item_id="head-sword",
            category="무기",
            name="가주검",
            quantity=1,
            weight="미확인",
            owner_id="npc-head",
            holder_id="npc-head",
            current_location="장원",
            source="가문 소유",
            acquisition_event_id="item-acquired",
        )
        acquisition_event = EventRecord(
            event_id="item-acquired",
            occurred_at=format_world_datetime(0),
            location="장원",
            cause="가문 무기 취득",
            related_entities=["npc-head", "head-sword"],
            event_type="물품 취득",
            result="취득",
        )
        state = record_item_acquisition(
            state,
            item=item,
            event=acquisition_event,
        )
    return state


def death_event(state, *, cause="노환", event_id="head-death"):
    npc = next(item for item in state.npcs if item.character_id == "npc-head")
    return EventRecord(
        event_id=event_id,
        occurred_at=format_world_datetime(state.world_tick_shijin),
        location=npc.location,
        cause="NPC 사망",
        related_entities=["npc-head"],
        event_type="사망",
        result=cause,
    )


def test_npc_death_succeeds_family_head_and_inherits_items_and_currency():
    state = death_fixture()
    result = record_npc_death(
        state,
        death_id="death-head",
        character_id="npc-head",
        cause="노환",
        event=death_event(state),
        current_shijin=0,
    )

    deceased = next(item for item in result.npcs if item.character_id == "npc-head")
    heir = next(item for item in result.npcs if item.character_id == "npc-child")
    family = result.families[0]
    item = result.items[0]

    assert deceased.hp == 0
    assert deceased.life_status["status"] == "사망"
    assert result.deaths[0].inherited_by == "npc-child"
    assert family.head_id == "npc-child"
    assert family.succession_history[-1].successor_id == "npc-child"
    assert family.marriages[0].status == "사별"
    assert family.marriages[0].ended_at_shijin == 0
    assert family.marriages[0].ended_event_id == "death-head:widowhood:marriage-head-spouse"
    assert any(event.event_type == "사별" for event in result.events)
    assert item.owner_id == "npc-child"
    assert item.holder_id == "npc-child"
    assert heir.currency_wen == 1200
    assert deceased.currency_wen == 0
    assert any(event.event_type == "사망" for event in result.events)
    assert any(event.result == "상속" for event in result.events)


def test_npc_death_without_heirs_keeps_estate_and_family_head_recorded():
    state = death_fixture(include_heir=False)
    result = record_npc_death(
        state,
        death_id="death-head-no-heir",
        character_id="npc-head",
        cause="사고",
        event=death_event(state, cause="사고"),
        current_shijin=0,
    )

    deceased = next(item for item in result.npcs if item.character_id == "npc-head")
    assert result.deaths[0].inherited_by is None
    assert result.families[0].head_id == "npc-head"
    assert deceased.currency_wen == 1200
    assert result.items[0].owner_id == "npc-head"
    assert result.families[0].succession_history == []


def test_npc_death_rejects_duplicate_death_records():
    state = death_fixture(include_item=False, currency_wen=0)
    dead = record_npc_death(
        state,
        death_id="death-head",
        character_id="npc-head",
        cause="질병",
        event=death_event(state, cause="질병"),
        current_shijin=0,
    )
    with pytest.raises(ValueError, match="already has a death record|already deceased"):
        record_npc_death(
            dead,
            death_id="death-head-again",
            character_id="npc-head",
            cause="질병",
            event=death_event(dead, cause="질병", event_id="death-event-2"),
            current_shijin=0,
        )


def test_dead_npc_does_not_continue_aging_after_world_clock_advances():
    state = death_fixture(include_item=False, currency_wen=0)
    dead = record_npc_death(
        state,
        death_id="death-head",
        character_id="npc-head",
        cause="노환",
        event=death_event(state),
        current_shijin=0,
    )
    later = GameState.model_validate({
        **dead.model_dump(),
        "world_tick_shijin": 4380,
    })

    advanced = advance_character_ages(
        later,
        current_shijin=4380,
        occurred_at=format_world_datetime(4380),
    )

    deceased = next(item for item in advanced.npcs if item.character_id == "npc-head")
    assert deceased.age == 50
    assert deceased.life_status["status"] == "사망"



def test_npc_death_stops_active_travel_and_dead_traveler_never_moves_again():
    state = GameState(
        npcs=[
            CharacterRecord(
                character_id="traveler", name="길 위의 무인", hp=100, max_hp=100,
                location="장안",
            )
        ],
        travel_routes=[
            TravelRouteRecord(
                route_id="route-death",
                origin_location_id="장안",
                destination_location_id="낙양",
                segments=[
                    TravelSegmentRecord(
                        origin_location_id="장안",
                        destination_location_id="낙양",
                        distance_li="10",
                        travel_time_shijin=10,
                        travel_mode="도보",
                    )
                ],
            )
        ],
        npc_travels=[
            NpcTravelRecord(
                travel_id="travel-death",
                npc_id="traveler",
                route_id="route-death",
                started_at_shijin=0,
                elapsed_shijin=0,
                current_location_id="장안",
                distance_traveled_li="0",
                status="이동중",
            )
        ],
        world_tick_shijin=0,
    )
    dead = record_npc_death(
        state, death_id="death-traveler", character_id="traveler",
        cause="사고",
        event=EventRecord(
            event_id="traveler-death-event",
            occurred_at=format_world_datetime(0),
            location="장안", cause="사고", related_entities=["traveler"],
            event_type="사망", result="사고",
        ),
        current_shijin=0,
    )
    assert dead.npc_travels[0].status == "중단"
    tampered_travel = dead.npc_travels[0].model_copy(update={"status": "이동중"}).model_dump()
    with pytest.raises(ValueError, match="cannot have active travel"):
        GameState.model_validate({
            **dead.model_dump(),
            "npc_travels": [tampered_travel],
        })
    later = advance_npc_travels(dead, 5)
    assert later.npc_travels[0].status == "중단"
    assert later.npc_travels[0].elapsed_shijin == 0
    assert next(npc for npc in later.npcs if npc.character_id == "traveler").location == "장안"



def test_game_state_rejects_widowhood_without_deceased_partner():
    state = death_fixture()
    marriage = state.families[0].marriages[0]
    from app.services.family import end_marriage
    with pytest.raises(ValueError, match="widowhood requires a recorded death"):
        end_marriage(
            state,
            family_id="family-head",
            marriage_id=marriage.marriage_id,
            status="사별",
            event=EventRecord(
                event_id="false-widowhood",
                occurred_at=format_world_datetime(0),
                location="장원",
                cause="사별",
                related_entities=marriage.partner_ids,
                event_type="사별",
                result="사별",
            ),
            current_shijin=0,
        )


def test_game_state_rejects_active_marriage_with_deceased_partner():
    state = death_fixture()
    dead = record_npc_death(
        state,
        death_id="death-active-marriage",
        character_id="npc-head",
        cause="노환",
        event=death_event(state, event_id="active-marriage-death"),
        current_shijin=0,
    )
    family = dead.families[0]
    tampered_family = family.model_copy(update={
        "marriages": [
            family.marriages[0].model_copy(update={
                "status": "혼인",
                "ended_at_shijin": None,
                "ended_event_id": None,
            })
        ]
    }).model_dump()
    with pytest.raises(ValueError, match="active marriage includes a deceased partner"):
        GameState.model_validate({
            **dead.model_dump(),
            "families": [tampered_family],
        })



def test_game_state_rejects_widowhood_when_partner_death_record_is_removed():
    state = death_fixture()
    dead = record_npc_death(
        state,
        death_id="death-widowhood-ledger",
        character_id="npc-head",
        cause="노환",
        event=death_event(state, event_id="widowhood-death-event"),
        current_shijin=0,
    )
    with pytest.raises(ValueError, match="widowhood has no deceased partner"):
        GameState.model_validate({
            **dead.model_dump(),
            "deaths": [],
        })



def test_game_state_rejects_death_record_inheritor_outside_deceased_family():
    state = death_fixture()
    state = GameState.model_validate({
        **state.model_dump(),
        "npcs": [
            *state.npcs,
            CharacterRecord(
                character_id="unrelated",
                name="무관한 인물",
                hp=100,
                max_hp=100,
                location="장원",
            ).model_dump(),
        ],
    })
    dead = record_npc_death(
        state,
        death_id="death-wrong-heir",
        character_id="npc-head",
        cause="노환",
        event=death_event(state, event_id="wrong-heir-death-event"),
        current_shijin=0,
    )
    tampered_death = dead.deaths[0].model_copy(update={
        "inherited_by": "unrelated",
    }).model_dump()
    with pytest.raises(ValueError, match="invalid inheritance recipient"):
        GameState.model_validate({
            **dead.model_dump(),
            "deaths": [tampered_death],
        })
