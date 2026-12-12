"""Kakao OAuth 2.0 login and signed, HTTP-only account session cookies.

Only the Kakao app-scoped user ID is retained as the local account identity.
OAuth access/refresh tokens and Kakao credentials are never stored in game saves.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


KAKAO_AUTHORIZE_URL = "https://kauth.kakao.com/oauth/authorize"
KAKAO_TOKEN_URL = "https://kauth.kakao.com/oauth/token"
KAKAO_USER_INFO_URL = "https://kapi.kakao.com/v2/user/me"
SESSION_COOKIE_NAME = "mooheop_session"
OAUTH_STATE_COOKIE_NAME = "mooheop_oauth_state"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 30
OAUTH_STATE_MAX_AGE_SECONDS = 10 * 60


class KakaoAuthError(RuntimeError):
    """Raised when Kakao authentication configuration or exchange fails."""


@dataclass(frozen=True)
class KakaoOAuthConfig:
    rest_api_key: str
    client_secret: str
    redirect_uri: str
    session_secret: str
    cookie_secure: bool


def load_config() -> KakaoOAuthConfig:
    values = {
        "KAKAO_REST_API_KEY": os.getenv("KAKAO_REST_API_KEY", "").strip(),
        "KAKAO_CLIENT_SECRET": os.getenv("KAKAO_CLIENT_SECRET", "").strip(),
        "KAKAO_REDIRECT_URI": os.getenv("KAKAO_REDIRECT_URI", "").strip(),
        "APP_SESSION_SECRET": os.getenv("APP_SESSION_SECRET", "").strip(),
    }
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise KakaoAuthError("Missing required authentication configuration: " + ", ".join(missing))
    redirect = urlsplit(values["KAKAO_REDIRECT_URI"])
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    if redirect.scheme != "https" and not (
        redirect.scheme == "http" and redirect.hostname in local_hosts
    ):
        raise KakaoAuthError("KAKAO_REDIRECT_URI must use HTTPS, except for localhost development")
    if len(values["APP_SESSION_SECRET"].encode("utf-8")) < 32:
        raise KakaoAuthError("APP_SESSION_SECRET must contain at least 32 bytes")
    return KakaoOAuthConfig(
        rest_api_key=values["KAKAO_REST_API_KEY"],
        client_secret=values["KAKAO_CLIENT_SECRET"],
        redirect_uri=values["KAKAO_REDIRECT_URI"],
        session_secret=values["APP_SESSION_SECRET"],
        cookie_secure=os.getenv("COOKIE_SECURE", "true").lower() not in {"0", "false", "no"},
    )


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _sign_payload(payload: dict[str, Any], secret: str) -> str:
    body = _b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signature = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return body + "." + _b64encode(signature)


def _verify_payload(token: str | None, secret: str, purpose: str) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    body, signature = token.rsplit(".", 1)
    expected = _b64encode(hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        payload = json.loads(_b64decode(body))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("purpose") != purpose:
        return None
    if not isinstance(payload.get("exp"), int) or payload["exp"] < int(time.time()):
        return None
    return payload


def create_oauth_state(config: KakaoOAuthConfig) -> str:
    return _sign_payload(
        {"purpose": "oauth_state", "nonce": secrets.token_urlsafe(32),
         "exp": int(time.time()) + OAUTH_STATE_MAX_AGE_SECONDS},
        config.session_secret,
    )


def verify_oauth_state(state: str | None, cookie_state: str | None, config: KakaoOAuthConfig) -> bool:
    if not state or not cookie_state or not hmac.compare_digest(state, cookie_state):
        return False
    return _verify_payload(state, config.session_secret, "oauth_state") is not None


def build_authorization_url(config: KakaoOAuthConfig, state: str) -> str:
    return KAKAO_AUTHORIZE_URL + "?" + urlencode({
        "client_id": config.rest_api_key,
        "redirect_uri": config.redirect_uri,
        "response_type": "code",
        "state": state,
    })


def _request_json(url: str, *, data: bytes | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    request = Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise KakaoAuthError("Kakao authentication request failed") from exc
    if not isinstance(result, dict):
        raise KakaoAuthError("Kakao returned an invalid response")
    return result


def exchange_authorization_code(code: str, config: KakaoOAuthConfig) -> str:
    form = urlencode({
        "grant_type": "authorization_code",
        "client_id": config.rest_api_key,
        "redirect_uri": config.redirect_uri,
        "code": code,
        "client_secret": config.client_secret,
    }).encode("ascii")
    result = _request_json(
        KAKAO_TOKEN_URL,
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    access_token = result.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise KakaoAuthError("Kakao did not return an access token")
    return access_token


def fetch_kakao_account_id(access_token: str) -> str:
    result = _request_json(
        KAKAO_USER_INFO_URL,
        headers={"Authorization": "Bearer " + access_token},
    )
    user_id = result.get("id")
    if isinstance(user_id, bool) or not isinstance(user_id, (str, int)) or not str(user_id):
        raise KakaoAuthError("Kakao did not return a valid app-scoped user ID")
    return "kakao:" + str(user_id)


def issue_session_cookie(account_id: str, config: KakaoOAuthConfig) -> str:
    if not account_id.startswith("kakao:") or not account_id[6:].isdigit():
        raise ValueError("account_id must be a Kakao app-scoped identity")
    return _sign_payload(
        {"purpose": "game_session", "sub": account_id,
         "exp": int(time.time()) + SESSION_MAX_AGE_SECONDS},
        config.session_secret,
    )


def read_session_cookie(token: str | None, config: KakaoOAuthConfig) -> str | None:
    payload = _verify_payload(token, config.session_secret, "game_session")
    account_id = payload.get("sub") if payload else None
    if not isinstance(account_id, str) or not account_id.startswith("kakao:") or not account_id[6:].isdigit():
        return None
    return account_id


__all__ = [
    "KakaoAuthError", "KakaoOAuthConfig", "SESSION_COOKIE_NAME",
    "OAUTH_STATE_COOKIE_NAME", "SESSION_MAX_AGE_SECONDS",
    "OAUTH_STATE_MAX_AGE_SECONDS", "load_config", "create_oauth_state",
    "verify_oauth_state", "build_authorization_url",
    "exchange_authorization_code", "fetch_kakao_account_id",
    "issue_session_cookie", "read_session_cookie",
]
