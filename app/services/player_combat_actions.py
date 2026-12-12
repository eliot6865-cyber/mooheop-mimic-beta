"""Player-bound combat setup over a trusted GameSession.

Combat start is session-bound. Attack resolution is deliberately not exposed here:
it requires a trusted server-side dice authority and a defined defender response.
"""
from app.domain.models import GameState
from app.services.combat import start_combat_encounter
from app.services.session import GameSession


class PlayerCombatActions:
    """Expose combat setup only when the active player is a participant."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def start_encounter(
        self,
        *,
        encounter_id: str,
        participant_ids: list[str],
        turn_order: list[str] | None = None,
        initiative_rolls: dict[str, int] | None = None,
        location_id: str,
        occurred_at: str,
        expected_world_tick: int | None = None,
    ) -> GameState:
        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            if state.player.character_id not in participant_ids:
                raise ValueError("the active player must participate in the encounter")
            return start_combat_encounter(
                state,
                encounter_id=encounter_id,
                participant_ids=participant_ids,
                turn_order=turn_order,
                initiative_rolls=initiative_rolls,
                location_id=location_id,
                occurred_at=occurred_at,
                current_shijin=state.world_tick_shijin,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerCombatActions"]
