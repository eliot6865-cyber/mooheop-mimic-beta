"""Player-bound information transmission over a trusted GameSession."""

from app.domain.models import EventRecord, GameState
from app.services.information import transmit_information
from app.services.session import GameSession


class PlayerInformationActions:
    """Share only information already known by the active player."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def transmit(
        self,
        recipient_id: str,
        *,
        transmission_id: str,
        source_information_id: str,
        mode: str,
        event: EventRecord,
        occurred_at: str,
        resulting_information_id: str | None = None,
        transmitted_summary: str | None = None,
        recipient_belief: str = "보류",
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Transmit from the session player using the canonical information service."""
        if not isinstance(event, EventRecord):
            raise TypeError("event must be a validated EventRecord")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            return transmit_information(
                state,
                transmission_id=transmission_id,
                source_information_id=source_information_id,
                sender_id=state.player.character_id,
                recipient_id=recipient_id,
                mode=mode,
                event_id=event.event_id,
                occurred_at=occurred_at,
                current_shijin=state.world_tick_shijin,
                resulting_information_id=resulting_information_id,
                transmitted_summary=transmitted_summary,
                recipient_belief=recipient_belief,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerInformationActions"]
