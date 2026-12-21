"""Deterministic union-find deduplication (M2-042).

Implements ``ALGORITHM_SELECTION.md`` §4:

* union records sharing any strong identifier (DOI, arXiv id, S2 id);
* weak-merge when ``|year difference| <= 1``, title token-set ratio >= 95,
  and the first-author surname matches (or either author list is missing);
* never merge explicit ``Part I`` / ``Part II`` variants;
* keep the most complete record, merge non-null fields, and log every merge.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from rapidfuzz import fuzz

from csmc07.retrieval.normalize import (
    canonical_key,
    first_author_surname,
    normalize_arxiv_id,
    normalize_doi,
    normalize_title,
)
from csmc07.schemas import MergeEvent, PaperRecord, make_paper_id

TITLE_THRESHOLD = 95
_PART_RE = re.compile(r"\b(?:part|volume|vol)\s+([ivxlcdm]+|\d+)\b", re.IGNORECASE)


class _UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.reason: dict[int, str] = {}

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int, reason: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if rb < ra:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.reason[ra] = self.reason.get(ra) or reason


def _part_marker(title: str) -> str | None:
    match = _PART_RE.search(title)
    return match.group(1).lower() if match else None


def _weak_match(a: PaperRecord, b: PaperRecord) -> bool:
    if a.year is None or b.year is None or abs(a.year - b.year) > 1:
        return False
    marker_a, marker_b = _part_marker(a.title), _part_marker(b.title)
    if marker_a != marker_b:
        return False
    title_a, title_b = normalize_title(a.title), normalize_title(b.title)
    if not title_a or not title_b:
        return False
    if fuzz.token_set_ratio(title_a, title_b) < TITLE_THRESHOLD:
        return False
    surname_a = first_author_surname(a.authors)
    surname_b = first_author_surname(b.authors)
    return not surname_a or not surname_b or surname_a == surname_b


def _completeness(record: PaperRecord) -> tuple[int, int, str]:
    fields = (
        record.title,
        record.abstract,
        record.year,
        record.venue,
        record.doi,
        record.arxiv_id,
        record.s2_paper_id,
        record.url,
        record.pdf_url,
        record.citation_count,
        record.publication_date,
    )
    non_null = sum(v is not None and v != "" for v in fields)
    return (non_null, len(record.authors), record.paper_id)


def _merge_group(group: list[PaperRecord], reason: str) -> tuple[PaperRecord, MergeEvent]:
    ordered = sorted(group, key=lambda r: (_completeness(r), r.paper_id), reverse=True)
    primary = ordered[0]
    absorbed = ordered[1:]

    data: dict[str, Any] = {}
    for field in PaperRecord.model_fields:
        if field in {"paper_id", "provider", "retrieved_at", "merged_from", "schema_version"}:
            continue
        values = [getattr(r, field) for r in ordered]
        non_null = [v for v in values if v is not None and v != ""]
        if field in {"authors", "merged_from"}:
            best: Any = max((v for v in values if isinstance(v, list)), key=len, default=[])
        elif field == "abstract":
            best = max(non_null, key=len) if non_null else None
        elif field == "title":
            best = max(non_null, key=len) if non_null else ""
        else:
            best = non_null[0] if non_null else None
        data[field] = best

    merged_from = sorted(
        {*(primary.merged_from or []), *(r.paper_id for r in absorbed)}
    )
    retrieved_at = min(r.retrieved_at for r in ordered)

    provisional = PaperRecord(
        paper_id=primary.paper_id,
        provider=primary.provider,
        retrieved_at=retrieved_at,
        merged_from=merged_from,
        **data,
    )
    # Recompute the id from the merged canonical key so a newly available DOI
    # or arXiv id yields the canonical deterministic id.
    paper_id = make_paper_id(canonical_key(provisional))
    merged = provisional.model_copy(update={"paper_id": paper_id})

    event = MergeEvent(
        kept_id=paper_id,
        merged_ids=[r.paper_id for r in absorbed],
        reason=reason or "single",
    )
    return merged, event


def deduplicate(
    records: Iterable[PaperRecord],
) -> tuple[list[PaperRecord], list[MergeEvent]]:
    """Deduplicate ``records`` and return ``(records, merge_events)``.

    Output ordering is deterministic (kept ``paper_id`` ascending).  A record
    that merges into another is represented by one :class:`MergeEvent`.
    """
    items = sorted(records, key=lambda r: r.paper_id)
    if not items:
        return [], []

    uf = _UnionFind(len(items))
    strong: dict[str, int] = {}
    for idx, record in enumerate(items):
        keys: list[tuple[str, str]] = []
        doi = normalize_doi(record.doi)
        if doi:
            keys.append((f"doi:{doi}", "strong:doi"))
        arxiv_id = normalize_arxiv_id(record.arxiv_id)
        if arxiv_id:
            keys.append((f"arxiv:{arxiv_id}", "strong:arxiv"))
        if record.s2_paper_id:
            keys.append((f"s2:{record.s2_paper_id}", "strong:s2"))
        for key, reason in keys:
            if key in strong:
                uf.union(strong[key], idx, reason)
            else:
                strong[key] = idx

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if uf.find(i) == uf.find(j):
                continue
            if _weak_match(items[i], items[j]):
                uf.union(i, j, "weak:title")

    groups: dict[int, list[PaperRecord]] = {}
    for idx, record in enumerate(items):
        groups.setdefault(uf.find(idx), []).append(record)

    merged_records: list[PaperRecord] = []
    events: list[MergeEvent] = []
    for root in sorted(groups):
        group = groups[root]
        reason = uf.reason.get(root, "single") if len(group) > 1 else "single"
        merged, event = _merge_group(group, reason)
        merged_records.append(merged)
        if len(group) > 1:
            events.append(event)

    merged_records.sort(key=lambda r: r.paper_id)
    events.sort(key=lambda e: e.kept_id)
    return merged_records, events


__all__ = ["deduplicate", "TITLE_THRESHOLD"]
