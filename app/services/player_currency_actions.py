"""Player-initiated currency transfers over a trusted GameSession."""

from typing import Literal

from app.domain.models import EventRecord, GameState
from app.services.currency import transfer_currency
from app.services.session import GameSession


PlayerTransferKind = Literal["증여", "대여", "상환"]


class PlayerCurrencyActions:
    """Transfer the session player's own funds using existing ledger rules."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def transfer(
        self,
        recipient_id: str,
        *,
        transaction_id: str,
        amount_wen: int,
        transaction_type: PlayerTransferKind,
        event: EventRecord,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Send funds from the player; trade/reward/legal flows use their own services."""
        if not isinstance(event, EventRecord):
            raise TypeError("event must be a validated EventRecord")
        if transaction_type not in {"증여", "대여", "상환"}:
            raise ValueError("player direct transfers support only 증여, 대여, 상환")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player_id = state.player.character_id
            if recipient_id == player_id:
                raise ValueError("player cannot transfer currency to themselves")
            return transfer_currency(
                state,
                transaction_id=transaction_id,
                from_character_id=player_id,
                to_character_id=recipient_id,
                amount_wen=amount_wen,
                transaction_type=transaction_type,
                event=event,
                current_shijin=state.world_tick_shijin,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerCurrencyActions"]
