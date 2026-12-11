import pytest

from app.domain.models import CharacterRecord, EventRecord, GameState
from app.domain.npc_models import InformationRecord
from app.services.information import transmit_information


def information_state(*, visibility="공개", recipient_location="place-a"):
    source_event = EventRecord(
        event_id="source-event",
        occurred_at="서기 900년 1월 1일 자시",
        event_type="정보 원천",
        result="정보가 발생했다",
    )
    return GameState(
        player=CharacterRecord(character_id="player", name="주인공", location="place-a"),
        npcs=[
            CharacterRecord(character_id="npc-a", name="정보원", location="place-a"),
            CharacterRecord(character_id="npc-b", name="수신자", location=recipient_location),
        ],
        events=[source_event],
        information=[
            InformationRecord(
                information_id="info-source",
                subject_id="secret-subject",
                source_event_id="source-event",
                confidence="확인",
                visibility=visibility,
                summary="원본 사실",
                known_by=["npc-a"],
            )
        ],
        world_tick_shijin=2,
    )


def transmit(state, **overrides):
    args = {
        "transmission_id": "transmission-1",
        "source_information_id": "info-source",
        "sender_id": "npc-a",
        "recipient_id": "npc-b",
        "mode": "정확전달",
        "event_id": "event-transmission",
        "occurred_at": "서기 900년 1월 1일 축시",
        "current_shijin": 2,
    }
    args.update(overrides)
    return transmit_information(state, **args)


def test_accurate_information_transfer_adds_recipient_without_changing_source_confidence():
    state = information_state(visibility="비공개")
    updated = transmit(state)
    info = updated.information[0]
    assert info.known_by == ["npc-a", "npc-b"]
    assert info.confidence == "확인"
    assert info.visibility == "비공개"
    assert updated.information_transmissions[0].resulting_information_id == "info-source"


def test_rumor_creates_a_separate_low_confidence_version_and_preserves_private_visibility():
    state = information_state(visibility="비공개")
    updated = transmit(
        state,
        mode="소문",
        resulting_information_id="info-rumor",
        transmitted_summary="그곳에 비급이 숨겨져 있다는 소문이 있다",
    )
    rumor = next(info for info in updated.information if info.information_id == "info-rumor")
    assert rumor.confidence == "소문"
    assert rumor.visibility == "비공개"
    assert rumor.known_by == ["npc-a", "npc-b"]
    assert state.information[0].summary == "원본 사실"


def test_deliberate_distortion_is_marked_unverified_and_keeps_source_provenance():
    updated = transmit(
        information_state(),
        mode="왜곡",
        resulting_information_id="info-distorted",
        transmitted_summary="원본과 반대되는 주장",
    )
    distorted = next(info for info in updated.information if info.information_id == "info-distorted")
    assert distorted.confidence == "미검증"
    assert distorted.source_event_id == "source-event"
    assert updated.information_transmissions[0].mode == "왜곡"


def test_private_leak_is_visible_only_to_the_sender_and_named_recipient():
    updated = transmit(
        information_state(visibility="비공개"),
        mode="유출",
        resulting_information_id="info-leak",
        transmitted_summary="비밀이 외부 인물에게 새어나갔다",
    )
    leaked = next(info for info in updated.information if info.information_id == "info-leak")
    assert leaked.visibility == "비공개"
    assert set(leaked.known_by) == {"npc-a", "npc-b"}
    assert "player" not in leaked.known_by


@pytest.mark.parametrize(
    "overrides,match",
    [
        ({"sender_id": "player"}, "already know"),
        ({"mode": "유출"}, "reserved for private"),
        ({"current_shijin": 1}, "current world clock"),
    ],
)
def test_information_transmission_rejects_invalid_sender_location_mode_or_time(overrides, match):
    with pytest.raises(ValueError, match=match):
        transmit(information_state(), **overrides)


def test_information_transmission_rejects_missing_summary_and_duplicate_ids():
    state = information_state()
    with pytest.raises(ValueError, match="require a transmitted summary"):
        transmit(state, mode="소문", resulting_information_id="info-rumor")
    updated = transmit(state)
    with pytest.raises(ValueError, match="ID already exists"):
        transmit(updated, transmission_id="transmission-1", event_id="event-second")


def test_direct_information_transmission_requires_shared_location():
    state = information_state(recipient_location="far-away")
    with pytest.raises(ValueError, match="same location"):
        transmit(state)
