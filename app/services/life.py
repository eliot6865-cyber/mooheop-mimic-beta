"""Calendar-accurate age progression for characters with recorded birth ticks."""

from app.domain.calendar import calendar_datetime_for_tick
from app.domain.models import EventRecord, GameState


def _location_id(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        location_id = value.get("location_id")
        return location_id if isinstance(location_id, str) else None
    return None


def _age_at(birth_tick: int, current_tick: int) -> int:
    birth = calendar_datetime_for_tick(birth_tick).date()
    current = calendar_datetime_for_tick(current_tick).date()
    age = current.year - birth.year
    if (current.month, current.day) < (birth.month, birth.day):
        age -= 1
    return age


def advance_character_ages(
    state: GameState,
    *,
    current_shijin: int,
    occurred_at: str | None,
) -> GameState:
    if isinstance(current_shijin, bool) or not isinstance(current_shijin, int) or current_shijin != state.world_tick_shijin:
        raise ValueError("age progression must use the current world tick")
    characters = ([state.player] if state.player is not None else []) + list(state.npcs)
    updated_by_id = {}
    new_events = []
    existing_event_ids = {event.event_id for event in state.events}
    for character in characters:
        if character.birth_tick is None:
            updated_by_id[character.character_id] = character
            continue
        new_age = _age_at(character.birth_tick, current_shijin)
        old_age = character.age
        if old_age is not None and new_age < old_age:
            raise ValueError("calendar-derived age cannot move backwards")
        if old_age is not None and new_age > old_age:
            if not isinstance(occurred_at, str) or not occurred_at.strip():
                raise ValueError("birthday events require a canonical timestamp")
            for age in range(old_age + 1, new_age + 1):
                event_id = f"birthday:{character.character_id}:{age}"
                if event_id in existing_event_ids:
                    raise ValueError("birthday event ID already exists")
                new_events.append(
                    EventRecord(
                        event_id=event_id,
                        occurred_at=occurred_at,
                        location=_location_id(character.location),
                        cause="달력상 생일 도래",
                        related_entities=[character.character_id],
                        event_type="생일",
                        result=f"{character.name} {age}세",
                    )
                )
                existing_event_ids.add(event_id)
        updated_by_id[character.character_id] = character.model_copy(update={"age": new_age})
    player = updated_by_id.get(state.player.character_id) if state.player is not None else None
    npcs = [updated_by_id[npc.character_id] for npc in state.npcs]
    return GameState.model_validate({
        **state.model_dump(),
        "player": player.model_dump() if player is not None else None,
        "npcs": [npc.model_dump() for npc in npcs],
        "events": [*state.events, *[event.model_dump() for event in new_events]],
    })


__all__ = ["advance_character_ages"]
