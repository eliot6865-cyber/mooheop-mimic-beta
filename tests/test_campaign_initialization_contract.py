"""Contract tests for campaign scaffolding and honest runtime readiness."""

from fastapi.testclient import TestClient

from app.main import app


def test_campaign_blueprint_exposes_canonical_fixed_start_without_creating_world():
    response = TestClient(app).get("/api/v1/campaign/blueprint")

    assert response.status_code == 200
    blueprint = response.json()
    assert blueprint["rule_version"] == "1.1"
    assert blueprint["world_version"] == "2.0"
    assert blueprint["start"] == {
        "gregorian": "0900-01-01T23:00:00",
        "shijin": "자시",
        "dynasty": "당",
        "emperor": "당 소종 이엽",
        "reign": "광화 3년",
        "capital": "장안",
        "secondary_capital": "낙양",
    }
    assert blueprint["player_character"] == "not_created"
    assert blueprint["starting_location"] == "selected_by_character_background"
    assert blueprint["initial_world_state"] == "seeded_on_first_campaign_creation"
    assert blueprint["external_validator"] == "not_connected"


def test_runtime_readiness_does_not_claim_a_playable_beta_before_required_integrations():
    response = TestClient(app).get("/api/v1/runtime/readiness")

    assert response.status_code == 200
    readiness = response.json()
    assert readiness["api"] == "ready"
    assert readiness["gameplay_session"] == "not_ready"
    assert readiness["playable_beta"] is False
    assert {
        "unverified_save_restart_gate",
        "campaign_initialization_from_confirmed_character",
        "gameplay_action_api_and_ui_integration",
        "external_save_validator",
        "verified_save_rules_hash_configuration",
        "free_deployment_persistent_storage",
    } <= set(readiness["blockers"])
    assert "verified_save_activation_and_rollback" not in readiness["blockers"]
    assert set(readiness["blockers"]) == set(readiness["blocker_messages"])
