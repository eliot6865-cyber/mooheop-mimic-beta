"""Contract tests for preview-only character creation API."""

from fastapi.testclient import TestClient

import app.main as main


def test_random_character_preview_uses_only_supported_rolls_and_never_commits(monkeypatch):
    """Server rolls confirmed fields while preserving unresolved raw values."""
    rolls = iter([0, 54, 55, 84, 85, 95, 96, 98, 99])
    monkeypatch.setattr(main.secrets, "randbelow", lambda upper: next(rolls))

    response = TestClient(main.app).post(
        "/api/v1/character/roll-preview/random",
        json={"weapon_type": "검"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["roll_source"] == "server_secure_random"
    assert result["committed"] is False
    assert result["preview_only"] is True

    assert result["talent"] == {
        "roll": 1,
        "grade": "범부",
        "simultaneous_meditation_method_limit": 1,
    }
    assert {
        stat: result["core_stats"][stat]["roll"]
        for stat in ("STR", "AGI", "STA", "DUR", "SENSE")
    } == {
        "STR": 55,
        "AGI": 56,
        "STA": 85,
        "DUR": 86,
        "SENSE": 96,
    }
    assert result["weapon_affinity"]["roll"] == 97
    assert result["weapon_affinity"]["grade"] == "천부적"
    assert result["unclassified_d100_rolls"] == {
        "constitution": 99,
        "yin_yang": 100,
    }
    assert result["creation_field_status"]["constitution"]["status"] == "raw_roll_only"
    assert result["creation_field_status"]["yin_yang"]["status"] == "raw_roll_only"
    assert result["hp_preview"]["final_max_hp"] is None
    assert "realm_and_substage" in result["unresolved_creation_fields"]
    assert "meridians_and_dantian" in result["unresolved_creation_fields"]


def test_random_character_preview_rejects_blank_weapon_type():
    response = TestClient(main.app).post(
        "/api/v1/character/roll-preview/random",
        json={"weapon_type": "   "},
    )

    assert response.status_code == 422
