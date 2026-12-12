import pytest

from app.services.account_runtime import AccountSessionRegistry
from app.services.canonical_rules_hash import compute_canonical_rules_hash
from app.services.persistence import SQLiteSaveStore
from app.services.save_validator import validate_and_attest_latest_save


def test_separate_process_validator_appends_verified_snapshot_and_enables_restart(tmp_path):
    database = tmp_path / "sidecar-validation.sqlite3"
    account = "kakao:72101"
    registry = AccountSessionRegistry(database)
    session = registry.get_or_create(account)
    session.apply(lambda state: state.model_copy(update={"world_state": {"checkpoint": "validated"}}))
    store = SQLiteSaveStore(database)
    source = store.latest_save(account)
    assert source is not None
    assert source.validation_result == "미검증"

    attested = validate_and_attest_latest_save(
        store,
        account,
        source.save_id,
        rule_version="1.1",
        world_version="2.0",
        validator_version="local-sidecar-1",
        rules_hash=compute_canonical_rules_hash(),
        execution_id="sidecar-run-1",
    )

    assert attested.validation_result == "검증 통과"
    assert attested.parent_save_id == source.save_id
    assert attested.save_version == source.save_version + 1
    assert attested.state.world_state == {"checkpoint": "validated"}
    assert store.load(account, source.save_id).validation_result == "미검증"

    restarted = AccountSessionRegistry(
        database,
        expected_rules_hash=compute_canonical_rules_hash(),
        expected_validator_version="local-sidecar-1",
    )
    restored = restarted.get_or_create(account)
    assert restored.snapshot().world_state == {"checkpoint": "validated"}


def test_separate_process_validator_rejects_stale_source_and_preserves_latest(tmp_path):
    database = tmp_path / "sidecar-stale.sqlite3"
    account = "kakao:72102"
    registry = AccountSessionRegistry(database)
    session = registry.get_or_create(account)
    session.apply(lambda state: state.model_copy(update={"world_state": {"step": 1}}))
    store = SQLiteSaveStore(database)
    stale = store.latest_save(account)
    assert stale is not None
    session.apply(lambda state: state.model_copy(update={"world_state": {"step": 2}}))
    latest = store.latest_save(account)
    assert latest is not None and latest.save_id != stale.save_id

    with pytest.raises(ValueError, match="only the latest"):
        validate_and_attest_latest_save(
            store,
            account,
            stale.save_id,
            rule_version="1.1",
            world_version="2.0",
            validator_version="local-sidecar-1",
        )

    assert store.latest_save(account).save_id == latest.save_id


def test_separate_process_validator_rejects_wrong_rules_hash_and_version(tmp_path):
    database = tmp_path / "sidecar-mismatch.sqlite3"
    account = "kakao:72103"
    registry = AccountSessionRegistry(database)
    registry.get_or_create(account).apply(
        lambda state: state.model_copy(update={"world_state": {"safe": True}})
    )
    store = SQLiteSaveStore(database)
    source = store.latest_save(account)
    assert source is not None

    with pytest.raises(ValueError, match="rules hash"):
        validate_and_attest_latest_save(
            store,
            account,
            source.save_id,
            rule_version="1.1",
            world_version="2.0",
            validator_version="local-sidecar-1",
            rules_hash="sha256:wrong",
        )
    with pytest.raises(ValueError, match="rule/world version"):
        validate_and_attest_latest_save(
            store,
            account,
            source.save_id,
            rule_version="wrong",
            world_version="2.0",
            validator_version="local-sidecar-1",
        )
    assert store.latest_save(account).validation_result == "미검증"
