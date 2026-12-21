"""Deterministic 50-pair evaluation set for M2-042 (25 duplicates, 25 near-misses)."""
from __future__ import annotations

from typing import Any

from csmc07.retrieval.dedup import deduplicate
from csmc07.retrieval.normalize import canonical_key
from csmc07.schemas import Author, PaperRecord, make_paper_id, utcnow


def _rec(title: str, *, year: int, author: str = "Ada Lovelace", provider: str = "semantic_scholar", **extra) -> PaperRecord:
    data: dict[str, Any] = {
        "title": title,
        "authors": [Author(name=author)] if author else [],
        "year": year,
        "provider": provider,
        "retrieved_at": utcnow(),
    }
    data.update(extra)
    key = canonical_key(type("View", (), data)())
    return PaperRecord(paper_id=make_paper_id(key), **data)


def build_eval_pairs() -> list[dict[str, Any]]:
    """Return 50 labelled pairs (25 expected merges, 25 expected non-merges)."""
    pairs: list[dict[str, Any]] = []

    def add(category: str, expected: bool, a: PaperRecord, b: PaperRecord) -> None:
        pairs.append({"category": category, "expected_merge": expected, "a": a, "b": b})

    # ---- 25 duplicates -------------------------------------------------
    for i in range(5):
        a = _rec(f"Duplicate Copy Number {i}", year=2026)
        b = _rec(f"Duplicate Copy Number {i}", year=2026)
        add("duplicate:exact-copy", True, a, b)

    doi_variants = [
        ("10.1000/dup.1", "https://doi.org/10.1000/DUP.1"),
        ("10.1000/dup.2", "doi:10.1000/dup.2"),
        ("10.1000/dup.3", " 10.1000/DUP.3. "),
        ("10.1000/dup.4", "http://dx.doi.org/10.1000/dup.4"),
        ("10.1000/dup.5", "DOI: 10.1000/Dup.5"),
    ]
    for i, (d1, d2) in enumerate(doi_variants):
        add(
            "duplicate:doi-variant",
            True,
            _rec(f"DOI Variant Paper {i}", year=2025, doi=d1),
            _rec(f"DOI Variant Paper {i}", year=2025, doi=d2),
        )

    for i, (a1, a2) in enumerate(
        [
            ("2601.00001v1", "2601.00001v2"),
            ("2601.00002v1", "arXiv:2601.00002"),
            ("2601.00003", "https://arxiv.org/abs/2601.00003v3"),
            ("2601.00004v2", "https://arxiv.org/pdf/2601.00004.pdf"),
        ]
    ):
        add(
            "duplicate:arxiv-variant",
            True,
            _rec(f"ARXIV Variant Paper {i}", year=2026, arxiv_id=a1),
            _rec(f"ARXIV Variant Paper {i}", year=2026, arxiv_id=a2),
        )

    for i in range(2):
        add(
            "duplicate:s2-id",
            True,
            _rec(f"S2 Id Paper {i}", year=2024, s2_paper_id=f"s2-dup-{i}"),
            _rec(f"S2 Id Paper {i}", year=2024, s2_paper_id=f"s2-dup-{i}"),
        )

    for i in range(5):
        add(
            "duplicate:preprint-published",
            True,
            _rec(f"Preprint Published Pair {i}", year=2020, arxiv_id=f"2001.0000{i}"),
            _rec(f"Preprint Published Pair {i}", year=2021, doi=f"10.1000/pp{i}"),
        )

    for i in range(4):
        add(
            "duplicate:same-title-across-providers",
            True,
            _rec(f"Provider Copy Paper {i}", year=2023, provider="semantic_scholar"),
            _rec(f"Provider Copy Paper {i}", year=2023, provider="arxiv"),
        )

    # ---- 25 near-misses ------------------------------------------------
    for i in range(5):
        add(
            "near-miss:year-diff-5",
            False,
            _rec(f"Same Title Different Year {i}", year=2015),
            _rec(f"Same Title Different Year {i}", year=2020),
        )

    for i in range(5):
        add(
            "near-miss:part-i-vs-part-ii",
            False,
            _rec(f"Methods Survey {i}, Part I", year=2024),
            _rec(f"Methods Survey {i}, Part II", year=2024),
        )

    for i in range(5):
        add(
            "near-miss:different-authors",
            False,
            _rec(f"Same Title Different Authors {i}", year=2026, author="Ada Lovelace"),
            _rec(f"Same Title Different Authors {i}", year=2026, author="Alan Turing"),
        )

    for i in range(5):
        add(
            "near-miss:different-title-same-author-year",
            False,
            _rec(f"Quantum Annealing Study {i}", year=2026),
            _rec(f"Medieval Poetry Analysis {i}", year=2026),
        )

    for i in range(5):
        add(
            "near-miss:similar-title-different-topic",
            False,
            _rec(f"Graph Models for Molecules {i}", year=2026),
            _rec(f"Graph Models for Proteins {i}", year=2026),
        )

    assert len(pairs) == 50
    assert sum(1 for p in pairs if p["expected_merge"]) == 25
    return pairs


def evaluate_pairs(pairs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run deduplicate on every pair and compute precision/recall honestly."""
    items = pairs if pairs is not None else build_eval_pairs()
    rows: list[dict[str, Any]] = []
    tp = fp = fn = tn = 0
    part_i_ii_false_merges = 0

    for pair in items:
        a, b = pair["a"], pair["b"]
        merged, events = deduplicate([a, b])
        predicted = len(merged) == 1
        expected = bool(pair["expected_merge"])
        if expected and predicted:
            tp += 1
        elif not expected and predicted:
            fp += 1
        elif expected and not predicted:
            fn += 1
        else:
            tn += 1
        if pair["category"] == "near-miss:part-i-vs-part-ii" and predicted:
            part_i_ii_false_merges += 1
        rows.append(
            {
                "category": pair["category"],
                "expected_merge": expected,
                "predicted_merge": predicted,
                "reason": events[0].reason if events else None,
            }
        )

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "n_pairs": len(items),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "part_i_ii_false_merges": part_i_ii_false_merges,
        "pairs": rows,
    }


__all__ = ["build_eval_pairs", "evaluate_pairs"]
