"""Calendar-accurate age progression for characters with recorded birth ticks."""

from app.domain.calendar import calendar_datetime_for_tick, format_world_datetime
from app.domain.life_models import DeathRecord
from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.currency import transfer_currency
from app.services.family import record_succession
from app.services.inventory import record_item_transfer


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


def _is_alive(character: CharacterRecord) -> bool:
    status = character.life_status
    if status == "사망" or (isinstance(status, dict) and status.get("status") == "사망"):
        return False
    return character.hp is None or character.hp > 0


def _choose_family_heir(
    state: GameState,
    family,
    deceased_id: str,
) -> str | None:
    characters = {
        character.character_id: character
        for character in ([state.player] if state.player is not None else []) + state.npcs
    }
    children = sorted(
        (
            relation for relation in family.parent_child
            if deceased_id in relation.parent_ids
            and relation.child_id in family.member_ids
            and relation.child_id in characters
            and _is_alive(characters[relation.child_id])
        ),
        key=lambda relation: (relation.born_at_shijin, relation.child_id),
    )
    if children:
        return children[0].child_id

    for marriage in sorted(family.marriages, key=lambda item: (item.married_at_shijin, item.marriage_id)):
        if marriage.status != "혼인" or deceased_id not in marriage.partner_ids:
            continue
        spouse_id = next(
            (partner_id for partner_id in marriage.partner_ids if partner_id != deceased_id),
            None,
        )
        if spouse_id in family.member_ids and spouse_id in characters and _is_alive(characters[spouse_id]):
            return spouse_id

    candidates = [
        characters[member_id]
        for member_id in family.member_ids
        if member_id != deceased_id
        and member_id in characters
        and _is_alive(characters[member_id])
    ]
    candidates.sort(
        key=lambda character: (
            -(character.age if character.age is not None else -1),
            character.character_id,
        )
    )
    return candidates[0].character_id if candidates else None


def record_npc_death(
    state: GameState,
    *,
    death_id: str,
    character_id: str,
    cause: str,
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Record NPC death and atomically apply the available family inheritance.

    Heir priority is oldest recorded child, active spouse, then oldest living
    family member. A family head's succession and the deceased's owned items
    and currency are transferred to the selected heir when one exists.
    """
    if (
        isinstance(current_shijin, bool)
        or not isinstance(current_shijin, int)
        or current_shijin != state.world_tick_shijin
    ):
        raise ValueError("NPC death must use the current world clock")
    if not isinstance(death_id, str) or not death_id.strip():
        raise ValueError("death_id must be a non-empty string")
    if not isinstance(cause, str) or not cause.strip():
        raise ValueError("death cause must be a non-empty string")
    if any(record.death_id == death_id for record in state.deaths):
        raise ValueError("death ID already exists")
    if any(record.character_id == character_id for record in state.deaths):
        raise ValueError("NPC already has a death record")
    npc = next((item for item in state.npcs if item.character_id == character_id), None)
    if npc is None:
        raise ValueError("death record requires a known NPC")
    if npc.life_status == "사망" or (isinstance(npc.life_status, dict) and npc.life_status.get("status") == "사망"):
        raise ValueError("NPC is already deceased")
    if (
        not isinstance(event, EventRecord)
        or event.event_type != "사망"
        or event.result != cause
        or character_id not in event.related_entities
        or event.event_id in {item.event_id for item in state.events}
        or event.occurred_at != format_world_datetime(current_shijin)
        or event.location != _location_id(npc.location)
    ):
        raise ValueError("NPC death requires a matching current-time death event")

    families = sorted(
        (family for family in state.families if character_id in family.member_ids),
        key=lambda family: family.family_id,
    )
    heir_by_family = {
        family.family_id: _choose_family_heir(state, family, character_id)
        for family in families
    }
    distinct_family_heirs = {
        heir for heir in heir_by_family.values() if heir is not None
    }
    # Personal property is transferred only when all family records that
    # identify a living heir agree on the same recipient. If separate family
    # lines point to different heirs, retain the estate rather than arbitrarily
    # preferring the first family ID.
    inheritance_heir = (
        next(iter(distinct_family_heirs))
        if len(distinct_family_heirs) == 1
        else None
    )
    death = DeathRecord(
        death_id=death_id,
        character_id=character_id,
        cause=cause,
        occurred_at_shijin=current_shijin,
        event_id=event.event_id,
        inherited_by=inheritance_heir,
    )
    changed_npcs = [
        CharacterRecord.model_validate({
            **item.model_dump(),
            "hp": 0,
            "life_status": {
                "status": "사망",
                "cause": cause,
                "died_at_shijin": current_shijin,
                "event_id": event.event_id,
            },
        }).model_dump()
        if item.character_id == character_id else item.model_dump()
        for item in state.npcs
    ]
    changed_travels = [
        travel.model_copy(update={"status": "중단"})
        if travel.npc_id == character_id and travel.status == "이동중"
        else travel
        for travel in state.npc_travels
    ]
    changed_families = []
    widowhood_events = []
    existing_event_ids = {item.event_id for item in state.events} | {event.event_id}
    for family in state.families:
        changed_marriages = []
        for marriage in family.marriages:
            if marriage.status == "혼인" and character_id in marriage.partner_ids:
                widowhood_event_id = f"{death_id}:widowhood:{marriage.marriage_id}"
                if widowhood_event_id in existing_event_ids:
                    raise ValueError("NPC death widowhood event ID already exists")
                existing_event_ids.add(widowhood_event_id)
                widowhood_events.append(EventRecord(
                    event_id=widowhood_event_id,
                    occurred_at=event.occurred_at,
                    location=event.location,
                    cause="배우자 사망에 따른 혼인 종료",
                    related_entities=list(marriage.partner_ids),
                    event_type="사별",
                    result="사별",
                ))
                changed_marriages.append(marriage.model_copy(update={
                    "status": "사별",
                    "ended_at_shijin": current_shijin,
                    "ended_event_id": widowhood_event_id,
                }))
            else:
                changed_marriages.append(marriage)
        changed_families.append(family.model_copy(update={
            "marriages": changed_marriages,
        }))
    updated = GameState.model_validate({
        **state.model_dump(),
        "npcs": changed_npcs,
        "npc_travels": [travel.model_dump() for travel in changed_travels],
        "families": [family.model_dump() for family in changed_families],
        "deaths": [*state.deaths, death.model_dump()],
        "events": [
            *state.events, event.model_dump(),
            *[item.model_dump() for item in widowhood_events],
        ],
    })

    for family in families:
        successor_id = heir_by_family[family.family_id]
        if family.head_id != character_id or successor_id is None:
            continue
        succession_event = EventRecord(
            event_id=f"{death_id}:succession:{family.family_id}",
            occurred_at=event.occurred_at,
            location=event.location,
            cause="가주 사망에 따른 가문 승계",
            related_entities=[character_id, successor_id],
            event_type="가주 승계",
            result="가주 승계",
        )
        updated = record_succession(
            updated,
            family_id=family.family_id,
            succession_id=f"succession:{death_id}:{family.family_id}",
            predecessor_id=character_id,
            successor_id=successor_id,
            event=succession_event,
            current_shijin=current_shijin,
        )

    if inheritance_heir is not None:
        for item in list(updated.items):
            if item.owner_id != character_id:
                continue
            transfer_event = EventRecord(
                event_id=f"{death_id}:item:{item.item_id}",
                occurred_at=event.occurred_at,
                location=item.current_location,
                cause="소유자 사망에 따른 물품 상속",
                related_entities=[character_id, inheritance_heir, item.item_id],
                event_type="물품 소유·보유 상태 변경",
                result="상속",
            )
            updated = record_item_transfer(
                updated,
                item_id=item.item_id,
                event=transfer_event,
                transfer_kind="상속",
                new_owner_id=inheritance_heir,
                new_holder_id=(
                    inheritance_heir
                    if item.holder_id == character_id
                    else item.holder_id
                ),
                new_location=item.current_location,
            )

        deceased_after_transfers = next(
            item for item in updated.npcs if item.character_id == character_id
        )
        if deceased_after_transfers.currency_wen > 0:
            currency_event = EventRecord(
                event_id=f"{death_id}:currency",
                occurred_at=event.occurred_at,
                location=event.location,
                cause="사망에 따른 보유 화폐 상속",
                related_entities=[character_id, inheritance_heir],
                event_type="화폐 이동",
                result=f"{deceased_after_transfers.currency_wen}문 지급",
            )
            updated = transfer_currency(
                updated,
                transaction_id=f"{death_id}:currency",
                from_character_id=character_id,
                to_character_id=inheritance_heir,
                amount_wen=deceased_after_transfers.currency_wen,
                transaction_type="상속",
                event=currency_event,
                current_shijin=current_shijin,
            )
    return updated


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
    deceased_character_ids = {death.character_id for death in state.deaths}
    for character in characters:
        if (
            character.character_id in deceased_character_ids
            or character.life_status == "사망"
            or (
                isinstance(character.life_status, dict)
                and character.life_status.get("status") == "사망"
            )
        ):
            updated_by_id[character.character_id] = character
            continue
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


def record_player_death(
    state: GameState,
    *,
    death_id: str,
    cause: str,
    event: EventRecord,
    current_shijin: int,
) -> GameState:
    """Record a narratively confirmed player death; HP zero alone is not enough.

    Player death deliberately creates no automatic heir or estate transfer.
    The player-facing flow offers ending the run or rolling back to the latest
    eligible verified save.
    """
    if (
        isinstance(current_shijin, bool)
        or not isinstance(current_shijin, int)
        or current_shijin != state.world_tick_shijin
    ):
        raise ValueError("player death must use the current world clock")
    if state.player is None:
        raise ValueError("player death requires an existing player character")
    if not isinstance(death_id, str) or not death_id.strip():
        raise ValueError("death_id must be a non-empty string")
    if not isinstance(cause, str) or not cause.strip():
        raise ValueError("death cause must be a non-empty string")
    if any(record.death_id == death_id for record in state.deaths):
        raise ValueError("death ID already exists")
    if any(record.character_id == state.player.character_id for record in state.deaths):
        raise ValueError("player already has a death record")
    if (
        state.player.life_status == "사망"
        or (isinstance(state.player.life_status, dict) and state.player.life_status.get("status") == "사망")
    ):
        raise ValueError("player is already deceased")
    if any(
        encounter.status == "진행중" and state.player.character_id in encounter.participant_ids
        for encounter in state.combat_encounters
    ):
        raise ValueError("player death must be resolved after the active encounter ends")
    if (
        not isinstance(event, EventRecord)
        or event.event_type != "사망"
        or event.result != cause
        or state.player.character_id not in event.related_entities
        or event.event_id in {item.event_id for item in state.events}
        or event.occurred_at != format_world_datetime(current_shijin)
        or event.location != _location_id(state.player.location)
    ):
        raise ValueError("player death requires a matching current-time death event")
    death = DeathRecord(
        death_id=death_id,
        character_id=state.player.character_id,
        cause=cause,
        occurred_at_shijin=current_shijin,
        event_id=event.event_id,
        inherited_by=None,
    )
    player = CharacterRecord.model_validate({
        **state.player.model_dump(),
        "hp": 0,
        "life_status": {
            "status": "사망",
            "cause": cause,
            "died_at_shijin": current_shijin,
            "event_id": event.event_id,
        },
    })
    return GameState.model_validate({
        **state.model_dump(),
        "player": player.model_dump(),
        "deaths": [*state.deaths, death.model_dump()],
        "events": [*state.events, event.model_dump()],
    })


__all__ = ["advance_character_ages", "record_npc_death", "record_player_death"]
