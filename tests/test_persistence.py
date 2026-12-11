from decimal import Decimal

import pytest

from app.domain.models import GameState, ItemRecord, SaveRecord
from app.services.persistence import SQLiteSaveStore


def save_record(save_id, *, parent=None, rollback=None, validation="미검증"):
    return SaveRecord(
        save_id=save_id,
        save_version=1,
        created_at="2026-12-11T00:00:00Z",
        in_game_datetime="서기 900년 1월 1일 자시",
        parent_save_id=parent,
        rule_version="1.1",
        world_version="2.0",
        validation_result=validation,
        rollback_save_id=rollback,
        state=GameState(),
    )


def test_sqlite_save_store_round_trips_complete_save_record(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    record = save_record("save-one")
    store.save("account-a", record)

    loaded = store.load("account-a", "save-one")
    assert loaded.model_dump() == record.model_dump()
    assert [item.save_id for item in store.list_saves("account-a")] == ["save-one"]


def test_sqlite_save_store_isolates_accounts_and_save_id_namespaces(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    account_a = save_record("same-save-id")
    account_b = save_record("same-save-id", validation="검증 대기")

    store.save("account-a", account_a)
    store.save("account-b", account_b)

    assert store.load("account-a", "same-save-id").validation_result == "미검증"
    assert store.load("account-b", "same-save-id").validation_result == "검증 대기"
    assert len(store.list_saves("account-a")) == 1
    assert len(store.list_saves("account-b")) == 1


def test_sqlite_save_store_is_append_only_and_rejects_duplicate_ids(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    store.save("account-a", save_record("save-one"))
    with pytest.raises(ValueError, match="save ID already exists"):
        store.save("account-a", save_record("save-one", validation="검증 대기"))
    assert len(store.list_saves("account-a")) == 1
    assert store.load("account-a", "save-one").validation_result == "미검증"


def test_sqlite_save_store_requires_parent_and_rollback_references_in_same_account(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    with pytest.raises(ValueError, match="parent/rollback save is missing"):
        store.save("account-a", save_record("orphan", parent="missing-parent"))
    with pytest.raises(ValueError, match="parent/rollback save is missing"):
        store.save("account-a", save_record("orphan-rollback", rollback="missing-rollback"))

    store.save("account-a", save_record("base"))
    store.save(
        "account-a",
        save_record("child", parent="base", rollback="base"),
    )
    assert store.load("account-a", "child").parent_save_id == "base"
    assert store.load("account-a", "child").rollback_save_id == "base"


def test_sqlite_save_store_does_not_expose_another_accounts_saves(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    store.save("account-a", save_record("private-save"))
    with pytest.raises(KeyError, match="save not found"):
        store.load("account-b", "private-save")
    assert store.list_saves("account-b") == []


def test_sqlite_save_store_rejects_blank_account_or_save_ids(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    with pytest.raises(ValueError, match="account_id"):
        store.save("   ", save_record("save-one"))
    store.save("account-a", save_record("save-one"))
    with pytest.raises(ValueError, match="save_id"):
        store.load("account-a", " ")



def test_sqlite_save_store_rejects_parent_reference_from_another_account(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    store.save("account-a", save_record("account-a-base"))
    with pytest.raises(ValueError, match="parent/rollback save is missing"):
        store.save(
            "account-b",
            save_record("account-b-child", parent="account-a-base"),
        )
    assert store.list_saves("account-b") == []



def test_sqlite_save_store_preserves_decimal_item_weight(tmp_path):
    store = SQLiteSaveStore(tmp_path / "saves.sqlite3")
    record = save_record("save-decimal-weight")
    item = ItemRecord(
        item_id="item-decimal",
        category="잡화",
        name="정밀 무게 물품",
        quantity=1,
        weight=Decimal("1.25"),
    )
    state = record.state.model_copy(update={"items": [item]})
    record = record.model_copy(update={"state": state})
    store.save("account-a", record)

    loaded = store.load("account-a", "save-decimal-weight")
    assert isinstance(loaded.state.items[0].weight, Decimal)
    assert loaded.state.items[0].weight == Decimal("1.25")



def test_sqlite_save_store_rejects_ephemeral_memory_database_path():
    with pytest.raises(ValueError, match="persistent file"):
        SQLiteSaveStore(":memory:")
