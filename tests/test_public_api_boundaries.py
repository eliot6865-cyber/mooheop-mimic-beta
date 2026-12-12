"""Regression guards for authenticated player API boundaries."""

from app.main import app


def test_player_view_is_exposed_only_as_an_authenticated_read_route():
    """Only the player projection route is public, and it requires a session."""
    public_paths = {
        route.path
        for route in app.routes
        if hasattr(route, "path")
    }

    assert "/api/v1/player/view" in public_paths
    assert not any(
        path.startswith("/api/v1/session")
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
    assert blueprint.json()["initial_world_state"] == "seeded_on_first_campaign_creation"
    assert readiness.status_code == 200
    assert readiness.json()["gameplay_session"] == "not_ready"
    assert readiness.json()["playable_beta"] is False
    assert "authenticated_account_identity" not in readiness.json()["blockers"]
    assert "player_read_api_session_binding" not in readiness.json()["blockers"]
    assert "unverified_save_restart_gate" in readiness.json()["blockers"]



def test_player_view_requires_a_valid_kakao_session(monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("KAKAO_REST_API_KEY", "test-rest-key")
    monkeypatch.setenv("KAKAO_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("KAKAO_REDIRECT_URI", "http://localhost:8000/api/v1/auth/kakao/callback")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-session-signing-secret-with-enough-entropy")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    client = TestClient(app)
    response = client.get("/api/v1/player/view")
    assert response.status_code == 401


def test_player_view_does_not_expose_uncreated_or_other_account_state(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_module
    from app.domain.models import CharacterRecord, GameState
    from app.services.account_runtime import AccountSessionRegistry
    from app.services import kakao_auth

    monkeypatch.setenv("KAKAO_REST_API_KEY", "test-rest-key")
    monkeypatch.setenv("KAKAO_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("KAKAO_REDIRECT_URI", "http://localhost:8000/api/v1/auth/kakao/callback")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-session-signing-secret-with-enough-entropy")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    registry = AccountSessionRegistry()
    monkeypatch.setattr(main_module, "_account_sessions", registry)
    config = kakao_auth.load_config()
    client = TestClient(app)

    empty_cookie = kakao_auth.issue_session_cookie("kakao:1001", config)
    client.cookies.set(kakao_auth.SESSION_COOKIE_NAME, empty_cookie, path="/")
    empty = client.get("/api/v1/player/view")
    assert empty.status_code == 409

    player_state = GameState(player=CharacterRecord(
        character_id="player-a", name="계정 A", core_stats={
            "STR": 10, "AGI": 10, "STA": 10, "DUR": 10, "SENSE": 10
        }
    ))
    registry.get_or_create("kakao:1001")._state = player_state
    view = client.get("/api/v1/player/view")
    assert view.status_code == 200
    assert view.json()["dashboard"]["character"]["name"] == "계정 A"

    other_cookie = kakao_auth.issue_session_cookie("kakao:2002", config)
    client.cookies.set(kakao_auth.SESSION_COOKIE_NAME, other_cookie, path="/")
    other = client.get("/api/v1/player/view")
    assert other.status_code == 409
