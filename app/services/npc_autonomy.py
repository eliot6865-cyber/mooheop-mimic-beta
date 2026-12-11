"""Deterministic NPC travel, message delivery, and opportunity state services.

All IDs, route estimates, event times, and precondition outcomes are supplied
by the caller. These services do not generate IDs or invent travel speeds.
"""
from decimal import Decimal

from app.domain.models import EventRecord, GameState
from app.domain.npc_models import (
    InformationRecord,
    NpcMessageRecord,
    NpcTravelRecord,
    OpportunityAcquisitionRecord,
    OpportunityDiscoveryRecord,
    TravelRouteRecord,
    calculate_travel_progress,
)


def _replace_state(state: GameState, **updates) -> GameState:
    payload = state.model_dump()
    payload.update(updates)
    return GameState.model_validate(payload)


def _location_id(location) -> str | None:
    if isinstance(location, str):
        return location
    if isinstance(location, dict):
        value = location.get("location_id")
        if isinstance(value, str):
            return value
    return None


def _event_exists(state: GameState, event_id: str) -> bool:
    return any(event.event_id == event_id for event in state.events)


def start_npc_travel(
    state: GameState,
    *,
    npc_id: str,
    route_id: str,
    travel_id: str,
    event_id: str,
    occurred_at: str,
    started_at_shijin: int,
) -> GameState:
    """Start a route-backed trip; the travel record persists independently of schedules."""
    npc = next((item for item in state.npcs if item.character_id == npc_id), None)
    if npc is None:
        raise ValueError("unknown NPC")
    route = next((item for item in state.travel_routes if item.route_id == route_id), None)
    if route is None:
        raise ValueError("unknown travel route")
    if _location_id(npc.location) != route.origin_location_id:
        raise ValueError("NPC is not at the route origin")
    if any(item.npc_id == npc_id and item.status == "이동중" for item in state.npc_travels):
        raise ValueError("NPC is already moving")
    if _event_exists(state, event_id):
        raise ValueError("duplicate event_id")

    travel = NpcTravelRecord(
        travel_id=travel_id,
        npc_id=npc_id,
        route_id=route_id,
        started_at_shijin=started_at_shijin,
        elapsed_shijin=0,
        current_location_id=route.origin_location_id,
        distance_traveled_li=Decimal("0"),
        status="이동중",
    )
    event = EventRecord(
        event_id=event_id,
        occurred_at=occurred_at,
        location=route.origin_location_id,
        cause="NPC 자율 이동 시작",
        related_entities=[npc_id, route_id],
        event_type="NPC 이동 시작",
        result="이동중",
    )
    return _replace_state(
        state,
        npc_travels=[*state.npc_travels, travel],
        events=[*state.events, event],
    )


def advance_npc_travel_record(
    travel: NpcTravelRecord,
    route: TravelRouteRecord,
    elapsed_shijin_delta: int,
) -> NpcTravelRecord:
    if isinstance(elapsed_shijin_delta, bool) or not isinstance(elapsed_shijin_delta, int) or elapsed_shijin_delta < 0:
        raise ValueError("elapsed_shijin_delta must be a non-negative integer")
    if route.route_id != travel.route_id:
        raise ValueError("travel record and route ID do not match")
    if travel.status != "이동중" or elapsed_shijin_delta == 0:
        return travel
    elapsed = min(
        route.total_travel_time_shijin,
        travel.elapsed_shijin + elapsed_shijin_delta,
    )
    location, distance, status = calculate_travel_progress(route, elapsed)
    return NpcTravelRecord(
        travel_id=travel.travel_id,
        npc_id=travel.npc_id,
        route_id=travel.route_id,
        started_at_shijin=travel.started_at_shijin,
        elapsed_shijin=elapsed,
        current_location_id=location,
        distance_traveled_li=distance,
        status=status,
    )


def advance_npc_travels(state: GameState, elapsed_shijin_delta: int) -> GameState:
    """Advance every active trip, even if its original schedule no longer exists."""
    if isinstance(elapsed_shijin_delta, bool) or not isinstance(elapsed_shijin_delta, int) or elapsed_shijin_delta < 0:
        raise ValueError("elapsed_shijin_delta must be a non-negative integer")
    routes = {route.route_id: route for route in state.travel_routes}
    npc_by_id = {npc.character_id: npc for npc in state.npcs}
    updated_travels = []
    updated_npcs = list(state.npcs)
    for travel in state.npc_travels:
        route = routes.get(travel.route_id)
        if route is None:
            raise ValueError(f"missing route for travel {travel.travel_id}")
        updated = advance_npc_travel_record(travel, route, elapsed_shijin_delta)
        updated_travels.append(updated)
        if updated.current_location_id != _location_id(npc_by_id[updated.npc_id].location):
            index = next(i for i, npc in enumerate(updated_npcs) if npc.character_id == updated.npc_id)
            updated_npcs[index] = updated_npcs[index].model_copy(
                update={"location": updated.current_location_id}
            )
    return _replace_state(state, npc_travels=updated_travels, npcs=updated_npcs)


def deliver_due_npc_messages(state: GameState, current_shijin: int) -> GameState:
    """Deliver only sent messages whose physical route duration has elapsed."""
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int) or current_shijin < 0:
        raise ValueError("current_shijin must be a non-negative integer")
    info_by_id = {info.information_id: info for info in state.information}
    updated_information = list(state.information)
    updated_messages = []
    for message in state.npc_messages:
        if not message.sent or message.delivered_at_shijin is not None or message.arrival_at_shijin > current_shijin:
            updated_messages.append(message)
            continue
        for information_id in message.information_ids:
            info = info_by_id.get(information_id)
            if info is None or info.visibility != "공개" or message.sender_id not in info.known_by:
                raise ValueError("message contains information the sender cannot publicly transmit")
            if message.recipient_id not in info.known_by:
                replacement = InformationRecord(
                    **{
                        **info.model_dump(),
                        "known_by": [*info.known_by, message.recipient_id],
                    }
                )
                index = next(i for i, item in enumerate(updated_information) if item.information_id == information_id)
                updated_information[index] = replacement
                info_by_id[information_id] = replacement
        updated_messages.append(
            NpcMessageRecord(
                **{
                    **message.model_dump(),
                    "delivered_at_shijin": message.arrival_at_shijin,
                }
            )
        )
    return _replace_state(
        state,
        information=updated_information,
        npc_messages=updated_messages,
    )


def _require_opportunity_conditions(
    opportunity,
    *,
    current_shijin: int,
    location_id: str,
    preconditions: dict[str, bool],
) -> None:
    if current_shijin < opportunity.available_from_shijin:
        raise ValueError("opportunity is not available yet")
    if opportunity.expires_at_shijin is not None and current_shijin >= opportunity.expires_at_shijin:
        raise ValueError("opportunity has expired")
    if location_id != opportunity.location_id:
        raise ValueError("character is not at the opportunity location")
    if preconditions.get(opportunity.precondition_key) is not True:
        raise ValueError("opportunity precondition is not explicitly true")


def record_opportunity_discovery(
    state: GameState,
    *,
    opportunity_id: str,
    character_id: str,
    location_id: str,
    current_shijin: int,
    preconditions: dict[str, bool],
    discovery_id: str,
    event_id: str,
    occurred_at: str,
    source: str = "현장",
) -> GameState:
    if any(travel.npc_id == character_id and travel.status == "이동중" for travel in state.npc_travels):
        raise ValueError("a moving NPC cannot discover an opportunity")
    opportunity = next((item for item in state.opportunities if item.opportunity_id == opportunity_id), None)
    if opportunity is None:
        raise ValueError("unknown opportunity")
    actor = next(
        (character for character in ([state.player] if state.player else []) + state.npcs
         if character.character_id == character_id),
        None,
    )
    if actor is None:
        raise ValueError("unknown discovering character")
    if _location_id(actor.location) != location_id:
        raise ValueError("supplied location does not match the character's saved location")
    if opportunity.acquisition is not None:
        raise ValueError("opportunity has already been acquired")
    if any(item.character_id == character_id for item in opportunity.discoveries):
        raise ValueError("character has already discovered this opportunity")
    _require_opportunity_conditions(
        opportunity,
        current_shijin=current_shijin,
        location_id=location_id,
        preconditions=preconditions,
    )
    if _event_exists(state, event_id):
        raise ValueError("duplicate event_id")
    discovery = OpportunityDiscoveryRecord(
        discovery_id=discovery_id,
        character_id=character_id,
        discovered_at_shijin=current_shijin,
        event_id=event_id,
        source=source,
    )
    event = EventRecord(
        event_id=event_id,
        occurred_at=occurred_at,
        location=location_id,
        cause="기연 탐색",
        related_entities=[character_id, opportunity_id],
        event_type="기연 발견",
        result="발견",
    )
    updated_opportunities = [
        OpportunityRecord(
            **{
                **item.model_dump(),
                "discoveries": [*item.discoveries, discovery],
            }
        ) if item.opportunity_id == opportunity_id else item
        for item in state.opportunities
    ]
    return _replace_state(
        state,
        opportunities=updated_opportunities,
        events=[*state.events, event],
    )


def record_opportunity_acquisition(
    state: GameState,
    *,
    opportunity_id: str,
    character_id: str,
    location_id: str,
    current_shijin: int,
    preconditions: dict[str, bool],
    acquisition_id: str,
    event_id: str,
    occurred_at: str,
) -> GameState:
    if any(travel.npc_id == character_id and travel.status == "이동중" for travel in state.npc_travels):
        raise ValueError("a moving NPC cannot acquire an opportunity")
    opportunity = next((item for item in state.opportunities if item.opportunity_id == opportunity_id), None)
    if opportunity is None:
        raise ValueError("unknown opportunity")
    actor = next(
        (character for character in ([state.player] if state.player else []) + state.npcs
         if character.character_id == character_id),
        None,
    )
    if actor is None:
        raise ValueError("unknown acquiring character")
    if _location_id(actor.location) != location_id:
        raise ValueError("supplied location does not match the character's saved location")
    if opportunity.acquisition is not None:
        raise ValueError("opportunity has already been acquired")
    _require_opportunity_conditions(
        opportunity,
        current_shijin=current_shijin,
        location_id=location_id,
        preconditions=preconditions,
    )
    has_direct_discovery = any(
        discovery.character_id == character_id for discovery in opportunity.discoveries
    )
    has_public_knowledge = any(
        info.subject_id == opportunity_id
        and info.visibility == "공개"
        and character_id in info.known_by
        for info in state.information
    )
    if not (has_direct_discovery or has_public_knowledge):
        raise ValueError("character has neither discovered nor received public information about the opportunity")
    if _event_exists(state, event_id):
        raise ValueError("duplicate event_id")
    acquisition = OpportunityAcquisitionRecord(
        acquisition_id=acquisition_id,
        character_id=character_id,
        acquired_at_shijin=current_shijin,
        event_id=event_id,
    )
    event = EventRecord(
        event_id=event_id,
        occurred_at=occurred_at,
        location=location_id,
        cause="기연 획득",
        related_entities=[character_id, opportunity_id],
        event_type="기연 획득",
        result="획득",
    )
    updated_opportunities = [
        OpportunityRecord(
            **{
                **item.model_dump(),
                "acquisition": acquisition,
            }
        ) if item.opportunity_id == opportunity_id else item
        for item in state.opportunities
    ]
    return _replace_state(
        state,
        opportunities=updated_opportunities,
        events=[*state.events, event],
    )


__all__ = [
    "advance_npc_travel_record",
    "advance_npc_travels",
    "deliver_due_npc_messages",
    "record_opportunity_acquisition",
    "record_opportunity_discovery",
    "start_npc_travel",
]
