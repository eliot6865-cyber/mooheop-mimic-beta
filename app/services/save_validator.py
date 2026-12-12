"""Separate-process validator for immutable SQLite game snapshots.

This module is intentionally not called by player actions. Run it as a sidecar
process with access to the same SQLite volume after a snapshot has been written.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

from app.domain.models import GameState, SaveRecord
from app.services.canonical_rules_hash import compute_canonical_rules_hash
from app.services.persistence import SQLiteSaveStore


UNVERIFIED_RESULTS = {"미검증", "미연결", "검증 대기"}


def validate_and_attest_latest_save(
    store: SQLiteSaveStore,
    account_id: str,
    save_id: str,
    *,
    rule_version: str,
    world_version: str,
    validator_version: str,
    rules_hash: str | None = None,
    execution_id: str | None = None,
    validated_at: str | None = None,
) -> SaveRecord:
    """Validate the exact latest snapshot and append a new immutable attestation record."""
    if not isinstance(store, SQLiteSaveStore):
        raise TypeError("store must be a SQLiteSaveStore")
    for name, value in (
        ("account_id", account_id),
        ("save_id", save_id),
        ("rule_version", rule_version),
        ("world_version", world_version),
        ("validator_version", validator_version),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")

    active_hash = compute_canonical_rules_hash()
    if rules_hash is not None and rules_hash != active_hash:
        raise ValueError("validator rules hash does not match the preserved canonical sources")

    source = SaveRecord.model_validate(store.load(account_id, save_id).model_dump())
    latest = store.latest_save(account_id)
    if latest is None or latest.save_id != source.save_id:
        raise ValueError("only the latest account snapshot can be externally validated")
    if source.validation_result not in UNVERIFIED_RESULTS:
        raise ValueError("only an unverified snapshot can receive a new validation attestation")
    if source.rule_version != rule_version or source.world_version != world_version:
        raise ValueError("snapshot rule/world version does not match the active validator versions")
    if source.parent_save_id is not None:
        parent = store.load(account_id, source.parent_save_id)
        if parent.save_version >= source.save_version:
            raise ValueError("snapshot parent version must precede the snapshot version")

    # Revalidate the complete canonical state in this separate process.
    validated_state = GameState.model_validate(source.state.model_dump())
    now = datetime.now(timezone.utc).isoformat()
    record = SaveRecord(
        save_id=str(uuid4()),
        save_version=source.save_version + 1,
        created_at=now,
        in_game_datetime=source.in_game_datetime,
        parent_save_id=source.save_id,
        rule_version=rule_version,
        world_version=world_version,
        rules_hash=active_hash,
        validator_version=validator_version,
        validation_execution_id=execution_id or f"save-validation:{uuid4()}",
        last_validated_at=validated_at or now,
        validation_result="검증 통과",
        change_summary={
            "kind": "separate_process_validation_attestation",
            "source_save_id": source.save_id,
        },
        state=validated_state,
    )
    store.save(account_id, record)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and attest the latest Wuxia RPG SQLite save.")
    parser.add_argument("--database", default=os.getenv("WUXIA_SAVE_DB_PATH", "data/wuxia_saves.sqlite3"))
    parser.add_argument("--account-id")
    parser.add_argument("--save-id")
    parser.add_argument("--all-latest", action="store_true", help="validate each account's latest unverified snapshot")
    parser.add_argument("--rule-version", default=os.getenv("WUXIA_RULE_VERSION", "1.1"))
    parser.add_argument("--world-version", default=os.getenv("WUXIA_WORLD_VERSION", "2.0"))
    parser.add_argument("--validator-version", default=os.getenv("WUXIA_VALIDATOR_VERSION", "local-sidecar-1"))
    parser.add_argument("--rules-hash", default=os.getenv("WUXIA_RULES_HASH"))
    args = parser.parse_args()

    store = SQLiteSaveStore(args.database)
    if args.all_latest:
        if args.account_id or args.save_id:
            parser.error("--all-latest cannot be combined with --account-id or --save-id")
        results = []
        for account in store.list_account_ids():
            latest = store.latest_save(account)
            if latest is None or latest.validation_result not in UNVERIFIED_RESULTS:
                continue
            results.append(validate_and_attest_latest_save(
                store,
                account,
                latest.save_id,
                rule_version=args.rule_version,
                world_version=args.world_version,
                validator_version=args.validator_version,
                rules_hash=args.rules_hash,
            ))
        print(json.dumps([{
            "account_id": account,
            "save_id": record.save_id,
            "source_save_id": record.parent_save_id,
            "save_version": record.save_version,
            "validation_result": record.validation_result,
            "rules_hash": record.rules_hash,
            "validator_version": record.validator_version,
            "validation_execution_id": record.validation_execution_id,
        } for account, record in zip(
            [account for account in store.list_account_ids()
             if (store.latest_save(account) is not None and
                 store.latest_save(account).validation_result in UNVERIFIED_RESULTS)],
            results,
        )], ensure_ascii=False, sort_keys=True))
        return 0

    if not args.account_id or not args.save_id:
        parser.error("provide --account-id and --save-id, or use --all-latest")
    record = validate_and_attest_latest_save(
        store,
        args.account_id,
        args.save_id,
        rule_version=args.rule_version,
        world_version=args.world_version,
        validator_version=args.validator_version,
        rules_hash=args.rules_hash,
    )
    print(json.dumps({
        "save_id": record.save_id,
        "source_save_id": record.parent_save_id,
        "save_version": record.save_version,
        "validation_result": record.validation_result,
        "rules_hash": record.rules_hash,
        "validator_version": record.validator_version,
        "validation_execution_id": record.validation_execution_id,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["UNVERIFIED_RESULTS", "validate_and_attest_latest_save"]
