"""Seed corpus manifest helpers (M1-005).

The manifest ``m1/data/corpus_manifest.csv`` freezes the licensed seed corpus
used by M2 and M3.  Split assignment is deterministic and seeded by a SHA-256
hash of ``seed``, purpose and ``corpus_id`` so the same inputs always yield the
same splits.

Rules encoded here:
    * parser test set: at least 15 papers;
    * gap dev/test: at least 20 papers total, dev and test strictly disjoint;
    * synthesis set: 3 topics, 5-8 papers selected per topic;
    * no duplicate arXiv ids or DOIs;
    * every row with ``licence_status=OK`` must carry a 64-hex SHA-256.
"""
from __future__ import annotations

import csv
import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST_PATH = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"

MANIFEST_FIELDS = [
    "corpus_id",
    "arxiv_id",
    "doi",
    "title",
    "year",
    "topic_tag",
    "licence_status",
    "licence_found",
    "licence_evidence_url",
    "pdf_local_path",
    "pdf_sha256",
    "published",
    "primary_category",
    "matched_groups",
    "source_list",
    "in_parser_testset",
    "in_gap_dev",
    "in_gap_test",
    "in_synthesis_set",
]

TOPICS = ("limitations_and_gaps", "summarization_evaluation", "scientific_literature")
MIN_PARSER_TEST = 15
MIN_GAP_EVAL = 20
SYNTHESIS_TOPIC_COUNT = 3
SYNTHESIS_MIN_PER_TOPIC = 5
SYNTHESIS_MAX_PER_TOPIC = 8
DEFAULT_SEED = 42
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TRUE = {"true", "1", "yes", "y"}
_FALSE = {"false", "0", "no", "n", ""}


class ManifestError(ValueError):
    """Raised when the corpus manifest violates its contract."""


def parse_bool(value: Any) -> bool:
    """Parse a CSV boolean cell (true/false, 1/0, yes/no)."""
    if isinstance(value, bool):
        return value
    norm = str(value).strip().lower()
    if norm in _TRUE:
        return True
    if norm in _FALSE:
        return False
    raise ManifestError(f"Invalid boolean value: {value!r}")


def split_key(corpus_id: str, purpose: str, seed: int = DEFAULT_SEED) -> str:
    """Return the deterministic hex sort key for a split decision."""
    raw = f"{seed}:{purpose}:{corpus_id}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def assign_topic(matched_groups: str) -> str:
    """Map screening ``matched_groups`` to one of the three synthesis topics.

    Priority: limitations/gaps > summarization > scientific literature.  The
    mapping only uses the tracked screening metadata and is deterministic.
    """
    groups = [g.strip().lower() for g in (matched_groups or "").split(";") if g.strip()]
    if "limitations_and_gaps" in groups:
        return "limitations_and_gaps"
    if "summarization" in groups:
        return "summarization_evaluation"
    return "scientific_literature"


def assign_splits(
    records: Iterable[dict[str, Any]],
    *,
    seed: int = DEFAULT_SEED,
    parser_test_n: int = 16,
    synthesis_max_per_topic: int = SYNTHESIS_MAX_PER_TOPIC,
) -> list[dict[str, Any]]:
    """Return records with deterministic split/topic flags assigned.

    Each input record must already have ``corpus_id`` and ``matched_groups``
    (or ``topic_tag``).  The function is pure: it copies each record and never
    mutates the input dictionaries.
    """
    rows = [dict(r) for r in records]
    ids = [str(r["corpus_id"]) for r in rows]
    if len(ids) != len(set(ids)):
        raise ManifestError("duplicate corpus_id values in records")

    # Parser test set: lowest hash keys win.
    parser_rank = sorted(rows, key=lambda r: (split_key(str(r["corpus_id"]), "parser", seed), str(r["corpus_id"])))
    parser_n = min(max(int(parser_test_n), 0), len(rows))
    parser_ids = {str(r["corpus_id"]) for r in parser_rank[:parser_n]}

    # Gap dev/test: disjoint halves by hash rank (dev/test alternate).
    gap_rank = sorted(rows, key=lambda r: (split_key(str(r["corpus_id"]), "gap", seed), str(r["corpus_id"])))
    gap_dev_ids: set[str] = set()
    gap_test_ids: set[str] = set()
    for index, row in enumerate(gap_rank):
        cid = str(row["corpus_id"])
        if index % 2 == 0:
            gap_dev_ids.add(cid)
        else:
            gap_test_ids.add(cid)

    # Synthesis set: per topic, lowest hash keys up to the per-topic cap.
    by_topic: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        topic = str(row.get("topic_tag") or assign_topic(str(row.get("matched_groups") or "")))
        if topic not in TOPICS:
            raise ManifestError(f"Unknown topic_tag {topic!r} for {row.get('corpus_id')!r}")
        row["topic_tag"] = topic
        by_topic.setdefault(topic, []).append(row)
    synth_ids: set[str] = set()
    for topic in TOPICS:
        ranked = sorted(
            by_topic.get(topic, []),
            key=lambda r: (split_key(str(r["corpus_id"]), f"synthesis:{topic}", seed), str(r["corpus_id"])),
        )
        for row in ranked[: int(synthesis_max_per_topic)]:
            synth_ids.add(str(row["corpus_id"]))

    for row in rows:
        cid = str(row["corpus_id"])
        row["in_parser_testset"] = cid in parser_ids
        row["in_gap_dev"] = cid in gap_dev_ids
        row["in_gap_test"] = cid in gap_test_ids
        row["in_synthesis_set"] = cid in synth_ids

    return rows


def synthesis_topic_counts(rows: Iterable[dict[str, Any]]) -> dict[str, int]:
    """Count ``in_synthesis_set`` papers per topic."""
    counts: Counter[str] = Counter()
    for row in rows:
        if _as_bool(row.get("in_synthesis_set")):
            counts[str(row.get("topic_tag", ""))] += 1
    return {topic: counts.get(topic, 0) for topic in TOPICS}


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in _TRUE


def manifest_rows_to_csv(rows: Iterable[dict[str, Any]]) -> str:
    """Serialise manifest rows to CSV text in the canonical field order."""
    from io import StringIO

    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        out = {field: row.get(field, "") for field in MANIFEST_FIELDS}
        for flag in ("in_parser_testset", "in_gap_dev", "in_gap_test", "in_synthesis_set"):
            out[flag] = "true" if _as_bool(out[flag]) else "false"
        writer.writerow(out)
    return buffer.getvalue()


def load_manifest(path: str | Path | None = None) -> list[dict[str, str]]:
    """Load raw manifest rows from CSV."""
    resolved = Path(path) if path is not None else DEFAULT_MANIFEST_PATH
    with resolved.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ManifestError(f"Manifest has no header: {resolved}")
        missing = [f for f in MANIFEST_FIELDS if f not in reader.fieldnames]
        if missing:
            raise ManifestError(f"Manifest missing columns: {missing}")
        return list(reader)


def validate_manifest(rows: Iterable[dict[str, Any]], *, min_parser_test: int = MIN_PARSER_TEST) -> None:
    """Validate the corpus manifest; raise :class:`ManifestError` on violation."""
    rows = list(rows)
    if not rows:
        raise ManifestError("Manifest is empty")

    seen_ids: set[str] = set()
    seen_arxiv: dict[str, str] = {}
    seen_doi: dict[str, str] = {}
    for row in rows:
        cid = str(row.get("corpus_id", "")).strip()
        arxiv_id = str(row.get("arxiv_id", "")).strip()
        if not cid:
            raise ManifestError("Row with empty corpus_id")
        if cid in seen_ids:
            raise ManifestError(f"Duplicate corpus_id: {cid}")
        seen_ids.add(cid)
        if not arxiv_id:
            raise ManifestError(f"{cid}: empty arxiv_id")
        if arxiv_id in seen_arxiv:
            raise ManifestError(f"Duplicate arxiv_id {arxiv_id}: {seen_arxiv[arxiv_id]} and {cid}")
        seen_arxiv[arxiv_id] = cid
        doi = str(row.get("doi", "")).strip()
        if doi and doi.upper() not in {"N/A", "NA", "NONE", "UNKNOWN"}:
            doi_key = doi.lower()
            if doi_key in seen_doi:
                raise ManifestError(f"Duplicate doi {doi}: {seen_doi[doi_key]} and {cid}")
            seen_doi[doi_key] = cid
        if str(row.get("topic_tag", "")).strip() not in TOPICS:
            raise ManifestError(f"{cid}: invalid topic_tag {row.get('topic_tag')!r}")
        if not str(row.get("title", "")).strip():
            raise ManifestError(f"{cid}: empty title")
        if not re.match(r"^\d{4}$", str(row.get("year", "")).strip()):
            raise ManifestError(f"{cid}: invalid year {row.get('year')!r}")
        licence_status = str(row.get("licence_status", "")).strip().upper()
        if licence_status == "OK":
            sha = str(row.get("pdf_sha256", "")).strip().lower()
            if not _SHA256_RE.match(sha):
                raise ManifestError(f"{cid}: licence OK row must have a 64-hex pdf_sha256, got {sha!r}")
            if not str(row.get("licence_evidence_url", "")).strip().startswith(("http://", "https://")):
                raise ManifestError(f"{cid}: licence OK row must have an http(s) licence_evidence_url")
            if not str(row.get("pdf_local_path", "")).strip():
                raise ManifestError(f"{cid}: licence OK row must have pdf_local_path")
        # Validate booleans.
        parser_flag = parse_bool(row.get("in_parser_testset"))
        gap_dev = parse_bool(row.get("in_gap_dev"))
        gap_test = parse_bool(row.get("in_gap_test"))
        parse_bool(row.get("in_synthesis_set"))
        if gap_dev and gap_test:
            raise ManifestError(f"{cid}: paper appears in both gap dev and gap test")
        if parser_flag is None:  # pragma: no cover - parse_bool raises
            raise ManifestError(f"{cid}: invalid parser flag")

    parser_count = sum(1 for r in rows if _as_bool(r.get("in_parser_testset")))
    if parser_count < min_parser_test:
        raise ManifestError(f"Parser test set has {parser_count} papers; need >= {min_parser_test}")
    gap_total = sum(1 for r in rows if _as_bool(r.get("in_gap_dev")) or _as_bool(r.get("in_gap_test")))
    if gap_total < MIN_GAP_EVAL:
        raise ManifestError(f"Gap eval has {gap_total} papers; need >= {MIN_GAP_EVAL}")
    counts = synthesis_topic_counts(rows)
    if len([t for t in TOPICS if counts.get(t, 0) > 0]) != SYNTHESIS_TOPIC_COUNT:
        raise ManifestError(f"Synthesis set must cover {SYNTHESIS_TOPIC_COUNT} topics: {counts}")
    for topic in TOPICS:
        n = counts.get(topic, 0)
        if not (SYNTHESIS_MIN_PER_TOPIC <= n <= SYNTHESIS_MAX_PER_TOPIC):
            raise ManifestError(
                f"Synthesis topic {topic!r} has {n} papers; need "
                f"{SYNTHESIS_MIN_PER_TOPIC}-{SYNTHESIS_MAX_PER_TOPIC}"
            )


def manifest_summary(rows: Iterable[dict[str, Any]], *, seed: int = DEFAULT_SEED) -> dict[str, Any]:
    """Build a JSON-serialisable summary of manifest counts."""
    rows = list(rows)
    return {
        "row_count": len(rows),
        "seed": seed,
        "licence_status_counts": dict(Counter(str(r.get("licence_status", "")) for r in rows)),
        "parser_test_count": sum(1 for r in rows if _as_bool(r.get("in_parser_testset"))),
        "gap_dev_count": sum(1 for r in rows if _as_bool(r.get("in_gap_dev"))),
        "gap_test_count": sum(1 for r in rows if _as_bool(r.get("in_gap_test"))),
        "gap_eval_total": sum(
            1 for r in rows if _as_bool(r.get("in_gap_dev")) or _as_bool(r.get("in_gap_test"))
        ),
        "gap_dev_test_overlap": sum(
            1 for r in rows if _as_bool(r.get("in_gap_dev")) and _as_bool(r.get("in_gap_test"))
        ),
        "synthesis_set_count": sum(1 for r in rows if _as_bool(r.get("in_synthesis_set"))),
        "synthesis_topic_counts": synthesis_topic_counts(rows),
        "topic_counts_all": dict(Counter(str(r.get("topic_tag", "")) for r in rows)),
        "source_list_counts": dict(Counter(str(r.get("source_list", "")) for r in rows)),
        "parser_test_ids": sorted(
            str(r.get("arxiv_id", "")) for r in rows if _as_bool(r.get("in_parser_testset"))
        ),
        "gap_dev_ids": sorted(
            str(r.get("arxiv_id", "")) for r in rows if _as_bool(r.get("in_gap_dev"))
        ),
        "gap_test_ids": sorted(
            str(r.get("arxiv_id", "")) for r in rows if _as_bool(r.get("in_gap_test"))
        ),
        "synthesis_ids": sorted(
            str(r.get("arxiv_id", "")) for r in rows if _as_bool(r.get("in_synthesis_set"))
        ),
    }
