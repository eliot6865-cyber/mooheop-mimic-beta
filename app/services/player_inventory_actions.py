"""Player-bound inventory custody actions over a trusted GameSession."""
from typing import Literal

from app.domain.models import EventRecord, GameState
from app.services.inventory import record_item_transfer
from app.services.session import GameSession


class PlayerInventoryActions:
    """Allow custody changes only for items currently owned/held by the session player."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def transfer(
        self,
        item_id: str,
        *,
        event: EventRecord,
        transfer_kind: Literal["증여", "거래", "도난", "강탈", "상속", "몰수", "위탁", "반환"],
        new_owner_id: str | None,
        new_holder_id: str | None,
        new_location: object,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Record a transfer without allowing caller-selected source ownership."""
        if not isinstance(event, EventRecord):
            raise TypeError("event must be a validated EventRecord")

        def transition(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player_id = state.player.character_id
            item = next((entry for entry in state.items if entry.item_id == item_id), None)
            if item is None:
                raise ValueError("unknown item")
            if player_id not in {item.owner_id, item.holder_id}:
                raise ValueError("player must own or currently hold the item")
            known_ids = {
                character.character_id
                for character in ([state.player] if state.player is not None else []) + state.npcs
            }
            for target_id in (new_owner_id, new_holder_id):
                if target_id is not None and target_id not in known_ids:
                    raise ValueError("item transfer target must be a known character")
            if player_id not in event.related_entities:
                raise ValueError("transfer event must reference the acting player")
            return record_item_transfer(
                state,
                item_id=item_id,
                event=event,
                transfer_kind=transfer_kind,
                new_owner_id=new_owner_id,
                new_holder_id=new_holder_id,
                new_location=new_location,
            )

        return self._session.apply(
            transition,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerInventoryActions"]
