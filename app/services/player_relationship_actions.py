"""Player-bound relationship updates over a trusted GameSession."""

from typing import Any

from app.domain.models import EventRecord, GameState
from app.services.relationships import record_relationship_change
from app.services.session import GameSession


class PlayerRelationshipActions:
    """Apply an explicitly evaluated relationship change from the session player."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def record_change(
        self,
        target_id: str,
        *,
        changes: dict[str, Any],
        event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Record only the player's directed assessment of a known character."""
        if not isinstance(event, EventRecord):
            raise TypeError("event must be a validated EventRecord")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player_id = state.player.character_id
            if target_id == player_id:
                raise ValueError("player cannot record a relationship with themselves")
            return record_relationship_change(
                state,
                subject_id=player_id,
                target_id=target_id,
                changes=changes,
                event=event,
                current_shijin=state.world_tick_shijin,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerRelationshipActions"]
