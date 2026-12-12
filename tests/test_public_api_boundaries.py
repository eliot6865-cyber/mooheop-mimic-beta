"""Regression guards for public API boundaries before account auth exists."""

from app.main import app


def test_player_and_session_state_are_not_exposed_as_public_api_routes():
    """Player state must remain behind trusted account/session binding.

    Player read projections and action adapters exist as internal services, but
    the application does not yet have an authenticated account identity or a
    production session-selection policy. Do not accidentally publish these
    services through unauthenticated HTTP routes in the meantime.
    """
    public_paths = {
        route.path
        for route in app.routes
        if hasattr(route, "path")
    }

    assert not any(
        path.startswith(("/api/v1/player", "/api/v1/session"))
        for path in public_paths
    )


def test_campaign_blueprint_and_readiness_do_not_claim_playable_beta():
    """A connected API scaffold is not a playable campaign/session."""
    from fastapi.testclient import TestClient

    client = TestClient(app)
    blueprint = client.get("/api/v1/campaign/blueprint")
    readiness = client.get("/api/v1/runtime/readiness")

    assert blueprint.status_code == 200
    assert blueprint.json()["player_character"] == "not_created"
    assert blueprint.json()["initial_world_state"] == "not_generated"
    assert readiness.status_code == 200
    assert readiness.json()["gameplay_session"] == "not_ready"
    assert readiness.json()["playable_beta"] is False
    assert "authenticated_account_identity" in readiness.json()["blockers"]
    assert "durable_session_action_commits" in readiness.json()["blockers"]
