"""Metadata normalisation and deterministic paper ids (M2-041).

Rules follow ``ALGORITHM_SELECTION.md`` §4: DOIs are lowercase without URL
prefixes, arXiv ids lose ``arXiv:`` and version suffixes, titles are NFKD
normalised to lowercase words, and the canonical key prefers DOI, then arXiv,
then Semantic Scholar id, then a title/year/first-author composite.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable

from csmc07.schemas import Author, PaperRecord, make_paper_id, utcnow

_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)
_ARXIV_PREFIX_RE = re.compile(
    r"^(?:https?://(?:www\.)?arxiv\.org/(?:abs|pdf)/|arxiv:\s*)", re.IGNORECASE
)
_ARXIV_NEW_RE = re.compile(r"^\d{4}\.\d{4,5}$")
_ARXIV_OLD_RE = re.compile(r"^[a-z][a-z\-]*(?:\.[a-z]{2})?/\d{7}$", re.IGNORECASE)
_TRAILING_PUNCT_RE = re.compile(r"[\s.,;:)\]}]+$")
_CURRENT_YEAR = datetime.now().year


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = html.unescape(str(value)).strip()
    return text or None


def _collapse_ws(value: Any) -> str | None:
    text = _clean(value)
    return " ".join(text.split()) if text else None


def normalize_doi(value: Any) -> str | None:
    """Return a lowercase bare DOI, or ``None`` when the value is not a DOI."""
    text = _clean(value)
    if text is None:
        return None
    text = _DOI_PREFIX_RE.sub("", text)
    text = _TRAILING_PUNCT_RE.sub("", text).strip().lower()
    return text if _DOI_RE.match(text) else None


def normalize_arxiv_id(value: Any) -> str | None:
    """Return a bare arXiv id without version suffix, or ``None``."""
    text = _clean(value)
    if text is None:
        return None
    text = _ARXIV_PREFIX_RE.sub("", text)
    text = re.sub(r"\.pdf$", "", text, flags=re.IGNORECASE)
    text = _TRAILING_PUNCT_RE.sub("", text).strip()
    text = re.sub(r"v\d+$", "", text, flags=re.IGNORECASE)
    if _ARXIV_NEW_RE.match(text):
        return text
    if _ARXIV_OLD_RE.match(text):
        return text.lower()
    return None


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_title(value: Any) -> str:
    """Lowercase, NFKD, punctuation-stripped, whitespace-collapsed title."""
    text = _clean(value)
    if text is None:
        return ""
    text = _strip_accents(html.unescape(text)).lower()
    chars = [ch if (ch.isalnum() or ch.isspace()) else " " for ch in text]
    return " ".join("".join(chars).split())


def normalize_authors(raw: Any) -> list[Author]:
    """Normalise S2/string author lists into :class:`Author` objects."""
    if raw is None:
        return []
    if isinstance(raw, str):
        parts: Iterable[Any] = re.split(r"\s+and\s+|;", raw)
    elif isinstance(raw, dict):
        parts = [raw]
    else:
        parts = raw

    authors: list[Author] = []
    seen: set[str] = set()
    for item in parts:
        name: str | None
        affiliation: str | None = None
        if isinstance(item, dict):
            name = _clean(item.get("name"))
            affiliation = _clean(item.get("affiliation"))
        else:
            name = _clean(item)
        if not name:
            continue
        key = name.casefold()
        if key in seen:
            continue
        seen.add(key)
        authors.append(Author(name=name, affiliation=affiliation))
    return authors


def first_author_surname(authors: list[Author]) -> str:
    """Return a comparable surname for the first author (``""`` when absent)."""
    if not authors:
        return ""
    name = authors[0].name.strip()
    if "," in name:
        name = name.split(",", 1)[0]
    else:
        name = name.split()[-1] if name.split() else ""
    return normalize_title(name)


def _valid_year(value: Any) -> int | None:
    try:
        year = int(value)
    except (TypeError, ValueError):
        return None
    return year if 1900 <= year <= _CURRENT_YEAR + 1 else None


def _parse_date(value: Any) -> date | None:
    text = _clean(value)
    if text is None:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


@dataclass(frozen=True)
class _KeyView:
    doi: str | None = None
    arxiv_id: str | None = None
    s2_paper_id: str | None = None
    title: str = ""
    year: int | None = None
    authors: tuple[Author, ...] = ()


def canonical_key(record: Any) -> str:
    """Deterministic dedup/id key for a record-like object.

    Order: DOI, arXiv id, Semantic Scholar id, then
    ``t:<normalised title>|<year>|<first-author surname>``.
    """
    doi = normalize_doi(getattr(record, "doi", None))
    if doi:
        return f"doi:{doi}"
    arxiv_id = normalize_arxiv_id(getattr(record, "arxiv_id", None))
    if arxiv_id:
        return f"arxiv:{arxiv_id}"
    s2_id = _clean(getattr(record, "s2_paper_id", None))
    if s2_id:
        return f"s2:{s2_id}"
    title = normalize_title(getattr(record, "title", None))
    year = _valid_year(getattr(record, "year", None))
    authors = list(getattr(record, "authors", []) or [])
    return f"t:{title}|{year or ''}|{first_author_surname(authors)}"


def to_paper_record(
    provider: str,
    raw: dict[str, Any],
    *,
    retrieved_at: datetime | None = None,
) -> PaperRecord:
    """Convert a raw provider payload into the canonical :class:`PaperRecord`."""
    if not isinstance(raw, dict):
        raise ValueError("raw provider payload must be a mapping")

    external = raw.get("externalIds") or {}
    if not isinstance(external, dict):
        external = {}

    doi = normalize_doi(raw.get("doi") or external.get("DOI"))
    arxiv_id = normalize_arxiv_id(raw.get("arxiv_id") or external.get("ArXiv"))

    oa = raw.get("openAccessPdf")
    pdf_url = _clean(raw.get("pdf_url"))
    if pdf_url is None and isinstance(oa, dict):
        pdf_url = _clean(oa.get("url"))

    s2_paper_id = _clean(raw.get("paperId") or raw.get("s2_paper_id"))

    year = _valid_year(raw.get("year"))
    publication_date = _parse_date(raw.get("publicationDate"))

    title = _clean(raw.get("title")) or ""
    authors = normalize_authors(raw.get("authors"))

    key_view = _KeyView(
        doi=doi,
        arxiv_id=arxiv_id,
        s2_paper_id=s2_paper_id,
        title=title,
        year=year,
        authors=tuple(authors),
    )
    paper_id = make_paper_id(canonical_key(key_view))

    return PaperRecord(
        paper_id=paper_id,
        title=title,
        authors=authors,
        abstract=_collapse_ws(raw.get("abstract")),
        year=year,
        venue=_clean(raw.get("venue")),
        doi=doi,
        arxiv_id=arxiv_id,
        s2_paper_id=s2_paper_id,
        url=_clean(raw.get("url")),
        pdf_url=pdf_url,
        citation_count=raw.get("citationCount")
        if isinstance(raw.get("citationCount"), int)
        else None,
        provider=provider,
        retrieved_at=retrieved_at or utcnow(),
        publication_date=publication_date,
    )


__all__ = [
    "canonical_key",
    "first_author_surname",
    "normalize_arxiv_id",
    "normalize_authors",
    "normalize_doi",
    "normalize_title",
    "to_paper_record",
]
