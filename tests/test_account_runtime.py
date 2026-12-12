import pytest

from app.services.account_runtime import AccountSessionRegistry, UnverifiedSaveOnRestart


def test_account_session_registry_autosaves_every_committed_transition(tmp_path):
    database = tmp_path / "account-saves.sqlite3"
    registry = AccountSessionRegistry(database)
    session = registry.get_or_create("kakao:12345")

    first = session.apply(
        lambda state: state.model_copy(update={"world_state": {"marker": "first"}})
    )
    second = session.apply(
        lambda state: state.model_copy(update={"world_state": {"marker": "second"}})
    )

    assert second.world_state["marker"] == "second"
    assert registry.save_count("kakao:12345") == 2

    from app.services.persistence import SQLiteSaveStore

    store = SQLiteSaveStore(database)
    records = store.list_saves("kakao:12345")
    assert [record.save_version for record in records] == [1, 2]
    assert records[0].validation_result == "미검증"
    assert records[1].validation_result == "미검증"
    assert records[1].parent_save_id == records[0].save_id
    assert records[0].state.world_state == first.world_state
    assert records[1].state.world_state == second.world_state


def test_account_session_registry_never_activates_unverified_save_after_restart(tmp_path):
    database = tmp_path / "restart-gate.sqlite3"
    first_process = AccountSessionRegistry(database)
    session = first_process.get_or_create("kakao:23456")
    session.apply(
        lambda state: state.model_copy(update={"world_state": {"saved": True}})
    )

    restarted_process = AccountSessionRegistry(database)
    with pytest.raises(UnverifiedSaveOnRestart, match="not externally verified"):
        restarted_process.get_or_create("kakao:23456")


def test_account_session_registry_isolates_accounts_and_validates_identity(tmp_path):
    registry = AccountSessionRegistry(tmp_path / "isolation.sqlite3")
    a = registry.get_or_create("kakao:34567")
    b = registry.get_or_create("kakao:45678")
    a.apply(lambda state: state.model_copy(update={"world_state": {"owner": "a"}}))

    assert a.snapshot().world_state == {"owner": "a"}
    assert b.snapshot().world_state == {}
    assert registry.save_count("kakao:34567") == 1
    assert registry.save_count("kakao:45678") == 0
    with pytest.raises(ValueError, match="authenticated Kakao"):
        registry.get_or_create("not-an-authenticated-account")


def test_account_session_registry_rejects_ephemeral_or_blank_database_paths():
    with pytest.raises(ValueError, match="persistent SQLite file"):
        AccountSessionRegistry(":memory:")
    with pytest.raises(ValueError, match="persistent SQLite file"):
        AccountSessionRegistry("   ")

def test_save_summaries_expose_metadata_but_never_snapshot_state(tmp_path):
    registry = AccountSessionRegistry(tmp_path / "save-summaries.sqlite3")
    session = registry.get_or_create("kakao:56789")
    session.apply(lambda state: state.model_copy(update={"world_state": {"private_marker": "do-not-expose"}}))

    summaries = registry.list_save_summaries("kakao:56789")
    assert len(summaries) == 1
    assert summaries[0]["save_version"] == 1
    assert summaries[0]["validation_result"] == "미검증"
    assert "state" not in summaries[0]
    assert "private_marker" not in str(summaries[0])
    assert registry.list_save_summaries("kakao:67890") == []
