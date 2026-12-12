"""Deterministic hash for the preserved canonical rule sources."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path


CANONICAL_DOCUMENT_COUNT = 7
APPROVED_ADDENDUM = Path("docs/APPROVED_RULES_ADDENDUM_2026-12-11.md")


def compute_canonical_rules_hash(repo_root: str | Path | None = None) -> str:
    """Hash the seven immutable source books plus the separately approved addendum."""
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    if repo_root is None and not (root / "docs" / "canon").is_dir():
        root = Path.cwd()
    canonical_dir = root / "docs" / "canon"
    canonical_files = sorted(canonical_dir.glob("*.md"), key=lambda item: item.name)
    if len(canonical_files) != CANONICAL_DOCUMENT_COUNT:
        raise ValueError(
            f"expected exactly {CANONICAL_DOCUMENT_COUNT} canonical documents, "
            f"found {len(canonical_files)}"
        )
    addendum = root / APPROVED_ADDENDUM
    if not addendum.is_file():
        raise ValueError("approved rules addendum is missing")

    digest = sha256()
    for path in [*canonical_files, addendum]:
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}"


if __name__ == "__main__":
    print(compute_canonical_rules_hash())


__all__ = ["CANONICAL_DOCUMENT_COUNT", "compute_canonical_rules_hash"]
