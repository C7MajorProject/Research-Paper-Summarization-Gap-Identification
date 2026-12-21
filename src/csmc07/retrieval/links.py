"""Related-paper links for a parsed paper (M2-046)."""
from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any

from rapidfuzz import fuzz

from csmc07.retrieval.base import ProviderError
from csmc07.retrieval.normalize import normalize_doi, normalize_title
from csmc07.retrieval.semantic_scholar_graph import SemanticScholarGraph
from csmc07.schemas import LinkedPaper, PaperLinks, ParsedPaper, Reference, utcnow

logger = logging.getLogger(__name__)

REFERENCE_TITLE_THRESHOLD = 90
_RAW_DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>]+", re.IGNORECASE)
_MAX_YEAR = datetime.now().year + 1


def _raw_doi(raw: str | None) -> str | None:
    if not raw:
        return None
    match = _RAW_DOI_RE.search(raw)
    return normalize_doi(match.group(0)) if match else None


def _reference_matches(ref: Reference, link: LinkedPaper) -> tuple[int, float] | None:
    """Return ``(priority, score)`` when a parsed reference matches an S2 link."""
    ref_doi = normalize_doi(ref.doi) or _raw_doi(ref.raw)
    if ref_doi and ref_doi == normalize_doi(link.record.doi):
        return (2, 100.0)
    record_title = normalize_title(link.record.title)
    if not record_title:
        return None
    if ref.year is not None and link.record.year is not None:
        plausible_year = 1900 <= ref.year <= _MAX_YEAR
        if plausible_year and abs(ref.year - link.record.year) > 1:
            return None

    raw_fallback = False
    ref_title = normalize_title(ref.title)
    if not ref_title:
        raw_text = normalize_title(ref.raw)
        if not raw_text:
            return None
        ref_title = raw_text
        raw_fallback = True

    if raw_fallback:
        # Structured titles are absent in PyMuPDF references; accept a match
        # only for a sufficiently specific S2 title whose tokens all appear in
        # the raw reference string.
        if len(record_title.split()) < 4:
            return None
        score = fuzz.token_set_ratio(record_title, ref_title)
    else:
        score = fuzz.token_set_ratio(ref_title, record_title)
    if score < REFERENCE_TITLE_THRESHOLD:
        return None
    return (1, score)


def _cross_check(
    references: list[Reference], links: list[LinkedPaper]
) -> tuple[list[LinkedPaper], int]:
    """Mark S2 links that also appear in the parser's references as ``both``."""
    remaining = {idx: link for idx, link in enumerate(links)}
    matched_indices: dict[int, str] = {}

    for ref in references:
        best: tuple[int, float, int] | None = None
        for idx, link in remaining.items():
            result = _reference_matches(ref, link)
            if result is None:
                continue
            priority, score = result
            candidate = (priority, score, idx)
            if best is None or candidate > best:
                best = candidate
        if best is not None:
            matched_indices[best[2]] = ref.ref_id
            remaining.pop(best[2], None)

    output: list[LinkedPaper] = []
    for idx, link in enumerate(links):
        if idx in matched_indices:
            output.append(
                link.model_copy(
                    update={"source": "both", "parsed_ref_id": matched_indices[idx]}
                )
            )
        else:
            output.append(link)
    return output, len(matched_indices)


def build_links(
    parsed: ParsedPaper,
    *,
    graph: SemanticScholarGraph | None = None,
    limit: int = 100,
    max_links: int = 500,
    **graph_kwargs: Any,
) -> PaperLinks:
    """Resolve ``parsed`` to S2 and build its related-paper links.

    Never raises for provider failure: an unresolved paper yields
    ``status="UNRESOLVED"`` and a provider failure yields ``status="ERROR"``.
    """
    client = graph or SemanticScholarGraph(**graph_kwargs)
    resolution = client.resolve(parsed)
    n_parsed_refs = len(parsed.references)

    if resolution.s2_paper_id is None:
        return PaperLinks(
            paper_id=parsed.paper_id,
            s2_paper_id=None,
            status="UNRESOLVED",
            matched_by="none",
            references=[],
            citations=[],
            n_parsed_refs=n_parsed_refs,
            n_matched_refs=0,
            retrieved_at=utcnow(),
        )

    try:
        ref_batch = client.get_references(
            resolution.s2_paper_id, limit=limit, max_links=max_links
        )
        cite_batch = client.get_citations(
            resolution.s2_paper_id, limit=limit, max_links=max_links
        )
    except ProviderError as exc:
        logger.warning("link retrieval failed for %s: %s", parsed.paper_id, exc)
        return PaperLinks(
            paper_id=parsed.paper_id,
            s2_paper_id=resolution.s2_paper_id,
            status="ERROR",
            matched_by=resolution.matched_by,
            references=[],
            citations=[],
            n_parsed_refs=n_parsed_refs,
            n_matched_refs=0,
            retrieved_at=utcnow(),
            errors=[str(exc)],
        )

    references, n_matched = _cross_check(parsed.references, list(ref_batch.items))
    errors = [*ref_batch.errors, *cite_batch.errors]

    return PaperLinks(
        paper_id=parsed.paper_id,
        s2_paper_id=resolution.s2_paper_id,
        status="OK",
        matched_by=resolution.matched_by,
        references=references,
        citations=list(cite_batch.items),
        n_parsed_refs=n_parsed_refs,
        n_matched_refs=n_matched,
        retrieved_at=utcnow(),
        truncated=ref_batch.truncated or cite_batch.truncated,
        errors=errors,
    )


__all__ = ["build_links", "REFERENCE_TITLE_THRESHOLD"]
