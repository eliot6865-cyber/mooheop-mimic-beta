"""Input-boundary tests for deterministic character roll previews."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize(
    "core_stat_rolls",
    [
        {"STR": 50, "AGI": 50, "STA": 50, "DUR": 50},
        {"STR": 50, "AGI": 50, "STA": 50, "DUR": 50, "SENSE": 50, "LUCK": 50},
        {"STR": 0, "AGI": 50, "STA": 50, "DUR": 50, "SENSE": 50},
        {"STR": 50, "AGI": 50, "STA": 50, "DUR": 50, "SENSE": 101},
    ],
)
def test_preview_rejects_incomplete_extra_or_out_of_range_core_rolls(core_stat_rolls):
    response = TestClient(app).post(
        "/api/v1/character/roll-preview",
        json={
            "talent_roll": 50,
            "core_stat_rolls": core_stat_rolls,
        },
    )

    assert response.status_code == 422



@pytest.mark.parametrize("constitution_roll", [0, 1001, True, 964.5])
def test_preview_rejects_constitution_rarity_outside_strict_d1000(constitution_roll):
    response = TestClient(app).post(
        "/api/v1/character/roll-preview",
        json={
            "talent_roll": 50,
            "core_stat_rolls": {
                "STR": 50, "AGI": 50, "STA": 50, "DUR": 50, "SENSE": 50,
            },
            "constitution_roll": constitution_roll,
        },
    )

    assert response.status_code == 422


def test_preview_rejects_non_integer_rolls_and_unknown_fields():
    client = TestClient(app)
    base = {
        "talent_roll": 50,
        "core_stat_rolls": {
            "STR": 50,
            "AGI": 50,
            "STA": 50,
            "DUR": 50,
            "SENSE": 50,
        },
    }

    non_integer = client.post(
        "/api/v1/character/roll-preview",
        json={**base, "talent_roll": "50"},
    )
    unknown_field = client.post(
        "/api/v1/character/roll-preview",
        json={**base, "player_id": "untrusted-caller-value"},
    )

    assert non_integer.status_code == 422
    assert unknown_field.status_code == 422
