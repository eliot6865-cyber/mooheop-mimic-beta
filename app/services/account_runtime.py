"""Authenticated account-to-runtime-session binding with append-only SQLite autosaves.

Unverified snapshots are durable but are never activated after a process restart.
"""
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.domain.models import GameState
from app.services.persistence import SQLiteSaveStore, create_unverified_save_record
from app.services.session import GameSession


class UnverifiedSaveOnRestart(RuntimeError):
    """A durable account save exists but cannot safely be activated."""


class AccountSessionRegistry:
    """Provide one in-process GameSession per authenticated account."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        self._temporary_directory = None
        if database_path is None:
            self._temporary_directory = TemporaryDirectory(prefix="wuxia-test-saves-")
            path = Path(self._temporary_directory.name) / "saves.sqlite3"
        else:
            if str(database_path).strip() in {"", ":memory:"}:
                raise ValueError("database_path must be a persistent SQLite file")
            path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._store = SQLiteSaveStore(path)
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

    def _record_factory(self, account_id: str):
        def build_record(state: GameState):
            latest = self._store.latest_save(account_id)
            return create_unverified_save_record(
                save_id=str(uuid4()),
                save_version=(latest.save_version + 1) if latest else 1,
                created_at=datetime.now(timezone.utc).isoformat(),
                rule_version="1.1",
                world_version="2.0",
                parent_save_id=latest.save_id if latest else None,
                change_summary={"kind": "automatic_session_snapshot"},
                state=state,
            )
        return build_record

    def get_or_create(self, account_id: str) -> GameSession:
        account = self._validate_account_id(account_id)
        with self._lock:
            session = self._sessions.get(account)
            if session is not None:
                return session
            latest = self._store.latest_save(account)
            if latest is not None:
                raise UnverifiedSaveOnRestart(
                    "A durable save exists but is not externally verified; activation is blocked"
                )
            session = GameSession(
                GameState(),
                save_store=self._store,
                account_id=account,
                save_record_factory=self._record_factory(account),
            )
            self._sessions[account] = session
            return session

    def account_count(self) -> int:
        with self._lock:
            return len(self._sessions)

    def save_count(self, account_id: str) -> int:
        account = self._validate_account_id(account_id)
        return len(self._store.list_saves(account))

    def list_save_summaries(self, account_id: str) -> list[dict[str, object]]:
        """Return account-scoped save metadata without exposing snapshot state."""
        account = self._validate_account_id(account_id)
        return [
            {
                "save_id": record.save_id,
                "save_version": record.save_version,
                "created_at": record.created_at,
                "in_game_datetime": record.in_game_datetime,
                "parent_save_id": record.parent_save_id,
                "rule_version": record.rule_version,
                "world_version": record.world_version,
                "rules_hash": record.rules_hash,
                "validator_version": record.validator_version,
                "validation_execution_id": record.validation_execution_id,
                "last_validated_at": record.last_validated_at,
                "validation_result": record.validation_result,
                "rollback_save_id": record.rollback_save_id,
            }
            for record in self._store.list_saves(account)
        ]


__all__ = ["AccountSessionRegistry", "UnverifiedSaveOnRestart"]
