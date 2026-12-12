"""Server-authoritative player discovery of locally present opportunities."""
from uuid import uuid4

from app.domain.calendar import format_world_datetime
from app.domain.models import GameState
from app.services.npc_autonomy import (
    record_opportunity_acquisition,
    record_opportunity_discovery,
)
from app.services.session import GameSession
from app.services.quest_evidence import attach_quest_evidence_context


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

    def discover(self, opportunity_id: str, *, quest_id: str | None = None, expected_world_tick: int | None = None) -> GameState:
        if not isinstance(opportunity_id, str) or not opportunity_id.strip():
            raise ValueError("opportunity ID is required")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player = state.player
            opportunity = next(
                (item for item in state.opportunities if item.opportunity_id == opportunity_id),
                None,
            )
            if opportunity is None:
                raise ValueError("unknown opportunity")
            location_id = _location_id(player.location)
            if location_id is None:
                raise ValueError("player current location is not resolved")
            # The initial campaign seed explicitly uses this precondition. Any
            # future key needs its own server-side evaluator before use.
            preconditions = (
                {"opportunity_open": True}
                if opportunity.precondition_key == "opportunity_open"
                else {}
            )
            event_id = f"player-opportunity-discovered:{uuid4()}"
            updated = record_opportunity_discovery(
                state,
                opportunity_id=opportunity_id,
                character_id=player.character_id,
                location_id=location_id,
                current_shijin=state.world_tick_shijin,
                preconditions=preconditions,
                discovery_id=f"player-opportunity-discovery:{uuid4()}",
                event_id=event_id,
                occurred_at=format_world_datetime(state.world_tick_shijin),
                source="현장",
            )
            return attach_quest_evidence_context(updated, event_ids=[event_id], quest_id=quest_id, actor_id=player.character_id) if quest_id else updated

        return self._session.apply(transition, expected_world_tick=expected_world_tick)


    def acquire(self, opportunity_id: str, *, quest_id: str | None = None, expected_world_tick: int | None = None) -> GameState:
        """Acquire a personally discovered opportunity and its canonical reward items."""
        if not isinstance(opportunity_id, str) or not opportunity_id.strip():
            raise ValueError("opportunity ID is required")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player = state.player
            opportunity = next(
                (item for item in state.opportunities if item.opportunity_id == opportunity_id),
                None,
            )
            if opportunity is None:
                raise ValueError("unknown opportunity")
            if not any(item.character_id == player.character_id for item in opportunity.discoveries):
                raise ValueError("player must personally discover the opportunity before acquisition")
            location_id = _location_id(player.location)
            if location_id is None:
                raise ValueError("player current location is not resolved")
            preconditions = (
                {"opportunity_open": True}
                if opportunity.precondition_key == "opportunity_open"
                else {}
            )
            event_id = f"player-opportunity-acquired:{uuid4()}"
            updated = record_opportunity_acquisition(
                state,
                opportunity_id=opportunity_id,
                character_id=player.character_id,
                location_id=location_id,
                current_shijin=state.world_tick_shijin,
                preconditions=preconditions,
                acquisition_id=f"player-opportunity-acquisition:{uuid4()}",
                event_id=event_id,
                occurred_at=format_world_datetime(state.world_tick_shijin),
            )
            return attach_quest_evidence_context(updated, event_ids=[event_id], quest_id=quest_id, actor_id=player.character_id) if quest_id else updated

        return self._session.apply(transition, expected_world_tick=expected_world_tick)



__all__ = ["PlayerOpportunityActions"]
