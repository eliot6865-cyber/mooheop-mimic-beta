"""Account-scoped append-only SQLite storage for canonical save snapshots.

This module stores and loads complete SaveRecord snapshots. It does not
authenticate account IDs, run the external validator, promote unverified saves,
or activate a restored game state.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.domain.calendar import format_world_datetime
from app.domain.models import GameState, SaveRecord


class SQLiteSaveStore:
    """Persist immutable save snapshots in isolated account namespaces."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = str(database_path)
        if not self.database_path.strip():
            raise ValueError("database_path must not be empty")
        if self.database_path == ":memory:":
            raise ValueError("database_path must be a persistent file; :memory: is not supported")
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS saves (
                    account_id TEXT NOT NULL,
                    save_id TEXT NOT NULL,
                    save_version INTEGER NOT NULL,
                    parent_save_id TEXT,
                    rollback_save_id TEXT,
                    validation_result TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (account_id, save_id),
                    FOREIGN KEY (account_id, parent_save_id)
                        REFERENCES saves (account_id, save_id),
                    FOREIGN KEY (account_id, rollback_save_id)
                        REFERENCES saves (account_id, save_id)
                )
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS saves_reject_update
                BEFORE UPDATE ON saves
                BEGIN
                    SELECT RAISE(ABORT, 'save records are append-only');
                END
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS saves_reject_delete
                BEFORE DELETE ON saves
                BEGIN
                    SELECT RAISE(ABORT, 'save records are append-only');
                END
                """
            )
            connection.commit()

    @staticmethod
    def _validate_account_id(account_id: str) -> str:
        if not isinstance(account_id, str) or not account_id.strip():
            raise ValueError("account_id must be a non-empty string")
        return account_id.strip()

    def save(self, account_id: str, record: SaveRecord) -> None:
        """Append one complete snapshot; never overwrite an existing save ID."""
        account = self._validate_account_id(account_id)
        validated = SaveRecord.model_validate(record.model_dump())
        payload = validated.model_dump_json()

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO saves (
                    account_id, save_id, save_version, parent_save_id,
                    rollback_save_id, validation_result, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account,
                    validated.save_id,
                    validated.save_version,
                    validated.parent_save_id,
                    validated.rollback_save_id,
                    validated.validation_result,
                    payload,
                ),
            )
            connection.commit()
        except sqlite3.IntegrityError as exc:
            connection.rollback()
            raise ValueError(
                "save ID already exists or parent/rollback save is missing in this account"
            ) from exc
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def save_if_latest(
        self,
        account_id: str,
        expected_latest_save_id: str | None,
        record: SaveRecord,
    ) -> None:
        """Atomically append only if the account's latest save is still the expected parent."""
        account = self._validate_account_id(account_id)
        if expected_latest_save_id is not None and (
            not isinstance(expected_latest_save_id, str) or not expected_latest_save_id.strip()
        ):
            raise ValueError("expected_latest_save_id must be non-empty or None")
        validated = SaveRecord.model_validate(record.model_dump())
        if validated.parent_save_id != expected_latest_save_id:
            raise ValueError("new save parent must equal expected latest save ID")
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT payload_json, save_id FROM saves
                WHERE account_id = ?
                ORDER BY rowid DESC
                LIMIT 1
                """,
                (account,),
            ).fetchone()
            if row is None:
                if expected_latest_save_id is not None or validated.save_version != 1:
                    raise ValueError("account latest save changed before append")
            else:
                latest = SaveRecord.model_validate_json(row["payload_json"])
                if latest.save_id != expected_latest_save_id:
                    raise ValueError("account latest save changed before append")
                if validated.save_version != latest.save_version + 1:
                    raise ValueError("new save version must immediately follow the latest save")
            connection.execute(
                """
                INSERT INTO saves (
                    account_id, save_id, save_version, parent_save_id,
                    rollback_save_id, validation_result, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account,
                    validated.save_id,
                    validated.save_version,
                    validated.parent_save_id,
                    validated.rollback_save_id,
                    validated.validation_result,
                    validated.model_dump_json(),
                ),
            )
            connection.commit()
        except sqlite3.IntegrityError as exc:
            connection.rollback()
            raise ValueError(
                "save ID already exists or parent/rollback save is missing in this account"
            ) from exc
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def load(self, account_id: str, save_id: str) -> SaveRecord:
        """Load one full snapshot without activating it as the current game state."""
        account = self._validate_account_id(account_id)
        if not isinstance(save_id, str) or not save_id.strip():
            raise ValueError("save_id must be a non-empty string")
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT payload_json FROM saves
                WHERE account_id = ? AND save_id = ?
                """,
                (account, save_id.strip()),
            ).fetchone()
        if row is None:
            raise KeyError("save not found in this account")
        return SaveRecord.model_validate_json(row["payload_json"])

    def latest_save(self, account_id: str) -> SaveRecord | None:
        """Return the most recently appended snapshot without activating it."""
        account = self._validate_account_id(account_id)
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT payload_json FROM saves
                WHERE account_id = ?
                ORDER BY rowid DESC
                LIMIT 1
                """,
                (account,),
            ).fetchone()
        if row is None:
            return None
        return SaveRecord.model_validate_json(row["payload_json"])

    def list_account_ids(self) -> list[str]:
        """Return account IDs with at least one immutable save record."""
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT DISTINCT account_id FROM saves ORDER BY account_id"
            ).fetchall()
        return [str(row["account_id"]) for row in rows]

    def list_saves(self, account_id: str) -> list[SaveRecord]:
        """Return this account's snapshots in insertion order."""
        account = self._validate_account_id(account_id)
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT payload_json FROM saves
                WHERE account_id = ?
                ORDER BY rowid
                """,
                (account,),
            ).fetchall()
        return [
            SaveRecord.model_validate_json(row["payload_json"])
            for row in rows
        ]


def create_unverified_save_record(
    *,
    save_id: str,
    save_version: int,
    created_at: str,
    rule_version: str,
    world_version: str,
    state: GameState,
    parent_save_id: str | None = None,
    change_summary=None,
) -> SaveRecord:
    """Build a timestamp-consistent snapshot without asserting external validation.

    IDs, versions, creation time, and parent linkage remain caller-supplied.
    The helper deliberately leaves validator metadata empty and sets the status
    to 미검증; it does not generate IDs or infer rule/world versions.
    """
    if not isinstance(state, GameState):
        raise TypeError("state must be a validated GameState")
    validated_state = GameState.model_validate(state.model_dump())
    return SaveRecord(
        save_id=save_id,
        save_version=save_version,
        created_at=created_at,
        in_game_datetime=format_world_datetime(validated_state.world_tick_shijin),
        parent_save_id=parent_save_id,
        rule_version=rule_version,
        world_version=world_version,
        validation_result="미검증",
        change_summary=change_summary,
        state=validated_state.model_copy(deep=True),
    )


def restore_verified_save_record(
    record: SaveRecord,
    *,
    expected_rule_version: str,
    expected_world_version: str,
    expected_rules_hash: str,
    expected_validator_version: str | None = None,
):
    """Return a detached state only from a matching externally verified record."""
    if not isinstance(record, SaveRecord):
        raise TypeError("record must be a validated SaveRecord")
    for name, value in (
        ("expected_rule_version", expected_rule_version),
        ("expected_world_version", expected_world_version),
        ("expected_rules_hash", expected_rules_hash),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
    if record.validation_result not in {"검증 통과", "롤백 완료"}:
        raise ValueError("only externally verified saves or verified rollback snapshots can be restored")
    if record.rule_version != expected_rule_version:
        raise ValueError("save rule version does not match the active rules")
    if record.world_version != expected_world_version:
        raise ValueError("save world version does not match the active world")
    if record.rules_hash != expected_rules_hash:
        raise ValueError("save rules hash does not match the active rules")
    if (
        expected_validator_version is not None
        and record.validator_version != expected_validator_version
    ):
        raise ValueError("save validator version does not match the active validator")
    return record.state.model_copy(deep=True)


def restore_verified_game_state(
    store: SQLiteSaveStore,
    account_id: str,
    save_id: str,
    *,
    expected_rule_version: str,
    expected_world_version: str,
    expected_rules_hash: str,
    expected_validator_version: str | None = None,
):
    """Load and validate a verified snapshot without activating a running session."""
    record = store.load(account_id, save_id)
    return restore_verified_save_record(
        record,
        expected_rule_version=expected_rule_version,
        expected_world_version=expected_world_version,
        expected_rules_hash=expected_rules_hash,
        expected_validator_version=expected_validator_version,
    )


__all__ = [
    "SQLiteSaveStore",
    "create_unverified_save_record",
    "restore_verified_game_state",
    "restore_verified_save_record",
]
