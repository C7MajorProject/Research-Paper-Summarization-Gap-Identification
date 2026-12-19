"""Deterministic, seed-42 split helpers shared by dataset loaders (M1-007).

Assignment rule: hash ``sha256(f"{seed}:{dataset}:{item_id}")``; sort item ids
by ``(hash, item_id)`` and alternate ``dev`` / ``test``.  This gives a
reproducible, balanced 50/50 partition at the paper/item level without any
dependency on local file order or Python's randomised ``hash``.
"""
from __future__ import annotations

import hashlib
from collections import Counter
from typing import Iterable, Literal

Split = Literal["dev", "test"]
DEFAULT_SEED = 42


def split_key(item_id: str, *, dataset: str, seed: int = DEFAULT_SEED) -> str:
    """Return the hex SHA-256 sort key for a split decision."""
    return hashlib.sha256(f"{seed}:{dataset}:{item_id}".encode("utf-8")).hexdigest()


def assign_half(
    item_ids: Iterable[str],
    *,
    dataset: str,
    seed: int = DEFAULT_SEED,
) -> dict[str, Split]:
    """Assign each unique id to ``dev`` or ``test`` (alternating hash rank)."""
    unique = sorted({str(item_id).strip() for item_id in item_ids if str(item_id).strip()})
    if not unique:
        return {}
    ranked = sorted(unique, key=lambda item_id: (split_key(item_id, dataset=dataset, seed=seed), item_id))
    return {item_id: ("dev" if index % 2 == 0 else "test") for index, item_id in enumerate(ranked)}


def split_counts(splits: dict[str, str]) -> dict[str, int]:
    """Count dev/test assignments in a split mapping."""
    counts = Counter(splits.values())
    return {"dev": counts.get("dev", 0), "test": counts.get("test", 0)}


def validate_splits(splits: dict[str, str]) -> None:
    """Raise ``ValueError`` unless every split value is ``dev`` or ``test``."""
    bad = {key: value for key, value in splits.items() if value not in {"dev", "test"}}
    if bad:
        raise ValueError(f"Invalid split values: {sorted(bad.items())[:5]}")
