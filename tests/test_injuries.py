import pytest

from app.domain.models import CharacterRecord, GameState
from app.services.combat import start_combat_encounter
from app.services.injuries import begin_injury_treatment, complete_injury_treatment


def character(character_id, name, *, injuries=None):
    return CharacterRecord(
        character_id=character_id, name=name, realm="삼류", realm_stage="초입",
        hp=100, mp=100,
        core_stats={"STR": 40, "AGI": 50, "STA": 40, "DUR": 30, "SENSE": 50},
        injuries=injuries or [], location="clinic",
    )


def treatment_state(*, severity="중상", incapacitated=True):
    injury = {
        "injury_id": "injury-1", "name": "다리 골절", "severity": severity,
        "body_part": "왼쪽 다리",
        "treatment_conditions": ["정골의 진찰", "고정 처치"],
        "incapacitated": incapacitated,
    }
    return GameState(
        player=character("player", "주인공", injuries=[injury]),
        npcs=[character("npc", "상대")], world_tick_shijin=1,
    )


def begin(state, **overrides):
    args = {
        "character_id": "player", "injury_id": "injury-1",
        "satisfied_conditions": ["정골의 진찰", "고정 처치"],
        "event_id": "treatment-start", "occurred_at": "서기 900년 1월 2일 축시",
        "current_shijin": 1,
    }
    args.update(overrides)
    return begin_injury_treatment(state, **args)


def test_injury_treatment_requires_all_and_only_declared_conditions():
    state = treatment_state()
    with pytest.raises(ValueError, match="all and only"):
        begin(state, satisfied_conditions=["정골의 진찰"])
    with pytest.raises(ValueError, match="all and only"):
        begin(state, satisfied_conditions=["정골의 진찰", "고정 처치", "임의 약초"])
    from app.domain.models import InjuryRecord
    assert InjuryRecord.model_validate(state.player.injuries[0]).status == "진행중"
    assert state.events == []


def test_injury_treatment_records_evidence_without_automatic_hp_or_mp_healing():
    state = treatment_state()
    updated = begin(state)
    injury = updated.player.injuries[0]
    assert injury["status"] == "치료중"
    assert injury["satisfied_treatment_conditions"] == ["정골의 진찰", "고정 처치"]
    assert injury["treatment_event_ids"] == ["treatment-start"]
    assert updated.player.hp == state.player.hp
    assert updated.player.mp == state.player.mp
    assert updated.events[-1].event_type == "부상 치료"
    assert updated.events[-1].conditions["phase"] == "시작"


def test_completed_treatment_marks_injury_recovered_and_lifts_explicit_incapacitation():
    state = begin(treatment_state())
    updated = complete_injury_treatment(
        state, character_id="player", injury_id="injury-1",
        event_id="treatment-complete", occurred_at="서기 900년 1월 2일 축시",
        current_shijin=1,
    )
    injury = updated.player.injuries[0]
    assert injury["status"] == "회복"
    assert injury["incapacitated"] is True
    assert injury["treatment_event_ids"] == ["treatment-start", "treatment-complete"]
    assert updated.player.hp == 100
    combat = start_combat_encounter(
        updated, encounter_id="after-treatment", participant_ids=["player", "npc"],
        turn_order=["player", "npc"], location_id="clinic",
        occurred_at="서기 900년 1월 2일 축시", current_shijin=1,
    )
    assert combat.combat_encounters[0].status == "진행중"


def test_injury_treatment_rejects_permanent_injuries_and_stale_time():
    with pytest.raises(ValueError, match="permanent injury"):
        begin(treatment_state(severity="영구"))
    with pytest.raises(ValueError, match="current world clock"):
        begin(treatment_state(), current_shijin=0)


def test_injury_treatment_completion_requires_a_recorded_start_event():
    state = treatment_state()
    forged = dict(state.player.injuries[0])
    forged["status"] = "치료중"
    forged["satisfied_treatment_conditions"] = ["정골의 진찰", "고정 처치"]
    forged["treatment_event_ids"] = []
    player = state.player.model_copy(update={"injuries": [forged]})
    state = GameState.model_validate({**state.model_dump(), "player": player.model_dump()})
    with pytest.raises(ValueError, match="start evidence"):
        complete_injury_treatment(
            state, character_id="player", injury_id="injury-1",
            event_id="forged-complete", occurred_at="서기 900년 1월 2일 축시",
            current_shijin=1,
        )


def test_injury_model_rejects_satisfied_conditions_not_declared_for_that_injury():
    injury = {
        "injury_id": "injury-1", "name": "골절", "severity": "중상",
        "treatment_conditions": ["정골의 진찰"],
        "satisfied_treatment_conditions": ["기공 치료"],
    }
    with pytest.raises(ValueError, match="declared prerequisites"):
        CharacterRecord(character_id="player", name="주인공", injuries=[injury])
