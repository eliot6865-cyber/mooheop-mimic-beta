"""Authenticated account-to-runtime-session binding.

Sessions are isolated by the verified local account ID. Until the external
save validator is connected, this registry is intentionally process-local:
it never activates unverified SQLite snapshots after a restart.
"""
from threading import RLock

from app.domain.models import GameState
from app.services.session import GameSession


class AccountSessionRegistry:
    """Provide one in-process GameSession per authenticated account."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._sessions: dict[str, GameSession] = {}

    @staticmethod
    def _validate_account_id(account_id: str) -> str:
        if (
            not isinstance(account_id, str)
            or not account_id.startswith("kakao:")
            or not account_id[6:].isdigit()
        ):
            raise ValueError("account_id must be an authenticated Kakao account identity")
        return account_id

    def get_or_create(self, account_id: str) -> GameSession:
        account = self._validate_account_id(account_id)
        with self._lock:
            session = self._sessions.get(account)
            if session is None:
                session = GameSession(GameState())
                self._sessions[account] = session
            return session

    def account_count(self) -> int:
        with self._lock:
            return len(self._sessions)


__all__ = ["AccountSessionRegistry"]
