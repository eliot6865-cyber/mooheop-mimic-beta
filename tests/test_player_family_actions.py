import pytest

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.services.player_family_actions import PlayerFamilyActions
from app.services.session import GameSession


def event(event_id, event_type, related, result):
    return EventRecord(
        event_id=event_id,
        occurred_at="서기 900년 1월 1일 자시",
        location="장안",
        related_entities=related,
        event_type=event_type,
        result=result,
    )


def session():
    return GameSession(GameState(
        player=CharacterRecord(character_id="player", name="주인공"),
        npcs=[
            CharacterRecord(character_id="spouse", name="배우자"),
            CharacterRecord(character_id="child", name="자녀"),
        ],
        world_tick_shijin=0,
    ))


def test_player_family_actions_bind_family_creation_and_marriage_to_player():
    game = session()
    actions = PlayerFamilyActions(game)
    actions.create_family(
        family_id="family-1", name="이씨 가문",
        event=event("family-created", "가문 창설", ["player"], "가문 창설"),
    )
    updated = actions.record_marriage(
        family_id="family-1", marriage_id="marriage-1",
        partner_ids=["player", "spouse"],
        event=event("married", "혼인", ["player", "spouse"], "혼인"),
    )
    family = updated.families[0]
    assert family.member_ids == ["player", "spouse"]
    assert family.marriages[0].partner_ids == ["player", "spouse"]
    assert game.snapshot() == updated


def test_player_family_actions_bind_childbirth_and_birth_tick():
    game = session()
    actions = PlayerFamilyActions(game)
    actions.create_family(
        family_id="family-1", name="이씨 가문",
        event=event("family-created", "가문 창설", ["player"], "가문 창설"),
    )
    actions.record_marriage(
        family_id="family-1", marriage_id="marriage-1",
        partner_ids=["player", "spouse"],
        event=event("married", "혼인", ["player", "spouse"], "혼인"),
    )
    updated = actions.record_childbirth(
        family_id="family-1", relation_id="lineage-1",
        parent_ids=["player", "spouse"], child_id="child",
        event=event("birth", "출생", ["player", "spouse", "child"], "출생"),
    )
    assert "child" in updated.families[0].member_ids
    assert updated.npcs[1].age == 0
    assert updated.npcs[1].birth_tick == 0


def test_player_family_actions_reject_unrelated_player_without_mutation():
    game = session()
    actions = PlayerFamilyActions(game)
    actions.create_family(
        family_id="family-1", name="이씨 가문",
        event=event("family-created", "가문 창설", ["player"], "가문 창설"),
    )
    before = game.snapshot()
    with pytest.raises(ValueError, match="one of the marriage partners"):
        actions.record_marriage(
            family_id="family-1", marriage_id="unrelated-marriage",
            partner_ids=["spouse", "child"],
            event=event("unrelated", "혼인", ["spouse", "child"], "혼인"),
        )
    assert game.snapshot() == before


def test_player_family_actions_bind_succession_to_player():
    game = session()
    actions = PlayerFamilyActions(game)
    actions.create_family(
        family_id="family-1", name="이씨 가문",
        event=event("family-created", "가문 창설", ["player"], "가문 창설"),
    )
    actions.record_marriage(
        family_id="family-1", marriage_id="marriage-1",
        partner_ids=["player", "spouse"],
        event=event("married", "혼인", ["player", "spouse"], "혼인"),
    )
    updated = actions.record_succession(
        family_id="family-1", succession_id="succession-1",
        predecessor_id="player", successor_id="spouse",
        event=event("succession", "가주 승계", ["player", "spouse"], "가주 승계"),
    )
    assert updated.families[0].head_id == "spouse"
    assert updated.families[0].succession_history[0].successor_id == "spouse"


def test_player_family_actions_reject_stale_world_tick_without_mutation():
    game = session()
    actions = PlayerFamilyActions(game)
    before = game.snapshot()
    with pytest.raises(ValueError, match="world clock changed"):
        actions.create_family(
            family_id="stale-family", name="이씨 가문",
            event=event("stale-family-created", "가문 창설", ["player"], "가문 창설"),
            expected_world_tick=1,
        )
    assert game.snapshot() == before


def test_all_player_family_actions_reject_stale_world_tick_before_transition():
    game = session()
    actions = PlayerFamilyActions(game)
    before = game.snapshot()
    stale = 1

    calls = [
        lambda: actions.record_marriage(
            family_id="family-1", marriage_id="marriage-1",
            partner_ids=["player", "spouse"],
            event=event("stale-marriage", "혼인", ["player", "spouse"], "혼인"),
            expected_world_tick=stale,
        ),
        lambda: actions.record_childbirth(
            family_id="family-1", relation_id="lineage-1",
            parent_ids=["player"], child_id="child",
            event=event("stale-birth", "출생", ["player", "child"], "출생"),
            expected_world_tick=stale,
        ),
        lambda: actions.end_marriage(
            family_id="family-1", marriage_id="marriage-1",
            status="해소",
            event=event("stale-divorce", "혼인 종료", ["player"], "해소"),
            expected_world_tick=stale,
        ),
        lambda: actions.record_succession(
            family_id="family-1", succession_id="succession-1",
            predecessor_id="player", successor_id="spouse",
            event=event("stale-succession", "가주 승계", ["player", "spouse"], "승계"),
            expected_world_tick=stale,
        ),
    ]

    for call in calls:
        with pytest.raises(ValueError, match="world clock changed"):
            call()
        assert game.snapshot() == before
