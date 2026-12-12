from decimal import Decimal

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.domain.npc_models import NpcScheduleRecord, TravelRouteRecord, TravelSegmentRecord
from app.services.world_clock import advance_world_time_on_canonical_calendar


def test_canonical_clock_runs_scheduled_npc_travel_and_updates_location_at_arrival():
    route = TravelRouteRecord(
        route_id="route-start-to-destination",
        origin_location_id="starting-place",
        destination_location_id="destination-place",
        segments=[
            TravelSegmentRecord(
                origin_location_id="starting-place",
                destination_location_id="destination-place",
                distance_li=Decimal("80"),
                travel_time_shijin=2,
                travel_mode="도보",
            )
        ],
    )
    schedule = NpcScheduleRecord(
        schedule_id="scheduled-travel",
        npc_id="traveler",
        due_at_shijin=1,
        action_type="travel",
        target_id=route.route_id,
        precondition_key="npc_ready",
        execution_id="travel-execution",
        event_id="travel-start-event",
        result_id="travel-record",
    )
    initial = GameState(
        player=CharacterRecord(
            character_id="player",
            name="주인공",
            location="destination-place",
            hp=100,
        ),
        npcs=[
            CharacterRecord(
                character_id="traveler",
                name="여행하는 NPC",
                location="starting-place",
                hp=100,
            )
        ],
        events=[
            EventRecord(
                event_id="initial-event",
                occurred_at="서기 900년 1월 1일 자시",
                event_type="초기 사건",
            )
        ],
        travel_routes=[route],
        npc_schedules=[schedule],
    )

    advanced = advance_world_time_on_canonical_calendar(
        initial,
        elapsed_shijin=3,
        world_preconditions_by_tick={1: {"npc_ready": True}},
    )

    assert advanced.world_tick_shijin == 3
    assert advanced.world_state["last_known_shijin"] == 3
    assert advanced.world_state["last_known_datetime"] == "서기 900년 1월 2일 묘시"
    assert advanced.npc_schedules[0].status == "executed"
    assert advanced.schedule_executions[0].executed_at_shijin == 1
    assert advanced.npc_travels[0].elapsed_shijin == 2
    assert advanced.npc_travels[0].status == "도착"
    assert advanced.npcs[0].location == "destination-place"


def test_canonical_clock_zero_elapsed_does_not_mutate_world_or_npc_state():
    initial = GameState(
        world_tick_shijin=4,
        world_state={"existing_marker": "preserve"},
        npcs=[
            CharacterRecord(
                character_id="traveler",
                name="대기 중인 NPC",
                location="starting-place",
                hp=100,
            )
        ],
    )

    unchanged = advance_world_time_on_canonical_calendar(
        initial,
        elapsed_shijin=0,
        world_preconditions_by_tick={},
    )

    assert unchanged == initial
