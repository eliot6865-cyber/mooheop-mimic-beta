"""Player-bound quest actions over a trusted GameSession.

This adapter deliberately accepts no character_id from the caller: all quest
participation is performed as the player attached to the supplied session.
It is an internal service boundary, not an authenticated HTTP endpoint.
"""
from app.domain.models import GameState
from app.services.quests import (
    accept_quest as accept_quest_in_state,
    record_quest_contribution,
    update_quest_participation,
)
from app.services.session import GameSession


class PlayerQuestActions:
    """Expose existing quest primitives as atomic actions by the session player."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    @staticmethod
    def _player_id(state: GameState) -> str:
        if state.player is None:
            raise ValueError("player character has not been created")
        return state.player.character_id

    def accept(
        self,
        quest_id: str,
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Accept a quest as the player at the session's current canonical tick."""
        def transition(state: GameState) -> GameState:
            return accept_quest_in_state(
                state,
                quest_id=quest_id,
                character_id=self._player_id(state),
                current_shijin=state.world_tick_shijin,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )

    def update_participation(
        self,
        quest_id: str,
        status: str,
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Update only the player's own active participation."""
        def transition(state: GameState) -> GameState:
            return update_quest_participation(
                state,
                quest_id=quest_id,
                character_id=self._player_id(state),
                status=status,
                current_shijin=state.world_tick_shijin,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )

    def record_contribution(
        self,
        quest_id: str,
        category: str,
        rating: int | float,
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Record an explicitly supplied contribution for the player's participation."""
        def transition(state: GameState) -> GameState:
            return record_quest_contribution(
                state,
                quest_id=quest_id,
                character_id=self._player_id(state),
                category=category,
                rating=rating,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerQuestActions"]
