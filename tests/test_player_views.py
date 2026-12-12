import pytest

from app.domain.models import (
    CharacterRecord,
    EventRecord,
    GameState,
    InformationRecord,
    ItemRecord,
    QuestParticipationRecord,
    QuestRecord,
    RelationshipRecord,
)
from app.services.player_views import (
    get_player_dashboard,
    get_player_inventory,
    get_player_known_information,
    get_player_quest_journal,
    get_player_read_model,
    get_player_relationships,
)


def base_state():
    return GameState(
        player=CharacterRecord(
            character_id="player", name="주인공", currency_wen=1200,
            location="장안", core_stats={"STR": 20, "AGI": 30, "STA": 40, "DUR": 50, "SENSE": 60},
        ),
        npcs=[
            CharacterRecord(character_id="npc", name="NPC"),
            CharacterRecord(character_id="npc2", name="다른 NPC"),
        ],
    )


def test_player_dashboard_uses_canonical_clock_and_own_counters():
    state = base_state()
    state = GameState.model_validate({
        **state.model_dump(),
        "world_tick_shijin": 1,
        "items": [
            ItemRecord(item_id="held", category="도구", name="밧줄", quantity=2, weight=1,
                       owner_id="player", holder_id="player", current_location="장안",
                       acquisition_event_id="acq-held"),
            ItemRecord(item_id="stored", category="장비", name="검", quantity=1, weight=2,
                       owner_id="player", holder_id="npc", current_location="낙양",
                       acquisition_event_id="acq-stored"),
        ],
        "events": [
            EventRecord(event_id="acq-held", occurred_at="시각", related_entities=["held", "player"],
                        event_type="물품 획득", result="획득"),
            EventRecord(event_id="acq-stored", occurred_at="시각", related_entities=["stored", "player"],
                        event_type="물품 획득", result="획득"),
        ],
        "quests": [QuestRecord(quest_id="q1", status="진행중")],
        "quest_participations": [
            QuestParticipationRecord(quest_id="q1", character_id="player",
                                     accepted_at_shijin=1, status="진행중")
        ],
    })
    view = get_player_dashboard(state)
    assert view["world_clock"]["datetime"] == "서기 900년 1월 2일 축시"
    assert view["inventory"] == {
        "held_stack_count": 1, "held_item_quantity": 2,
        "owned_stack_count": 2, "owned_elsewhere_stack_count": 1,
    }
    assert view["quests"]["active"] == 1


def test_player_inventory_separates_ownership_from_physical_custody():
    state = base_state()
    state = GameState.model_validate({
        **state.model_dump(),
        "items": [
            ItemRecord(item_id="held", category="도구", name="밧줄", quantity=1, weight=1,
                       owner_id="player", holder_id="player", current_location="장안",
                       acquisition_event_id="acq-held"),
            ItemRecord(item_id="stored", category="장비", name="검", quantity=1, weight=2,
                       owner_id="player", holder_id="npc", current_location="낙양",
                       acquisition_event_id="acq-stored"),
            ItemRecord(item_id="borrowed", category="장비", name="창", quantity=1, weight=2,
                       owner_id="npc", holder_id="player", current_location="장안",
                       acquisition_event_id="acq-borrowed"),
        ],
        "events": [
            EventRecord(event_id="acq-held", occurred_at="시각", related_entities=["held", "player"],
                        event_type="물품 획득", result="획득"),
            EventRecord(event_id="acq-stored", occurred_at="시각", related_entities=["stored", "player"],
                        event_type="물품 획득", result="획득"),
            EventRecord(event_id="acq-borrowed", occurred_at="시각", related_entities=["borrowed", "npc"],
                        event_type="물품 획득", result="획득"),
        ],
    })
    view = get_player_inventory(state)
    assert [item["item_id"] for item in view["held"]] == ["held", "borrowed"]
    assert [item["item_id"] for item in view["owned_elsewhere"]] == ["stored"]


def test_quest_journal_excludes_quests_without_player_participation():
    state = base_state()
    state = GameState.model_validate({
        **state.model_dump(),
        "quests": [
            QuestRecord(quest_id="player-quest", objective="플레이어 임무"),
            QuestRecord(quest_id="other-quest", objective="타인 임무"),
        ],
        "quest_participations": [
            QuestParticipationRecord(quest_id="player-quest", character_id="player",
                                     accepted_at_shijin=0),
            QuestParticipationRecord(quest_id="other-quest", character_id="npc",
                                     accepted_at_shijin=0),
        ],
    })
    journal = get_player_quest_journal(state)
    assert len(journal) == 1
    assert journal[0]["quest"]["quest_id"] == "player-quest"


def test_known_information_hides_private_records_not_known_by_player():
    state = base_state()
    state = GameState.model_validate({
        **state.model_dump(),
        "events": [
            EventRecord(event_id="e1", occurred_at="시각", event_type="정보 출처", result="기록"),
            EventRecord(event_id="e2", occurred_at="시각", event_type="정보 출처", result="기록"),
            EventRecord(event_id="e3", occurred_at="시각", event_type="정보 출처", result="기록"),
        ],
        "information": [
            InformationRecord(
                information_id="public", subject_id="npc", source_event_id="e1",
                confidence="확인", visibility="공개", summary="공개된 소식",
            ),
            InformationRecord(
                information_id="known-private", subject_id="npc", source_event_id="e2",
                confidence="추정", visibility="비공개", summary="알고 있는 비밀",
                known_by=["player"],
            ),
            InformationRecord(
                information_id="hidden-private", subject_id="npc", source_event_id="e3",
                confidence="확인", visibility="비공개", summary="아직 모르는 비밀",
                known_by=["npc"],
            ),
        ],
    })
    known = get_player_known_information(state)
    assert {item["information_id"] for item in known} == {"public", "known-private"}


def test_relationship_view_contains_only_records_involving_player():
    state = base_state()
    state = GameState.model_validate({
        **state.model_dump(),
        "relationships": [
            RelationshipRecord(subject_id="player", target_id="npc", affection=30),
            RelationshipRecord(subject_id="npc", target_id="player", affection=20),
            RelationshipRecord(subject_id="npc", target_id="npc2", affection=99),
        ],
    })
    relationships = get_player_relationships(state)
    assert {(item["subject_id"], item["target_id"]) for item in relationships} == {
        ("player", "npc"), ("npc", "player")
    }


def test_player_read_model_rejects_uncreated_player():
    with pytest.raises(ValueError, match="not been created"):
        get_player_read_model(GameState())
