"""Player-bound direct trade settlement over a trusted GameSession."""

from app.domain.models import GameState
from app.services.session import GameSession
from app.services.quest_evidence import attach_quest_evidence_context
from app.services.trading import settle_item_trade


class PlayerTradeActions:
    """Settle an explicitly agreed full-stack trade involving the session player."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def settle(
        self,
        *,
        trade_id: str,
        buyer_id: str,
        seller_id: str,
        item_id: str,
        amount_wen: int,
        trade_location_id: str,
        buyer_agreed: bool,
        seller_agreed: bool,
        currency_transaction_id: str,
        currency_event_id: str,
        item_event_id: str,
        occurred_at: str,
        quest_id: str | None = None,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Settle using existing trade rules; the player must be one party."""
        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player_id = state.player.character_id
            if player_id not in {buyer_id, seller_id}:
                raise ValueError("session player must be the buyer or seller")
            updated = settle_item_trade(
                state,
                trade_id=trade_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                item_id=item_id,
                amount_wen=amount_wen,
                trade_location_id=trade_location_id,
                buyer_agreed=buyer_agreed,
                seller_agreed=seller_agreed,
                currency_transaction_id=currency_transaction_id,
                currency_event_id=currency_event_id,
                item_event_id=item_event_id,
                occurred_at=occurred_at,
                current_shijin=state.world_tick_shijin,
            )
            return attach_quest_evidence_context(updated, event_ids=[currency_event_id, item_event_id], quest_id=quest_id, actor_id=player_id) if quest_id else updated

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerTradeActions"]
