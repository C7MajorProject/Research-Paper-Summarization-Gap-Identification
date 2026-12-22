"""Contamination-controlled recent test-set helpers (M1-009).

Pure functions and schema validation for ``m1/data/recent_test_set.csv``.
The collection and validation scripts live in ``m1/scripts/``; network
fetching is kept out of this module so the rules are fast to unit-test.

Key policies encoded here:
    * Only arXiv primary categories ``cs.CL``, ``cs.LG``, ``cs.AI`` and
      ``cs.IR`` are admitted (cs.CL/cs.LG-type topics).
    * Only per-paper licence status ``OK`` (CC BY 4.0, CC BY-SA 4.0 or CC0
      1.0) is admitted; restricted/unknown records fail closed.
    * Submitted dates must be strictly after both the timestamp and date
      cutoff (``cutoff_date = max(cutoffs) + safety margin``).
    * Exact paper-ID, normalized-title and DOI matches and any normalized
      text 8-gram overlap with available training/development records are
      prohibited.  Passing these local checks does *not* establish zero
      contamination for closed-corpus/closed-model pretraining.
"""
from __future__ import annotations

import csv
import hashlib
import html
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from io import StringIO
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[3]


def canonical_text_bytes(path: Path) -> bytes:
    """Return tracked text bytes with CRLF normalised to LF.

    Committed text evidence is stored with LF line endings; hashing and byte
    counts must not depend on whether a Windows checkout materialises CRLF.
    Only use this for text files; binary PDFs and HTTP payloads stay raw.
    """
    return path.read_bytes().replace(b"\r\n", b"\n")


def canonical_text_sha256(path: Path) -> str:
    """SHA-256 of a tracked text file with LF-canonical line endings."""
    return hashlib.sha256(canonical_text_bytes(path)).hexdigest()


def canonical_text_size(path: Path) -> int:
    """Byte length of a tracked text file with LF-canonical line endings."""
    return len(canonical_text_bytes(path))


DEFAULT_SAFETY_MARGIN_HOURS = 48
MIN_RECENT_TEST_PAPERS = 30
TARGET_RECENT_TEST_PAPERS = 50
MIN_ABSTRACT_CHARS = 150
MIN_TEXT_CHARS = 3000
MIN_RELEVANCE_GROUPS = 2
NGRAM_SIZE = 8
MIN_ALPHA_TOKENS_PER_NGRAM = 4

ALLOWED_CATEGORIES: tuple[str, ...] = ("cs.AI", "cs.CL", "cs.IR", "cs.LG")
CORE_RELEVANCE_GROUPS: tuple[str, ...] = (
    "summarization",
    "scientific_literature",
    "limitations_and_gaps",
    "retrieval_and_multi_document",
)

TOPIC_GROUPS: dict[str, tuple[str, ...]] = {
    "summarization": (
        "summarization",
        "summarisation",
        "summarize",
        "summarise",
        "summary",
        "summaries",
        "abstractive",
        "extractive",
    ),
    "scientific_literature": (
        "scientific paper",
        "scientific papers",
        "research paper",
        "research papers",
        "academic paper",
        "academic papers",
        "scientific literature",
        "academic literature",
        "scholarly",
        "literature review",
        "systematic review",
        "systematic literature review",
        "peer review",
        "related work",
        "scientific document",
        "scientific documents",
    ),
    "limitations_and_gaps": (
        "limitation",
        "limitations",
        "research gap",
        "research gaps",
        "knowledge gap",
        "knowledge gaps",
        "gap identification",
        "future work",
        "future direction",
        "future directions",
        "shortcoming",
        "shortcomings",
        "weakness",
        "weaknesses",
        "open problem",
        "open problems",
    ),
    "retrieval_and_multi_document": (
        "retrieval-augmented",
        "retrieval augmented",
        "rag",
        "multi-document",
        "multi document",
        "multidocument",
        "cross-document",
        "cross document",
        "multiple documents",
        "multi-paper",
        "multi paper",
        "document retrieval",
        "citation-aware",
        "citation aware",
        "information retrieval",
        "evidence synthesis",
    ),
    "transformers_and_language_models": (
        "transformer",
        "transformers",
        "large language model",
        "large language models",
        "language model",
        "language models",
        "llm",
        "llms",
        "t5",
        "bart",
        "pegasus",
        "longt5",
        "encoder-decoder",
        "pre-trained language model",
        "pretrained language model",
        "longformer-encoder-decoder",
    ),
    "evaluation_and_benchmarking": (
        "benchmark",
        "benchmarks",
        "benchmarking",
        "evaluation",
        "evaluations",
        "evaluate",
        "evaluates",
        "metric",
        "metrics",
        "rouge",
        "bertscore",
        "human evaluation",
        "automatic evaluation",
    ),
}

REQUIRED_RECENT_TEST_FIELDS: list[str] = [
    "arxiv_id",
    "doi",
    "title",
    "submitted_date",
    "category",
    "licence_status",
    "pdf_sha256",
    "has_abstract",
    "n_pages",
]

EXTRA_RECENT_TEST_FIELDS: list[str] = [
    "versioned_id",
    "licence_found",
    "licence_evidence_url",
    "source_url",
    "pdf_url",
    "pdf_local_path",
    "text_chars",
    "abstract_chars",
    "relevance_score",
    "matched_groups",
    "matched_keywords",
    "doi_source",
    "split",
    "selection_rank",
]

RECENT_TEST_FIELDS: list[str] = REQUIRED_RECENT_TEST_FIELDS + EXTRA_RECENT_TEST_FIELDS

OK_LICENCE_LABELS: tuple[str, ...] = ("CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0")
OK_LICENCE_STATUSES: tuple[str, ...] = ("OK",)

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SPACE_RE = re.compile(r"\s+")
_TAG_RE = re.compile(r"<[^>]+>")
_ABS_LICENCE_RE = re.compile(
    r'<div class="abs-license">\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_ABS_TITLE_RE = re.compile(r'<h1 class="title[^>]*>(.*?)</h1>', re.DOTALL | re.IGNORECASE)
_ABS_ABSTRACT_RE = re.compile(
    r'<blockquote class="abstract[^>]*>(.*?)</blockquote>', re.DOTALL | re.IGNORECASE
)
_TRUE = {"true", "1", "yes", "y"}
_FALSE = {"false", "0", "no", "n", ""}
_ENGLISH_STOPWORDS = (" the ", " of ", " and ", " in ", " to ", " for ", " is ", " that ")

_KNOWN_LICENCES: list[tuple[str, str, str]] = [
    # (url substring, canonical label, status)
    ("creativecommons.org/licenses/by/4.0", "CC BY 4.0", "OK"),
    ("creativecommons.org/licenses/by-sa/4.0", "CC BY-SA 4.0", "OK"),
    ("creativecommons.org/publicdomain/zero/1.0", "CC0 1.0", "OK"),
    ("creativecommons.org/licenses/by-nc-nd/4.0", "CC BY-NC-ND 4.0", "RESTRICTED"),
    ("creativecommons.org/licenses/by-nc-sa/4.0", "CC BY-NC-SA 4.0", "RESTRICTED"),
    ("creativecommons.org/licenses/by-nc/4.0", "CC BY-NC 4.0", "RESTRICTED"),
    ("creativecommons.org/licenses/by-nd/4.0", "CC BY-ND 4.0", "RESTRICTED"),
    ("arxiv.org/licenses/nonexclusive-distrib/1.0", "arXiv non-exclusive distribution 1.0", "RESTRICTED"),
    ("arxiv.org/licenses/assumed-1991-2003", "arXiv assumed licence (1991-2003)", "RESTRICTED"),
]


class RecentTestSetError(ValueError):
    """Raised when the recent test set violates its schema or policy."""


class ContaminationGateError(RuntimeError):
    """Raised when a full contamination-controlled claim is not yet supported."""


def contamination_validity_status(cutoff_evidence: dict[str, Any]) -> dict[str, Any]:
    """Return whether a full contamination-controlled validity claim is allowed.

    Full validity is permitted only when every evaluated model's cutoff is
    recorded (``valid_for_all_evaluated_models is True``), no model cutoff is
    pending, and the all-recorded flag is not false.  Local overlap checks
    always remain insufficient to exclude closed-model/closed-corpus
    pretraining contamination, so ``closed_model_caveat_required`` is always
    true even after the gate opens.
    """
    if not isinstance(cutoff_evidence, dict):
        raise TypeError("cutoff_evidence must be a mapping")
    valid_all = cutoff_evidence.get("valid_for_all_evaluated_models") is True
    pending = [m for m in (cutoff_evidence.get("pending_model_cutoffs") or []) if isinstance(m, dict)]
    recorded_all = cutoff_evidence.get("all_evaluated_model_cutoffs_recorded") is True
    full = bool(valid_all and recorded_all and not pending)
    blockers: list[str] = []
    for model in pending:
        model_id = str(model.get("id") or "unknown_model")
        blocker = str(model.get("blocker") or "").strip()
        blockers.append(f"{model_id}: {blocker}" if blocker else f"{model_id}: cutoff pending")
    if not full:
        if not valid_all:
            blockers.append("valid_for_all_evaluated_models is not true")
        if not recorded_all:
            blockers.append("all_evaluated_model_cutoffs_recorded is not true")
        if not blockers:
            blockers.append("model cutoff evidence incomplete")
    return {
        "status": "FULL" if full else "PARTIAL",
        "full_contamination_validity": full,
        "m3_112_full_claim_permitted": full,
        "valid_for_all_evaluated_models": valid_all,
        "all_evaluated_model_cutoffs_recorded": recorded_all,
        "pending_model_cutoffs": pending,
        "blockers": blockers,
        "closed_model_caveat_required": True,
    }


def require_full_contamination_validity(cutoff_evidence: dict[str, Any]) -> dict[str, Any]:
    """Raise :class:`ContaminationGateError` unless full validity is supported.

    M3-112 must call this (or check ``m3_112_full_claim_permitted``) before
    claiming the recent test set is post-cutoff for every evaluated model.
    Passing the gate never removes the closed-model contamination caveat.
    """
    status = contamination_validity_status(cutoff_evidence)
    if not status["full_contamination_validity"]:
        detail = "; ".join(status["blockers"])
        raise ContaminationGateError(
            "Full contamination-controlled recent-test-set validity is not permitted: "
            f"{detail}. Record the missing model cutoff(s), recompute/re-collect if needed, "
            "and keep M3-112 limited to a partial/pending-validity statement."
        )
    return status


# ---------------------------------------------------------------------------
# Date/cutoff helpers
# ---------------------------------------------------------------------------


def parse_utc_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 UTC timestamp (``Z`` or offset) to aware datetime."""
    raw = str(value).strip()
    if not raw:
        raise ValueError("empty UTC timestamp")
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc_z(dt: datetime) -> str:
    """Format an aware datetime as ``YYYY-MM-DDTHH:MM:SSZ`` (UTC)."""
    if dt.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_cutoff(
    base_published_utc: str, *, safety_margin_hours: int = DEFAULT_SAFETY_MARGIN_HOURS
) -> dict[str, Any]:
    """Compute the exclusive cutoff timestamp/date from the latest base date."""
    if int(safety_margin_hours) < 0:
        raise ValueError("safety_margin_hours must be non-negative")
    base = parse_utc_timestamp(base_published_utc)
    cutoff = base + timedelta(hours=int(safety_margin_hours))
    return {
        "base_utc": format_utc_z(base),
        "safety_margin_hours": int(safety_margin_hours),
        "cutoff_timestamp_utc": format_utc_z(cutoff),
        "cutoff_date": cutoff.date().isoformat(),
        "inclusion_rule": "published_date_utc > cutoff_timestamp_utc AND submitted_date > cutoff_date",
    }


def is_after_cutoff(
    submitted_date: str, *, cutoff_timestamp_utc: str, cutoff_date: str
) -> bool:
    """Return True only when a submission is strictly after both cut bounds."""
    submitted = parse_utc_timestamp(submitted_date)
    cutoff_ts = parse_utc_timestamp(cutoff_timestamp_utc)
    cutoff_day = parse_utc_timestamp(f"{cutoff_date.strip()}T00:00:00Z").date()
    return submitted > cutoff_ts and submitted.date() > cutoff_day


def filter_recent_by_cutoff(
    rows: Iterable[dict[str, Any]], *, cutoff_timestamp_utc: str, cutoff_date: str
) -> list[dict[str, Any]]:
    """Return copies of rows whose submitted date strictly passes the cutoff."""
    kept: list[dict[str, Any]] = []
    for row in rows:
        raw = row.get("submitted_date", row.get("published", ""))
        if raw and is_after_cutoff(
            str(raw),
            cutoff_timestamp_utc=cutoff_timestamp_utc,
            cutoff_date=cutoff_date,
        ):
            kept.append(dict(row))
    return kept


# ---------------------------------------------------------------------------
# Identity/normalisation and duplicate detection
# ---------------------------------------------------------------------------


def normalize_arxiv_id(value: Any) -> str:
    """Return a lowercase, versionless arXiv id from an id or abs/pdf URL."""
    raw = str(value or "").strip().lower()
    raw = re.sub(r"^https?://(?:export\.)?arxiv\.org/(?:abs|pdf)/", "", raw)
    raw = raw.removesuffix(".pdf")
    if "/" in raw:
        prefix, tail = raw.rsplit("/", 1)
        # Old-style ids like math.GT/0309136: keep the archive prefix.
        raw = f"{prefix}/{tail}"
    raw = re.sub(r"v\d+$", "", raw)
    return raw.strip("/")


def normalize_title(value: Any) -> str:
    """Return a case/punctuation/whitespace-normalised title key."""
    text = unicodedata.normalize("NFKC", str(value or "")).lower()
    text = text.replace("&", " and ")
    return " ".join(re.findall(r"[a-z0-9]+", text))


def normalize_doi(value: Any) -> str:
    """Return a lowercase bare DOI (``N/A``/empty -> empty string)."""
    raw = unicodedata.normalize("NFKC", str(value or "")).strip().lower()
    if raw in {"", "n/a", "na", "none", "unknown", "null"}:
        return ""
    raw = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", raw)
    raw = re.sub(r"^doi:\s*", "", raw)
    return raw.strip()


def identity_tuple(row: dict[str, Any]) -> dict[str, str]:
    """Extract normalized identity keys from a candidate/reference row."""
    arxiv_raw = row.get("arxiv_id", row.get("paper_id", ""))
    return {
        "arxiv_id": normalize_arxiv_id(arxiv_raw),
        "normalized_title": normalize_title(row.get("title", "")),
        "doi": normalize_doi(row.get("doi", "")),
    }


def build_identity_index(rows: Iterable[dict[str, Any]]) -> dict[str, set[str]]:
    """Build sets of normalised IDs/titles/DOIs from reference rows."""
    index: dict[str, set[str]] = {"arxiv_id": set(), "normalized_title": set(), "doi": set()}
    for row in rows:
        keys = identity_tuple(row)
        for field in index:
            if keys[field]:
                index[field].add(keys[field])
    return index


def identity_conflicts(
    candidate: dict[str, Any], reference: Iterable[dict[str, Any]] | dict[str, set[str]]
) -> list[str]:
    """Return sorted identity dimensions where candidate collides with reference."""
    index = reference if _looks_like_identity_index(reference) else build_identity_index(reference)
    keys = identity_tuple(candidate)
    conflicts: list[str] = []
    for field in ("arxiv_id", "normalized_title", "doi"):
        if keys[field] and keys[field] in index.get(field, set()):
            conflicts.append(field)
    return conflicts


def _looks_like_identity_index(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and set(value) >= {"arxiv_id", "normalized_title", "doi"}
        and all(isinstance(value[k], set) for k in ("arxiv_id", "normalized_title", "doi"))
    )


def find_duplicate_values(
    rows: Iterable[dict[str, Any]], field: str
) -> dict[str, list[str]]:
    """Return ``normalized value -> duplicate row labels`` for one dimension."""
    buckets: dict[str, list[str]] = defaultdict(list)
    for index, row in enumerate(rows):
        if field == "arxiv_id":
            value = normalize_arxiv_id(row.get("arxiv_id", row.get("paper_id", "")))
        elif field == "normalized_title":
            value = normalize_title(row.get("title", ""))
        elif field == "doi":
            value = normalize_doi(row.get("doi", ""))
        else:
            raise ValueError(f"Unsupported identity field: {field!r}")
        if not value:
            continue
        label = normalize_arxiv_id(row.get("arxiv_id", row.get("paper_id", ""))) or f"row{index}"
        buckets[value].append(label)
    return {value: sorted(labels) for value, labels in sorted(buckets.items()) if len(labels) > 1}


def duplicate_report(rows: Iterable[dict[str, Any]]) -> dict[str, dict[str, list[str]]]:
    """Return duplicate groups across arxiv_id, normalized title and DOI."""
    rows = list(rows)
    return {
        "arxiv_id": find_duplicate_values(rows, "arxiv_id"),
        "normalized_title": find_duplicate_values(rows, "normalized_title"),
        "doi": find_duplicate_values(rows, "doi"),
    }


def _version_number(value: Any) -> int:
    match = re.search(r"v(\d+)$", str(value or "").strip().lower())
    return int(match.group(1)) if match else 0


def _merge_source_queries(left: Any, right: Any) -> list[str]:
    values: set[str] = set()
    for raw in (left, right):
        if isinstance(raw, (list, tuple, set)):
            values.update(str(x) for x in raw if str(x).strip())
        elif raw:
            values.update(part.strip() for part in str(raw).split(";") if part.strip())
    return sorted(values)


def dedupe_candidate_records(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse same-base-ID records/revised versions to the latest version.

    The latest version is chosen by version number, then ``updated`` timestamp,
    then number of source queries.  All queried version aliases and source
    queries are retained as provenance; conflicting titles across versions are
    resolved in favour of the chosen latest version (never merged text).
    """
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for raw in records:
        row = dict(raw)
        arxiv_id = normalize_arxiv_id(row.get("arxiv_id", row.get("paper_id", "")))
        if not arxiv_id:
            raise RecentTestSetError(f"Candidate without arXiv id: {row.get('title', '')!r}")
        row["arxiv_id"] = arxiv_id
        grouped[arxiv_id].append(row)

    deduped: list[dict[str, Any]] = []
    for arxiv_id in sorted(grouped):
        group = grouped[arxiv_id]

        def _rank(item: dict[str, Any]) -> tuple[int, str, int]:
            versioned = str(item.get("versioned_id") or item.get("paper_id") or "")
            return (
                _version_number(versioned),
                str(item.get("updated") or item.get("published") or ""),
                len(_merge_source_queries(item.get("source_queries"), "")),
            )

        chosen = dict(max(group, key=_rank))
        chosen["arxiv_id"] = arxiv_id
        aliases = sorted(
            {
                str(item.get("versioned_id") or item.get("paper_id") or "")
                for item in group
                if str(item.get("versioned_id") or item.get("paper_id") or "").strip()
            }
        )
        chosen["versioned_aliases"] = aliases
        chosen["collapsed_version_rows"] = len(group) - 1
        queries: list[str] = []
        for item in group:
            queries = _merge_source_queries(queries, item.get("source_queries") or item.get("source_query"))
        chosen["source_queries"] = queries
        chosen["title_changed_across_versions"] = len(
            {normalize_title(item.get("title", "")) for item in group}
        ) > 1
        deduped.append(chosen)
    return deduped


# ---------------------------------------------------------------------------
# Relevance screening and English heuristic
# ---------------------------------------------------------------------------


@lru_cache(maxsize=512)
def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    parts = [re.escape(part) for part in keyword.strip().split()]
    body = r"\s+".join(parts)
    return re.compile(r"(?<![a-z0-9])" + body + r"(?![a-z0-9])", re.IGNORECASE)


def screen_relevance(title: str, abstract: str) -> dict[str, Any]:
    """Match preferred topic keyword groups in title + abstract."""
    text = unicodedata.normalize("NFKC", f"{title or ''} {abstract or ''}")
    matched_groups: list[str] = []
    matched_keywords: list[str] = []
    for group in TOPIC_GROUPS:
        hits = [kw for kw in TOPIC_GROUPS[group] if _keyword_pattern(kw).search(text)]
        if hits:
            matched_groups.append(group)
            matched_keywords.extend(hits)
    core_groups = [g for g in matched_groups if g in CORE_RELEVANCE_GROUPS]
    return {
        "matched_groups": matched_groups,
        "matched_keywords": sorted(set(matched_keywords)),
        "relevance_score": len(matched_groups),
        "core_groups": core_groups,
        "core_group_count": len(core_groups),
    }


def is_relevant_screening(matched_groups: Iterable[str]) -> bool:
    """Require >=2 topic groups and at least one core topic group."""
    groups = list(matched_groups)
    return len(groups) >= MIN_RELEVANCE_GROUPS and any(g in CORE_RELEVANCE_GROUPS for g in groups)


def looks_english(text: str) -> bool:
    """Heuristic English check used by M1-004: stopwords + Latin ratio."""
    sample = f" {(text or '')[:8000].lower()} "
    hits = sum(sample.count(word) for word in _ENGLISH_STOPWORDS)
    latin = sum(ch.isascii() and ch.isalpha() for ch in sample)
    letters = sum(ch.isalpha() for ch in sample) or 1
    return hits >= 20 and (latin / letters) >= 0.6


# ---------------------------------------------------------------------------
# Per-paper licence classification/filtering
# ---------------------------------------------------------------------------


def classify_licence_url(url: str | None, link_text: str = "") -> tuple[str, str]:
    """Return ``(licence_found, status)`` for an arXiv abs-page licence URL."""
    if not url:
        return ("NONE_FOUND", "UNKNOWN")
    norm = url.strip().lower().replace("http://", "https://")
    for needle, label, status in _KNOWN_LICENCES:
        if needle in norm:
            return (label, status)
    text = _SPACE_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", link_text))).strip() or norm
    return (f"UNRECOGNISED: {norm} ({text})", "UNKNOWN")


def parse_abs_licence(page_html: str) -> tuple[str | None, str | None]:
    """Extract ``(licence_url, link_text)`` from an arXiv abs page."""
    match = _ABS_LICENCE_RE.search(page_html or "")
    if not match:
        return (None, None)
    return (html.unescape(match.group(1).strip()), match.group(2))


def _strip_abs_block(raw: str) -> str:
    text = html.unescape(_TAG_RE.sub(" ", raw or ""))
    text = _SPACE_RE.sub(" ", text).strip()
    for prefix in ("Title:", "Abstract:"):
        if text.startswith(prefix):
            text = text[len(prefix) :].strip()
    return text


def parse_abs_metadata(page_html: str) -> dict[str, str | None]:
    """Extract title, abstract and licence fields from an arXiv abs page."""
    title_match = _ABS_TITLE_RE.search(page_html or "")
    abstract_match = _ABS_ABSTRACT_RE.search(page_html or "")
    licence_url, licence_text = parse_abs_licence(page_html or "")
    return {
        "title": _strip_abs_block(title_match.group(1)) if title_match else None,
        "abstract": _strip_abs_block(abstract_match.group(1)) if abstract_match else None,
        "licence_url": licence_url,
        "licence_text": licence_text,
    }


def licence_status_ok(status: Any) -> bool:
    """Return True only for the exact per-paper status ``OK``."""
    return str(status or "").strip().upper() in OK_LICENCE_STATUSES


def filter_ok_licensed(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fail-closed filter: keep copies of rows whose licence_status is OK only."""
    return [dict(row) for row in rows if licence_status_ok(row.get("licence_status"))]


# ---------------------------------------------------------------------------
# 8-gram overlap checks
# ---------------------------------------------------------------------------


def normalize_tokens(text: str) -> list[str]:
    """Lowercase Unicode-normalised alphanumeric tokens for n-gram checks."""
    normalized = unicodedata.normalize("NFKC", str(text or "")).lower()
    return re.findall(r"[a-z0-9]+", normalized)


def eight_grams(text: str, n: int = NGRAM_SIZE) -> set[str]:
    """Return the set of normalized whitespace-joined n-grams of text."""
    if n < 1:
        raise ValueError("n must be >= 1")
    tokens = normalize_tokens(text)
    if len(tokens) < n:
        return set()
    return {" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


_REFERENCE_HEADING_RE = re.compile(
    r"^(?:\d+\.?\s*)?(?:references|bibliography|works cited)\s*:?\s*$", re.IGNORECASE
)
_PUBLISHER_BOILERPLATE_RE = re.compile(
    r"(permission to make digital or hard copies|"
    r"personal or classroom use is granted|"
    r"classroom use is granted without fee|"
    r"for profit or commercial advantage|"
    r"copyrights for components of this work owned|"
    r"must be honored|"
    r"republish, to post on servers|"
    r"request permissions from permissions@acm\.org|"
    r"conference acronym|"
    r"acm isbn|"
    r"doi\.org/xxxx|"
    r"all rights reserved|"
    r"www\.aaai\.org|"
    r"correct conference title from your rights confirmation email|"
    r"acm, new york, ny, usa|"
    r"copyright held by the owner|"
    r"publication rights licensed to acm|"
    r"licensed under (?:a |the )?creative commons attribution)",
    re.IGNORECASE,
)
_PERMISSION_LINE_RE = re.compile(
    r"permission to make digital or hard copies", re.IGNORECASE
)
_ACM_FORMAT_LINE_RE = re.compile(r"acm reference format:", re.IGNORECASE)
_TEMPLATE_END_RE = re.compile(
    r"doi\.org/xxxx|acm isbn|conference acronym|copyright held", re.IGNORECASE
)
_TEMPLATE_AFTER_DOI_RE = re.compile(
    r"doi\.org/xxxx|acm isbn|conference acronym|copyright held|new york|usa",
    re.IGNORECASE,
)
_ACM_CITATION_END_RE = re.compile(r"xxxxxxx|doi\.org/", re.IGNORECASE)
_ACM_PLACEHOLDER_TAIL_RE = re.compile(r"^x+\.x+$", re.IGNORECASE)


def strip_reference_section(text: str) -> str:
    """Drop the first standalone References/Bibliography heading and tail.

    Reference lists naturally share titles, authors and venues across
    related papers; 8-gram overlap tests therefore use main text only.
    """
    lines = str(text or "").splitlines()
    for index, line in enumerate(lines):
        if _REFERENCE_HEADING_RE.match(line.strip()):
            return "\n".join(lines[:index])
    return "\n".join(lines)


def strip_publisher_boilerplate(text: str) -> str:
    """Drop standard publisher copyright/template lines from extracted text."""
    lines = str(text or "").splitlines()
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if _PERMISSION_LINE_RE.search(stripped):
            end = index + 1
            while (
                end < len(lines)
                and end < index + 15
                and not _TEMPLATE_END_RE.search(lines[end])
            ):
                end += 1
            if end < len(lines) and end < index + 15 and _TEMPLATE_END_RE.search(lines[end]):
                while (
                    end < len(lines)
                    and end < index + 18
                    and (
                        _TEMPLATE_AFTER_DOI_RE.search(lines[end])
                        or _PUBLISHER_BOILERPLATE_RE.search(lines[end])
                    )
                ):
                    end += 1
                index = end
            else:
                index += 1
            continue
        if _ACM_FORMAT_LINE_RE.search(stripped):
            end = index + 1
            found = False
            while end < len(lines) and end < index + 14:
                if _ACM_CITATION_END_RE.search(lines[end]):
                    found = True
                    end += 1
                    while (
                        end < len(lines)
                        and end < index + 16
                        and _ACM_PLACEHOLDER_TAIL_RE.match(lines[end].strip())
                    ):
                        end += 1
                    break
                end += 1
            index = end if found else index + 1
            continue
        if _PUBLISHER_BOILERPLATE_RE.search(stripped):
            index += 1
            continue
        out.append(line)
        index += 1
    return "\n".join(out)


def substantive_text(text: str) -> str:
    """Return prose used for substantive 8-gram overlap checks.

    Removes the reference list and publisher copyright/template boilerplate so
    shared bibliographies or ACM/AAAI camera-ready notices do not create false
    contamination signals.
    """
    return strip_publisher_boilerplate(strip_reference_section(text))


def substantive_eight_grams(
    text: str,
    n: int = NGRAM_SIZE,
    *,
    min_alpha_tokens: int = MIN_ALPHA_TOKENS_PER_NGRAM,
) -> set[str]:
    """Return substantive n-grams, ignoring number-heavy figure/table noise."""
    if n < 1:
        raise ValueError("n must be >= 1")
    tokens = normalize_tokens(substantive_text(text))
    if len(tokens) < n:
        return set()
    ngrams: set[str] = set()
    for index in range(len(tokens) - n + 1):
        gram_tokens = tokens[index : index + n]
        alpha_tokens = sum(1 for token in gram_tokens if any(c.isalpha() for c in token))
        if alpha_tokens >= min_alpha_tokens:
            ngrams.add(" ".join(gram_tokens))
    return ngrams


def eight_gram_overlap_sets(set_a: set[str], set_b: set[str]) -> dict[str, Any]:
    """Compute exact intersection statistics between two n-gram sets."""
    intersection = set_a & set_b
    return {
        "overlap_count": len(intersection),
        "a_ngram_count": len(set_a),
        "b_ngram_count": len(set_b),
        "fraction_of_a": (len(intersection) / len(set_a)) if set_a else 0.0,
        "fraction_of_b": (len(intersection) / len(set_b)) if set_b else 0.0,
        "overlap_sha256": hashlib.sha256(
            "\n".join(sorted(intersection)).encode("utf-8")
        ).hexdigest()
        if intersection
        else "",
    }


def eight_gram_overlap(text_a: str, text_b: str, n: int = NGRAM_SIZE) -> dict[str, Any]:
    """Compute exact 8-gram overlap statistics for two texts."""
    return eight_gram_overlap_sets(eight_grams(text_a, n), eight_grams(text_b, n))


# ---------------------------------------------------------------------------
# CSV serialisation and validation
# ---------------------------------------------------------------------------


def parse_bool(value: Any) -> bool:
    """Parse a CSV boolean cell (true/false, 1/0, yes/no)."""
    if isinstance(value, bool):
        return value
    norm = str(value).strip().lower()
    if norm in _TRUE:
        return True
    if norm in _FALSE:
        return False
    raise RecentTestSetError(f"Invalid boolean value: {value!r}")


def serialize_recent_rows(rows: Iterable[dict[str, Any]]) -> str:
    """Serialise recent-test rows to CSV text in the canonical field order."""
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=RECENT_TEST_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        out = {field: row.get(field, "") for field in RECENT_TEST_FIELDS}
        out["has_abstract"] = "true" if parse_bool(out["has_abstract"]) else "false"
        for field in ("n_pages", "text_chars", "abstract_chars", "relevance_score", "selection_rank"):
            if out[field] != "":
                out[field] = str(out[field])
        writer.writerow(out)
    return buffer.getvalue()


def load_recent_test_set(path: str | Path) -> list[dict[str, str]]:
    """Load raw recent-test rows, requiring all canonical columns."""
    resolved = Path(path)
    with resolved.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise RecentTestSetError(f"Recent test set has no header: {resolved}")
        missing = [f for f in RECENT_TEST_FIELDS if f not in reader.fieldnames]
        if missing:
            raise RecentTestSetError(f"Recent test set missing columns: {missing}")
        return list(reader)


def validate_recent_rows(
    rows: Iterable[dict[str, Any]],
    *,
    cutoff_timestamp_utc: str,
    cutoff_date: str,
    min_papers: int = MIN_RECENT_TEST_PAPERS,
    require_minimum: bool = True,
) -> None:
    """Validate schema, date cutoff, licence, metadata and duplicate rules."""
    rows = list(rows)
    if require_minimum and len(rows) < int(min_papers):
        raise RecentTestSetError(
            f"Recent test set has {len(rows)} papers, below the required minimum {min_papers} "
            "(report the shortfall/blocker honestly; do not lower the threshold)"
        )
    if not rows and require_minimum:
        raise RecentTestSetError("Recent test set is empty")

    seen_ids: dict[str, str] = {}
    seen_titles: dict[str, str] = {}
    seen_dois: dict[str, str] = {}
    for index, row in enumerate(rows):
        label = str(row.get("arxiv_id", "")).strip() or f"row{index}"
        missing = [f for f in RECENT_TEST_FIELDS if f not in row]
        if missing:
            raise RecentTestSetError(f"{label}: missing columns {missing}")
        arxiv_id = str(row.get("arxiv_id", "")).strip()
        if not arxiv_id:
            raise RecentTestSetError(f"{label}: empty arxiv_id")
        if normalize_arxiv_id(arxiv_id) != arxiv_id:
            raise RecentTestSetError(f"{label}: arxiv_id must be lowercase versionless id")
        if arxiv_id in seen_ids:
            raise RecentTestSetError(f"Duplicate arxiv_id {arxiv_id}: {seen_ids[arxiv_id]} and {label}")
        seen_ids[arxiv_id] = label

        title = str(row.get("title", "")).strip()
        title_key = normalize_title(title)
        if not title_key:
            raise RecentTestSetError(f"{label}: empty title")
        if title_key in seen_titles:
            raise RecentTestSetError(
                f"Duplicate normalized title for {arxiv_id}: {seen_titles[title_key]}"
            )
        seen_titles[title_key] = label

        doi = str(row.get("doi", "")).strip()
        if doi.upper() != "N/A":
            doi_key = normalize_doi(doi)
            if not doi_key:
                raise RecentTestSetError(f"{label}: invalid DOI {doi!r}")
            if doi_key in seen_dois:
                raise RecentTestSetError(f"Duplicate DOI {doi_key}: {seen_dois[doi_key]} and {label}")
            seen_dois[doi_key] = label

        doi_source = str(row.get("doi_source", "")).strip()
        if doi_source not in {"arxiv_api", "arxiv_issued"}:
            raise RecentTestSetError(
                f"{label}: doi_source must be arxiv_api or arxiv_issued, got {doi_source!r}"
            )
        if doi_source == "arxiv_issued":
            if normalize_doi(doi) != f"10.48550/arxiv.{arxiv_id}":
                raise RecentTestSetError(
                    f"{label}: arxiv_issued DOI must be 10.48550/arXiv.{arxiv_id}, got {doi!r}"
                )

        submitted_raw = str(row.get("submitted_date", "")).strip()
        try:
            after_cutoff = is_after_cutoff(
                submitted_raw,
                cutoff_timestamp_utc=cutoff_timestamp_utc,
                cutoff_date=cutoff_date,
            )
        except ValueError as exc:
            raise RecentTestSetError(f"{label}: invalid submitted_date {submitted_raw!r}: {exc}") from exc
        if not after_cutoff:
            raise RecentTestSetError(
                f"{label}: submitted_date {submitted_raw} is not strictly after cutoff "
                f"{cutoff_timestamp_utc} / date {cutoff_date}"
            )

        category = str(row.get("category", "")).strip()
        if category not in ALLOWED_CATEGORIES:
            raise RecentTestSetError(f"{label}: category {category!r} not in {list(ALLOWED_CATEGORIES)}")

        if not licence_status_ok(row.get("licence_status")):
            raise RecentTestSetError(
                f"{label}: licence_status must be OK (fail closed), got {row.get('licence_status')!r}"
            )
        licence_found = str(row.get("licence_found", "")).strip()
        if licence_found not in OK_LICENCE_LABELS:
            raise RecentTestSetError(
                f"{label}: licence_found {licence_found!r} not in allowed per-paper licences {OK_LICENCE_LABELS}"
            )
        for url_field in ("licence_evidence_url", "source_url", "pdf_url"):
            if not str(row.get(url_field, "")).strip().startswith(("http://", "https://")):
                raise RecentTestSetError(f"{label}: {url_field} must be an http(s) URL")

        sha = str(row.get("pdf_sha256", "")).strip().lower()
        if not _SHA256_RE.match(sha):
            raise RecentTestSetError(f"{label}: pdf_sha256 must be 64 lowercase hex, got {sha!r}")

        try:
            has_abstract = parse_bool(row.get("has_abstract"))
        except RecentTestSetError as exc:
            raise RecentTestSetError(f"{label}: invalid has_abstract: {exc}") from exc
        if not has_abstract:
            raise RecentTestSetError(f"{label}: has_abstract must be true")

        try:
            n_pages = int(str(row.get("n_pages", "")).strip())
            text_chars = int(str(row.get("text_chars", "")).strip())
            abstract_chars = int(str(row.get("abstract_chars", "")).strip())
            relevance_score = int(str(row.get("relevance_score", "")).strip())
            selection_rank = int(str(row.get("selection_rank", "")).strip())
        except ValueError as exc:
            raise RecentTestSetError(f"{label}: numeric provenance field invalid: {exc}") from exc
        if n_pages <= 0:
            raise RecentTestSetError(f"{label}: n_pages must be > 0")
        if text_chars <= MIN_TEXT_CHARS:
            raise RecentTestSetError(
                f"{label}: text_chars {text_chars} must be > {MIN_TEXT_CHARS} (text layer)"
            )
        if abstract_chars < MIN_ABSTRACT_CHARS:
            raise RecentTestSetError(
                f"{label}: abstract_chars {abstract_chars} below {MIN_ABSTRACT_CHARS}"
            )
        groups = [g.strip() for g in str(row.get("matched_groups", "")).split(";") if g.strip()]
        unknown_groups = [g for g in groups if g not in TOPIC_GROUPS]
        if unknown_groups:
            raise RecentTestSetError(f"{label}: unknown matched_groups {unknown_groups}")
        keywords = [k.strip() for k in str(row.get("matched_keywords", "")).split(";") if k.strip()]
        if not keywords:
            raise RecentTestSetError(f"{label}: matched_keywords must be non-empty")
        if relevance_score < MIN_RELEVANCE_GROUPS or not is_relevant_screening(groups):
            raise RecentTestSetError(
                f"{label}: relevance screening failed (score={relevance_score}, groups={groups})"
            )
        if selection_rank <= 0:
            raise RecentTestSetError(f"{label}: selection_rank must be positive")
        if str(row.get("split", "")).strip() != "test":
            raise RecentTestSetError(f"{label}: split must be 'test' (test-only held-out set)")
        versioned = str(row.get("versioned_id", "")).strip()
        if not versioned or normalize_arxiv_id(versioned) != arxiv_id:
            raise RecentTestSetError(f"{label}: versioned_id {versioned!r} must match base arxiv_id")
        local_path = str(row.get("pdf_local_path", "")).strip()
        if not local_path.startswith("data/recent_pdfs/") or not local_path.endswith(".pdf"):
            raise RecentTestSetError(
                f"{label}: pdf_local_path must be under ignored data/recent_pdfs/, got {local_path!r}"
            )


def summarize_recent_rows(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Return JSON-serialisable summary counts for recent-test rows."""
    rows = list(rows)
    categories = Counter(str(r.get("category", "")) for r in rows)
    licences = Counter(str(r.get("licence_found", "")) for r in rows)
    scores = Counter(str(r.get("relevance_score", "")) for r in rows)
    group_counts: Counter[str] = Counter()
    for row in rows:
        for group in str(row.get("matched_groups", "")).split(";"):
            group = group.strip()
            if group:
                group_counts[group] += 1
    dates = [str(r.get("submitted_date", "")) for r in rows if str(r.get("submitted_date", "")).strip()]
    return {
        "papers": len(rows),
        "min_submitted_date": min(dates) if dates else "",
        "max_submitted_date": max(dates) if dates else "",
        "paper_counts_by_category": dict(sorted(categories.items())),
        "paper_counts_by_licence_found": dict(sorted(licences.items())),
        "paper_counts_by_relevance_score": dict(sorted(scores.items())),
        "paper_counts_by_matched_group": dict(sorted(group_counts.items())),
    }
