from pathlib import Path

import pytest

from app.services.canonical_rules_hash import compute_canonical_rules_hash


def test_canonical_rules_hash_includes_seven_source_books_and_approved_addendum(tmp_path):
    canonical_dir = tmp_path / "docs" / "canon"
    canonical_dir.mkdir(parents=True)
    for index in range(7):
        (canonical_dir / f"source-{index}.md").write_text(f"source {index}", encoding="utf-8")
    addendum = tmp_path / "docs" / "APPROVED_RULES_ADDENDUM_2026-12-11.md"
    addendum.write_text("approved addition", encoding="utf-8")

    first = compute_canonical_rules_hash(tmp_path)
    assert first.startswith("sha256:")
    assert first == compute_canonical_rules_hash(tmp_path)

    addendum.write_text("changed approved addition", encoding="utf-8")
    assert compute_canonical_rules_hash(tmp_path) != first


def test_canonical_rules_hash_rejects_missing_or_extra_source_books(tmp_path):
    canonical_dir = tmp_path / "docs" / "canon"
    canonical_dir.mkdir(parents=True)
    (tmp_path / "docs" / "APPROVED_RULES_ADDENDUM_2026-12-11.md").write_text("approved", encoding="utf-8")
    for index in range(6):
        (canonical_dir / f"source-{index}.md").write_text(f"source {index}", encoding="utf-8")

    with pytest.raises(ValueError, match="exactly 7"):
        compute_canonical_rules_hash(tmp_path)

    (canonical_dir / "source-6.md").write_text("source 6", encoding="utf-8")
    (canonical_dir / "extra.md").write_text("extra", encoding="utf-8")
    with pytest.raises(ValueError, match="exactly 7"):
        compute_canonical_rules_hash(tmp_path)
