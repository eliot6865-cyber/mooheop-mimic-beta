import pytest
from datetime import datetime

from app.domain.calendar import START_DATETIME, format_world_datetime
from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.family import create_family, record_childbirth, record_marriage
from app.services.life import advance_character_ages, record_npc_death, record_player_death


def test_calendar_age_progression_uses_real_gregorian_anniversary():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        world_tick_shijin=4380,
    )
    updated = advance_character_ages(
        state, current_shijin=4380, occurred_at="서기 901년 1월 1일 자시",
    )
    assert updated.player.age == 1
    assert updated.events[0].event_type == "생일"
    assert updated.events[0].result == "주인공 1세"


def test_age_does_not_advance_before_birthday_and_unknown_birth_date_stays_unknown():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=4380),
        npcs=[CharacterRecord(character_id="npc-a", name="출생일 미상", age=30)],
        world_tick_shijin=4381,
    )
    updated = advance_character_ages(
        state, current_shijin=4381, occurred_at="서기 901년 1월 2일 축시",
    )
    assert updated.player.age == 0
    assert updated.npcs[0].age == 30
    assert updated.events == []


def test_birthday_event_requires_timestamp_and_original_state_is_unchanged():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        world_tick_shijin=4380,
    )
    with pytest.raises(ValueError, match="canonical timestamp"):
        advance_character_ages(state, current_shijin=4380, occurred_at=None)
    assert state.player.age == 0
    assert state.events == []


def test_february_29_birthday_uses_gregorian_leap_year_rules():
    birth_date = datetime(904, 2, 29, 23, 0)
    before_birthday = datetime(905, 2, 28, 23, 0)
    after_birthday = datetime(905, 3, 1, 1, 0)
    birth_tick = int((birth_date - START_DATETIME).total_seconds() // 7200)
    before_tick = int((before_birthday - START_DATETIME).total_seconds() // 7200)
    after_tick = int((after_birthday - START_DATETIME).total_seconds() // 7200)
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=birth_tick),
        world_tick_shijin=before_tick,
    )
    before = advance_character_ages(
        state, current_shijin=before_tick, occurred_at="서기 905년 2월 28일 자시",
    )
    assert before.player.age == 0
    after_state = GameState.model_validate({
        **before.model_dump(),
        "world_tick_shijin": after_tick,
    })
    after = advance_character_ages(
        after_state, current_shijin=after_tick, occurred_at="서기 905년 3월 1일 축시",
    )
    assert after.player.age == 1



def test_family_and_life_services_are_available_from_public_package():
    from app import services

    assert services.advance_character_ages is advance_character_ages
    assert callable(services.create_family)
    assert callable(services.record_marriage)
    assert callable(services.record_childbirth)
    assert callable(services.end_marriage)
    assert callable(services.record_succession)



@pytest.mark.parametrize("current_shijin", [True, -1, 1.5])
def test_age_progression_rejects_invalid_world_tick_values(current_shijin):
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        world_tick_shijin=0,
    )
    with pytest.raises(ValueError, match="current world tick"):
        advance_character_ages(
            state, current_shijin=current_shijin, occurred_at="서기 900년 1월 1일 자시",
        )


def test_age_progression_rejects_age_that_exceeds_calendar_derived_age():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=5, birth_tick=0),
        world_tick_shijin=4380,
    )
    with pytest.raises(ValueError, match="cannot move backwards"):
        advance_character_ages(
            state, current_shijin=4380, occurred_at="서기 901년 1월 1일 자시",
        )


def test_age_progression_rejects_duplicate_birthday_event_id():
    from app.domain.models import EventRecord

    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", age=0, birth_tick=0),
        events=[
            EventRecord(
                event_id="birthday:player:1",
                occurred_at="서기 901년 1월 1일 자시",
                event_type="생일",
                result="주인공 1세",
            )
        ],
        world_tick_shijin=4380,
    )
    with pytest.raises(ValueError, match="event ID already exists"):
        advance_character_ages(
            state, current_shijin=4380, occurred_at="서기 901년 1월 1일 자시",
        )



def test_npc_death_transfers_family_headship_and_currency_to_recorded_child():
    occurred_at = format_world_datetime(0)
    state = GameState(
        npcs=[
            CharacterRecord(
                character_id="parent", name="부친", age=40, hp=100, max_hp=100,
                currency_wen=250, location="장안",
            ),
            CharacterRecord(
                character_id="child", name="자녀", age=0, hp=100, max_hp=100,
                currency_wen=0, location="장안",
            ),
        ],
        world_tick_shijin=0,
    )
    state = create_family(
        state, family_id="family-death", name="가문", founder_id="parent",
        event=EventRecord(
            event_id="family-founded", occurred_at=occurred_at, location="장안",
            cause="가문 창설", related_entities=["parent"],
            event_type="가문 창설", result="가문 창설",
        ),
        current_shijin=0,
    )
    state = record_childbirth(
        state, family_id="family-death", relation_id="parent-child",
        parent_ids=["parent"], child_id="child",
        event=EventRecord(
            event_id="child-birth", occurred_at=occurred_at, location="장안",
            cause="출생", related_entities=["parent", "child"],
            event_type="출생", result="출생",
        ),
        current_shijin=0,
    )

    updated = record_npc_death(
        state, death_id="death-parent", character_id="parent",
        cause="병사",
        event=EventRecord(
            event_id="parent-death-event", occurred_at=occurred_at,
            location="장안", cause="병사", related_entities=["parent"],
            event_type="사망", result="병사",
        ),
        current_shijin=0,
    )

    deceased = next(npc for npc in updated.npcs if npc.character_id == "parent")
    heir = next(npc for npc in updated.npcs if npc.character_id == "child")
    family = updated.families[0]
    assert deceased.hp == 0
    assert deceased.life_status["status"] == "사망"
    assert updated.deaths[0].inherited_by == "child"
    assert heir.currency_wen == 250
    assert deceased.currency_wen == 0
    assert family.head_id == "child"
    assert family.succession_history[-1].predecessor_id == "parent"
    assert family.succession_history[-1].successor_id == "child"


def test_npc_death_rejects_player_and_duplicate_death_records():
    occurred_at = format_world_datetime(0)
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", hp=100, max_hp=100),
        npcs=[CharacterRecord(character_id="npc", name="NPC", hp=100, max_hp=100)],
        world_tick_shijin=0,
    )
    event = EventRecord(
        event_id="npc-death-event", occurred_at=occurred_at,
        cause="사망", related_entities=["npc"], event_type="사망", result="사망",
    )
    with pytest.raises(ValueError, match="known NPC"):
        record_npc_death(
            state, death_id="player-death", character_id="player",
            cause="사망", event=event, current_shijin=0,
        )

    updated = record_npc_death(
        state, death_id="npc-death", character_id="npc",
        cause="사망", event=event, current_shijin=0,
    )
    with pytest.raises(ValueError, match="already has a death record"):
        record_npc_death(
            updated, death_id="npc-death-2", character_id="npc",
            cause="사망",
            event=EventRecord(
                event_id="npc-death-event-2", occurred_at=occurred_at,
                cause="사망", related_entities=["npc"], event_type="사망", result="사망",
            ),
            current_shijin=0,
        )



def test_game_state_rejects_death_event_with_tampered_timestamp_or_location():
    occurred_at = format_world_datetime(0)
    state = GameState(
        npcs=[
            CharacterRecord(
                character_id="npc", name="NPC", age=30, hp=100, max_hp=100,
                location="장안",
            )
        ],
        world_tick_shijin=0,
    )
    updated = record_npc_death(
        state, death_id="death-ledger", character_id="npc", cause="병사",
        event=EventRecord(
            event_id="death-ledger-event", occurred_at=occurred_at,
            location="장안", cause="병사", related_entities=["npc"],
            event_type="사망", result="병사",
        ),
        current_shijin=0,
    )
    wrong_time = [
        event.model_copy(update={"occurred_at": "서기 900년 1월 1일 축시"}).model_dump()
        if event.event_id == "death-ledger-event" else event.model_dump()
        for event in updated.events
    ]
    with pytest.raises(ValueError, match="invalid death event"):
        GameState.model_validate({**updated.model_dump(), "events": wrong_time})

    wrong_location = [
        event.model_copy(update={"location": "낙양"}).model_dump()
        if event.event_id == "death-ledger-event" else event.model_dump()
        for event in updated.events
    ]
    with pytest.raises(ValueError, match="invalid death event"):
        GameState.model_validate({**updated.model_dump(), "events": wrong_location})



def test_npc_death_can_pass_family_headship_and_estate_to_player_spouse():
    occurred_at = format_world_datetime(0)
    state = GameState(
        player=CharacterRecord(
            character_id="player", name="주인공", age=25, hp=100, max_hp=100,
            currency_wen=10, location="장안",
        ),
        npcs=[
            CharacterRecord(
                character_id="npc-spouse", name="배우자", age=30,
                hp=100, max_hp=100, currency_wen=500,
                location="장안",
            )
        ],
        world_tick_shijin=0,
    )
    state = create_family(
        state, family_id="player-inheritance", name="가문",
        founder_id="npc-spouse",
        event=EventRecord(
            event_id="player-inheritance-family", occurred_at=occurred_at,
            location="장안", cause="가문 창설",
            related_entities=["npc-spouse"], event_type="가문 창설",
            result="가문 창설",
        ),
        current_shijin=0,
    )
    state = record_marriage(
        state, family_id="player-inheritance", marriage_id="player-marriage",
        partner_ids=["npc-spouse", "player"],
        event=EventRecord(
            event_id="player-marriage-event", occurred_at=occurred_at,
            location="장안", cause="혼인", related_entities=["npc-spouse", "player"],
            event_type="혼인", result="혼인 성립",
        ),
        current_shijin=0,
    )
    updated = record_npc_death(
        state, death_id="npc-spouse-death", character_id="npc-spouse",
        cause="병사",
        event=EventRecord(
            event_id="npc-spouse-death-event", occurred_at=occurred_at,
            location="장안", cause="병사", related_entities=["npc-spouse"],
            event_type="사망", result="병사",
        ),
        current_shijin=0,
    )
    assert updated.deaths[0].inherited_by == "player"
    assert updated.player.currency_wen == 510
    assert updated.families[0].head_id == "player"
    assert updated.families[0].marriages[0].status == "사별"



def test_multiple_family_lines_with_different_heirs_do_not_arbitrarily_transfer_estate():
    occurred_at = format_world_datetime(0)
    state = GameState(
        npcs=[
            CharacterRecord(
                character_id="deceased", name="망자", age=50,
                hp=100, max_hp=100, currency_wen=700, location="장안",
            ),
            CharacterRecord(
                character_id="heir-one", name="첫째 혈통", age=0,
                hp=100, max_hp=100, location="장안",
            ),
            CharacterRecord(
                character_id="heir-two", name="둘째 혈통", age=0,
                hp=100, max_hp=100, location="장안",
            ),
        ],
        world_tick_shijin=0,
    )
    for family_id, child_id in (("family-one", "heir-one"), ("family-two", "heir-two")):
        state = create_family(
            state,
            family_id=family_id,
            name=family_id,
            founder_id="deceased",
            event=EventRecord(
                event_id=f"{family_id}-found",
                occurred_at=occurred_at,
                location="장안",
                cause="가문 창설",
                related_entities=["deceased"],
                event_type="가문 창설",
                result="가문 창설",
            ),
            current_shijin=0,
        )
        state = record_childbirth(
            state,
            family_id=family_id,
            relation_id=f"{family_id}-lineage",
            parent_ids=["deceased"],
            child_id=child_id,
            event=EventRecord(
                event_id=f"{family_id}-birth",
                occurred_at=occurred_at,
                location="장안",
                cause="출생",
                related_entities=["deceased", child_id],
                event_type="출생",
                result="출생",
            ),
            current_shijin=0,
        )

    updated = record_npc_death(
        state,
        death_id="multi-family-death",
        character_id="deceased",
        cause="병사",
        event=EventRecord(
            event_id="multi-family-death-event",
            occurred_at=occurred_at,
            location="장안",
            cause="병사",
            related_entities=["deceased"],
            event_type="사망",
            result="병사",
        ),
        current_shijin=0,
    )
    deceased = next(npc for npc in updated.npcs if npc.character_id == "deceased")
    assert updated.deaths[0].inherited_by is None
    assert deceased.currency_wen == 700
    assert {family.head_id for family in updated.families} == {"heir-one", "heir-two"}

def test_player_death_requires_explicit_narrative_resolution_and_does_not_inherit():
    state = GameState(
        player=CharacterRecord(
            character_id="player", name="주인공", hp=50, max_hp=50,
            location="장안", currency_wen=500,
        ),
        world_tick_shijin=0,
    )
    event = EventRecord(
        event_id="player-death-event",
        occurred_at=format_world_datetime(0),
        location="장안",
        cause="최후의 일격",
        related_entities=["player"],
        event_type="사망",
        result="최후의 일격",
    )
    dead = record_player_death(
        state, death_id="player-death", cause="최후의 일격",
        event=event, current_shijin=0,
    )
    assert state.player.hp == 50
    assert dead.player.hp == 0
    assert dead.player.life_status["status"] == "사망"
    assert dead.deaths[0].character_id == "player"
    assert dead.deaths[0].inherited_by is None
    assert dead.events[-1].event_id == "player-death-event"


def test_player_death_rejects_hp_zero_without_a_matching_death_event():
    state = GameState(
        player=CharacterRecord(character_id="player", name="주인공", hp=0, location="장안"),
        world_tick_shijin=0,
    )
    event = EventRecord(
        event_id="wrong-death-event", occurred_at=format_world_datetime(0),
        location="장안", event_type="부상", result="전투 불능",
        related_entities=["player"],
    )
    with pytest.raises(ValueError, match="matching current-time death event"):
        record_player_death(
            state, death_id="player-death", cause="사망",
            event=event, current_shijin=0,
        )
