"""Same-location information sharing, rumor, distortion, and leak records."""

from app.domain.models import EventRecord, GameState
from app.domain.npc_models import InformationRecord, InformationTransmissionRecord


def _location_id(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        location_id = value.get("location_id")
        return location_id if isinstance(location_id, str) else None
    return None


def transmit_information(
    state: GameState,
    *,
    transmission_id: str,
    source_information_id: str,
    sender_id: str,
    recipient_id: str,
    mode: str,
    event_id: str,
    occurred_at: str,
    current_shijin: int,
    resulting_information_id: str | None = None,
    transmitted_summary: str | None = None,
    recipient_belief: str = "보류",
) -> GameState:
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int) or current_shijin != state.world_tick_shijin:
        raise ValueError("information transmission must use the current world clock")
    if any(item.transmission_id == transmission_id for item in state.information_transmissions):
        raise ValueError("information transmission ID already exists")
    characters = ([state.player] if state.player is not None else []) + state.npcs
    by_id = {character.character_id: character for character in characters}
    sender, recipient = by_id.get(sender_id), by_id.get(recipient_id)
    if sender is None or recipient is None or sender_id == recipient_id:
        raise ValueError("information transmission requires two distinct known characters")
    sender_location = _location_id(sender.location)
    if sender_location is None or sender_location != _location_id(recipient.location):
        raise ValueError("direct information transmission requires both characters at the same location")
    source = next((info for info in state.information if info.information_id == source_information_id), None)
    if source is None or sender_id not in source.known_by:
        raise ValueError("sender must already know the source information")
    if mode not in ("정확전달", "소문", "왜곡", "유출"):
        raise ValueError("unsupported information transmission mode")
    if mode == "유출" and source.visibility != "비공개":
        raise ValueError("leak mode is reserved for private information")
    if not occurred_at.strip():
        raise ValueError("information transmission timestamp must be non-empty")

    updated_information = list(state.information)
    if mode == "정확전달":
        if recipient_id in source.known_by:
            raise ValueError("recipient already knows this information")
        resulting_id = source.information_id
        result_info = InformationRecord(
            **{
                **source.model_dump(),
                "known_by": [*source.known_by, recipient_id],
            }
        )
        updated_information = [
            result_info if item.information_id == source_information_id else item
            for item in updated_information
        ]
    else:
        if not isinstance(resulting_information_id, str) or not resulting_information_id.strip():
            raise ValueError("rumor, distortion, and leak require a new information ID")
        if any(info.information_id == resulting_information_id for info in state.information):
            raise ValueError("resulting information ID already exists")
        if not isinstance(transmitted_summary, str) or not transmitted_summary.strip():
            raise ValueError("rumor, distortion, and leak require a transmitted summary")
        resulting_id = resulting_information_id
        confidence = "미검증" if mode == "왜곡" else "소문"
        result_info = InformationRecord(
            information_id=resulting_id,
            subject_id=source.subject_id,
            source_event_id=source.source_event_id,
            confidence=confidence,
            visibility=source.visibility,
            summary=transmitted_summary,
            known_by=[sender_id, recipient_id],
        )
        updated_information.append(result_info)

    event = EventRecord(
        event_id=event_id,
        occurred_at=occurred_at,
        location=sender_location,
        cause=f"정보 {mode}",
        related_entities=[
            transmission_id, source_information_id, resulting_id, sender_id, recipient_id,
        ],
        event_type="정보 전달",
        result=f"{sender_id} → {recipient_id}: {mode}",
    )
    transmission = InformationTransmissionRecord(
        transmission_id=transmission_id,
        source_information_id=source_information_id,
        resulting_information_id=resulting_id,
        sender_id=sender_id,
        recipient_id=recipient_id,
        mode=mode,
        recipient_belief=recipient_belief,
        occurred_at_shijin=current_shijin,
        event_id=event_id,
    )
    return GameState.model_validate({
        **state.model_dump(),
        "information": [info.model_dump() for info in updated_information],
        "information_transmissions": [*state.information_transmissions, transmission.model_dump()],
        "events": [*state.events, event.model_dump()],
    })


__all__ = ["transmit_information"]
