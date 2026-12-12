from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from starlette.requests import Request

from app.main import app
import app.main as main_module
from app.services import kakao_auth
from app.services.account_runtime import AccountSessionRegistry


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def configure_auth(monkeypatch):
    monkeypatch.setenv("KAKAO_REST_API_KEY", "test-rest-key")
    monkeypatch.setenv("KAKAO_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("KAKAO_REDIRECT_URI", "http://localhost:8000/api/v1/auth/kakao/callback")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-session-signing-secret-with-enough-entropy")
    monkeypatch.setenv("COOKIE_SECURE", "false")


def test_login_redirect_sets_signed_state_cookie(client, monkeypatch):
    configure_auth(monkeypatch)
    response = client.get("/api/v1/auth/kakao/login", follow_redirects=False)

    assert response.status_code == 302
    parsed = urlparse(response.headers["location"])
    query = parse_qs(parsed.query)
    assert parsed.netloc == "kauth.kakao.com"
    assert query["client_id"] == ["test-rest-key"]
    assert query["redirect_uri"] == ["http://localhost:8000/api/v1/auth/kakao/callback"]
    assert query["response_type"] == ["code"]
    assert kakao_auth.verify_oauth_state(
        query["state"][0],
        response.cookies[kakao_auth.OAUTH_STATE_COOKIE_NAME],
        kakao_auth.load_config(),
    )
    assert "httponly" in response.headers["set-cookie"].lower()


def test_callback_rejects_missing_or_mismatched_state(client, monkeypatch):
    configure_auth(monkeypatch)
    response = client.get(
        "/api/v1/auth/kakao/callback?code=one-time-code&state=attacker",
    )
    assert response.status_code == 400


def test_callback_creates_signed_account_cookie_without_persisting_provider_token(client, monkeypatch):
    configure_auth(monkeypatch)
    monkeypatch.setattr(main_module, "exchange_authorization_code", lambda code, config: "temporary-access-token")
    monkeypatch.setattr(main_module, "fetch_kakao_account_id", lambda token: "kakao:123456789")

    login = client.get("/api/v1/auth/kakao/login", follow_redirects=False)
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    client.cookies.set(
        kakao_auth.OAUTH_STATE_COOKIE_NAME,
        login.cookies[kakao_auth.OAUTH_STATE_COOKIE_NAME],
        path="/api/v1/auth/kakao",
    )
    callback = client.get(
        "/api/v1/auth/kakao/callback",
        params={"code": "one-time-code", "state": state},
        follow_redirects=False,
    )

    assert callback.status_code == 303
    assert callback.headers["location"] == "/ui"
    session_cookie = callback.cookies[kakao_auth.SESSION_COOKIE_NAME]
    account_id = kakao_auth.read_session_cookie(session_cookie, kakao_auth.load_config())
    assert account_id == "kakao:123456789"
    assert "temporary-access-token" not in session_cookie


def test_me_requires_authentication_and_returns_only_local_account(client, monkeypatch):
    configure_auth(monkeypatch)
    assert client.get("/api/v1/auth/me").status_code == 401

    cookie = kakao_auth.issue_session_cookie("kakao:123456789", kakao_auth.load_config())
    client.cookies.set(kakao_auth.SESSION_COOKIE_NAME, cookie, path="/")
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert response.json() == {
        "authenticated": True,
        "account_id": "kakao:123456789",
        "provider": "kakao",
    }


def test_logout_clears_local_session_cookie(client, monkeypatch):
    configure_auth(monkeypatch)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()


def test_auth_endpoints_report_missing_secrets_without_leaking_configuration(client, monkeypatch):
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    monkeypatch.delenv("KAKAO_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("KAKAO_REDIRECT_URI", raising=False)
    monkeypatch.delenv("APP_SESSION_SECRET", raising=False)

    response = client.get("/api/v1/auth/kakao/login")
    assert response.status_code == 503
    assert response.json()["detail"] == "Kakao login is not configured"
    assert "test-client-secret" not in response.text



def test_account_runtime_registry_isolates_sessions_and_reuses_same_account():
    registry = AccountSessionRegistry()
    first = registry.get_or_create("kakao:1001")
    assert registry.get_or_create("kakao:1001") is first
    second = registry.get_or_create("kakao:2002")
    assert second is not first
    assert registry.account_count() == 2


def test_account_runtime_registry_rejects_untrusted_or_non_kakao_identity():
    registry = AccountSessionRegistry()
    with pytest.raises(ValueError, match="authenticated Kakao"):
        registry.get_or_create("attacker-selected-account")
    with pytest.raises(ValueError, match="authenticated Kakao"):
        registry.get_or_create("kakao:not-a-number")


def _request_with_session_cookie(token=None):
    headers = []
    if token is not None:
        headers.append((b"cookie", f"{kakao_auth.SESSION_COOKIE_NAME}={token}".encode()))
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/internal-test",
        "raw_path": b"/internal-test",
        "query_string": b"",
        "headers": headers,
        "server": ("testserver", 80),
        "client": ("testclient", 123),
    })


def test_authenticated_runtime_dependency_requires_verified_kakao_cookie(monkeypatch):
    configure_auth(monkeypatch)
    monkeypatch.setattr(main_module, "_account_sessions", AccountSessionRegistry())

    with pytest.raises(HTTPException) as error:
        main_module.get_authenticated_game_session(_request_with_session_cookie())

    assert error.value.status_code == 401


def test_authenticated_runtime_dependency_binds_verified_cookie_to_isolated_sessions(monkeypatch):
    configure_auth(monkeypatch)
    monkeypatch.setattr(main_module, "_account_sessions", AccountSessionRegistry())
    config = kakao_auth.load_config()
    first_cookie = kakao_auth.issue_session_cookie("kakao:1001", config)
    second_cookie = kakao_auth.issue_session_cookie("kakao:2002", config)

    first = main_module.get_authenticated_game_session(_request_with_session_cookie(first_cookie))
    same_account = main_module.get_authenticated_game_session(_request_with_session_cookie(first_cookie))
    other_account = main_module.get_authenticated_game_session(_request_with_session_cookie(second_cookie))

    assert same_account is first
    assert other_account is not first
