"""Player-bound family-life transitions over a trusted GameSession.

All eligibility and life outcomes remain explicit in the canonical family service.
This adapter only binds each transition to the active player and session clock.
"""
from typing import Literal

from app.domain.models import EventRecord, GameState
from app.services.family import (
    create_family,
    end_marriage,
    record_childbirth,
    record_marriage,
    record_succession,
)
from app.services.session import GameSession


class PlayerFamilyActions:
    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def _apply(self, transition, *, expected_world_tick: int | None = None) -> GameState:
        def apply_to_state(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            return transition(state, state.player.character_id)
        return self._session.apply(apply_to_state, expected_world_tick=expected_world_tick)

    def create_family(
        self, *, family_id: str, name: str, event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        def transition(state: GameState, player_id: str) -> GameState:
            return create_family(
                state, family_id=family_id, name=name, founder_id=player_id,
                event=event, current_shijin=state.world_tick_shijin,
            )
        return self._apply(transition, expected_world_tick=expected_world_tick)

    def record_marriage(
        self, *, family_id: str, marriage_id: str,
        partner_ids: list[str], event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        def transition(state: GameState, player_id: str) -> GameState:
            if player_id not in partner_ids:
                raise ValueError("the active player must be one of the marriage partners")
            return record_marriage(
                state, family_id=family_id, marriage_id=marriage_id,
                partner_ids=partner_ids, event=event,
                current_shijin=state.world_tick_shijin,
            )
        return self._apply(transition, expected_world_tick=expected_world_tick)

    def record_childbirth(
        self, *, family_id: str, relation_id: str,
        parent_ids: list[str], child_id: str, event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        def transition(state: GameState, player_id: str) -> GameState:
            if player_id not in parent_ids and player_id != child_id:
                raise ValueError("the active player must be a parent or the recorded child")
            return record_childbirth(
                state, family_id=family_id, relation_id=relation_id,
                parent_ids=parent_ids, child_id=child_id, event=event,
                current_shijin=state.world_tick_shijin,
            )
        return self._apply(transition, expected_world_tick=expected_world_tick)

    def end_marriage(
        self, *, family_id: str, marriage_id: str,
        status: Literal["해소", "사별"], event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        def transition(state: GameState, player_id: str) -> GameState:
            family = next((item for item in state.families if item.family_id == family_id), None)
            marriage = next(
                (item for item in family.marriages if item.marriage_id == marriage_id),
                None,
            ) if family is not None else None
            if marriage is None or player_id not in marriage.partner_ids:
                raise ValueError("the active player must be a partner in the marriage")
            return end_marriage(
                state, family_id=family_id, marriage_id=marriage_id,
                status=status, event=event,
                current_shijin=state.world_tick_shijin,
            )
        return self._apply(transition, expected_world_tick=expected_world_tick)

    def record_succession(
        self, *, family_id: str, succession_id: str,
        predecessor_id: str, successor_id: str, event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        def transition(state: GameState, player_id: str) -> GameState:
            if player_id not in {predecessor_id, successor_id}:
                raise ValueError("the active player must be involved in the succession")
            return record_succession(
                state, family_id=family_id, succession_id=succession_id,
                predecessor_id=predecessor_id, successor_id=successor_id,
                event=event, current_shijin=state.world_tick_shijin,
            )
        return self._apply(transition, expected_world_tick=expected_world_tick)


__all__ = ["PlayerFamilyActions"]
