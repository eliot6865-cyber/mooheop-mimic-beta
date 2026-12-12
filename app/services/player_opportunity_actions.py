"""Server-authoritative player discovery of locally present opportunities."""
from uuid import uuid4

from app.domain.calendar import format_world_datetime
from app.domain.models import EventRecord, GameState
from app.domain.npc_models import OpportunityDiscoveryRecord
from app.services.session import GameSession


def _location_id(location) -> str | None:
    if isinstance(location, str):
        return location
    if isinstance(location, dict):
        value = location.get("location_id")
        return value if isinstance(value, str) else None
    return None


class PlayerOpportunityActions:
    """Record only a player's own on-site discovery; never reveal hidden rewards."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def discover(self, opportunity_id: str, *, expected_world_tick: int | None = None) -> GameState:
        if not isinstance(opportunity_id, str) or not opportunity_id.strip():
            raise ValueError("opportunity ID is required")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player = state.player
            opportunity_index = next(
                (index for index, item in enumerate(state.opportunities)
                 if item.opportunity_id == opportunity_id),
                None,
            )
            if opportunity_index is None:
                raise ValueError("unknown opportunity")
            opportunity = state.opportunities[opportunity_index]
            if opportunity.precondition_key != "opportunity_open":
                raise ValueError("opportunity has an unsupported discovery precondition")
            if state.world_tick_shijin < opportunity.available_from_shijin:
                raise ValueError("opportunity is not available yet")
            if opportunity.expires_at_shijin is not None and state.world_tick_shijin >= opportunity.expires_at_shijin:
                raise ValueError("opportunity has expired")
            if opportunity.acquisition is not None:
                raise ValueError("opportunity has already been acquired")
            if _location_id(player.location) != opportunity.location_id:
                raise ValueError("player must be physically present at the opportunity location")
            if any(item.character_id == player.character_id for item in opportunity.discoveries):
                raise ValueError("player has already discovered this opportunity")

            discovery_id = f"player-opportunity-discovery:{uuid4()}"
            event_id = f"player-opportunity-discovered:{uuid4()}"
            discovery = OpportunityDiscoveryRecord(
                discovery_id=discovery_id,
                character_id=player.character_id,
                discovered_at_shijin=state.world_tick_shijin,
                event_id=event_id,
                source="현장",
            )
            changed_opportunity = opportunity.model_copy(update={
                "discoveries": [*opportunity.discoveries, discovery],
            })
            opportunities = list(state.opportunities)
            opportunities[opportunity_index] = changed_opportunity
            event = EventRecord(
                event_id=event_id,
                occurred_at=format_world_datetime(state.world_tick_shijin),
                location=opportunity.location_id,
                cause="플레이어가 현장에서 기연의 존재를 확인함",
                related_entities=[player.character_id, opportunity_id, discovery_id],
                event_type="기연 현장 발견",
                conditions=[{
                    "opportunity_id": opportunity_id,
                    "discovery_id": discovery_id,
                    "source": "현장",
                    "precondition_key": opportunity.precondition_key,
                }],
                result="발견",
            )
            return GameState.model_validate({
                **state.model_dump(),
                "opportunities": [item.model_dump() for item in opportunities],
                "events": [*state.events, event.model_dump()],
            })

        return self._session.apply(transition, expected_world_tick=expected_world_tick)


__all__ = ["PlayerOpportunityActions"]
