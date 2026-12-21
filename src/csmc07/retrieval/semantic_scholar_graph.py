"""Semantic Scholar paper resolution, references and citations (M2-045)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable, Literal

import httpx
from rapidfuzz import fuzz

from csmc07.config import Settings, get_settings
from csmc07.retrieval.base import LinkBatch, ProviderError
from csmc07.retrieval.http import JsonDiskCache, fetch_json, make_client
from csmc07.retrieval.normalize import (
    first_author_surname,
    normalize_arxiv_id,
    normalize_doi,
    normalize_title,
    to_paper_record,
)
from csmc07.schemas import LinkedPaper, PaperRecord

logger = logging.getLogger(__name__)

PROVIDER_NAME = "semantic_scholar"
PAPER_FIELDS = (
    "paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,"
    "citationCount,url,publicationDate"
)
TITLE_MATCH_THRESHOLD = 95
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class Resolution:
    s2_paper_id: str | None
    matched_by: Literal["doi", "arxiv", "title", "none"]
    record: PaperRecord | None = None


class SemanticScholarGraph:
    """Thin wrapper over the S2 Graph API used by M2-045/M2-046."""

    name = PROVIDER_NAME

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: httpx.Client | None = None,
        cache: JsonDiskCache | None = None,
        sleep: Callable[[float], None] | None = None,
        rng: Callable[[], float] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.base_url = self.settings.semantic_scholar_base_url.rstrip("/")
        self.client = client or make_client(
            self.base_url,
            api_key=self.settings.s2_api_key,
            contact_email=self.settings.contact_email,
        )
        self.cache = cache or JsonDiskCache(
            self.settings.s2_cache_dir,
            ttl_days=self.settings.semantic_scholar_cache_ttl_days,
        )
        self._sleep = sleep
        self._rng = rng

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "timeout": self.settings.semantic_scholar_timeout_s,
            "max_retries": self.settings.semantic_scholar_max_retries,
            "cache": self.cache,
            "provider": self.name,
        }
        if self._sleep is not None:
            kwargs["sleep"] = self._sleep
        if self._rng is not None:
            kwargs["rng"] = self._rng
        return fetch_json(self.client, f"{self.base_url}{path}", params=params, **kwargs)

    def _paper_by_id(self, key: str) -> PaperRecord | None:
        try:
            raw = self._get(f"/paper/{key}", {"fields": PAPER_FIELDS})
        except ProviderError as exc:
            if exc.status_code == 404:
                return None
            raise
        return to_paper_record(self.name, raw)

    def resolve(self, parsed_or_record: Any) -> Resolution:
        """Resolve a parsed paper/record to an S2 id (DOI, arXiv, then title)."""
        record = getattr(parsed_or_record, "metadata", parsed_or_record)
        if not isinstance(record, PaperRecord):
            raise TypeError("resolve() expects a PaperRecord or ParsedPaper")

        if record.s2_paper_id:
            matched: Literal["doi", "arxiv", "title"] = (
                "doi" if record.doi else "arxiv" if record.arxiv_id else "title"
            )
            return Resolution(record.s2_paper_id, matched, record)

        doi = normalize_doi(record.doi)
        if doi:
            found = self._paper_by_id(f"DOI:{doi}")
            if found is not None and found.s2_paper_id:
                return Resolution(found.s2_paper_id, "doi", found)

        arxiv_id = normalize_arxiv_id(record.arxiv_id)
        if arxiv_id:
            found = self._paper_by_id(f"ARXIV:{arxiv_id}")
            if found is not None and found.s2_paper_id:
                return Resolution(found.s2_paper_id, "arxiv", found)

        if normalize_title(record.title):
            found = self._resolve_by_title(record)
            if found is not None and found.s2_paper_id:
                return Resolution(found.s2_paper_id, "title", found)

        return Resolution(None, "none", None)

    def _resolve_by_title(self, record: PaperRecord) -> PaperRecord | None:
        payload = self._get(
            "/paper/search",
            {"query": record.title, "limit": 5, "fields": PAPER_FIELDS},
        )
        candidates = payload.get("data") or []
        best: tuple[float, PaperRecord] | None = None
        for raw in candidates:
            if not isinstance(raw, dict):
                continue
            candidate = to_paper_record(self.name, raw)
            score = fuzz.token_set_ratio(
                normalize_title(record.title), normalize_title(candidate.title)
            )
            if score < TITLE_MATCH_THRESHOLD:
                continue
            if record.year is not None and candidate.year is not None:
                if abs(record.year - candidate.year) > 1:
                    continue
            surname_a = first_author_surname(record.authors)
            surname_b = first_author_surname(candidate.authors)
            if surname_a and surname_b and surname_a != surname_b:
                continue
            if best is None or score > best[0]:
                best = (score, candidate)
        return best[1] if best else None

    def _links(
        self,
        paper_key: str,
        direction: Literal["references", "citations"],
        *,
        limit: int = 100,
        max_links: int = 500,
    ) -> LinkBatch:
        page_size = max(1, min(limit, MAX_PAGE_SIZE))
        max_links = max(1, min(max_links, self.settings.semantic_scholar_max_links))
        key_field = "citedPaper" if direction == "references" else "citingPaper"

        items: dict[str, LinkedPaper] = {}
        errors: list[str] = []
        fetched = 0
        offset = 0
        total: int | None = None

        while fetched < max_links:
            payload = self._get(
                f"/paper/{paper_key}/{direction}",
                {"limit": page_size, "offset": offset, "fields": PAPER_FIELDS},
            )
            page = payload.get("data") or []
            if not isinstance(page, list):
                raise ProviderError(f"{direction} payload 'data' is not a list", provider=self.name)
            if isinstance(payload.get("total"), int):
                total = payload["total"]
            for entry in page:
                if not isinstance(entry, dict):
                    continue
                raw_paper = entry.get(key_field)
                if not isinstance(raw_paper, dict):
                    continue
                fetched += 1
                try:
                    record = to_paper_record(self.name, raw_paper)
                except ValueError as exc:
                    errors.append(f"skipped linked paper: {exc}")
                    continue
                existing = items.get(record.paper_id)
                contexts = [c for c in (entry.get("contexts") or []) if isinstance(c, str)]
                influential = entry.get("isInfluential")
                if existing is None:
                    items[record.paper_id] = LinkedPaper(
                        record=record,
                        source="s2",
                        is_influential=bool(influential) if influential is not None else None,
                        contexts=contexts,
                    )
                else:
                    merged_contexts = list(dict.fromkeys([*existing.contexts, *contexts]))
                    merged_influential = existing.is_influential
                    if merged_influential is None and influential is not None:
                        merged_influential = bool(influential)
                    elif merged_influential is not None and influential:
                        merged_influential = True
                    items[record.paper_id] = existing.model_copy(
                        update={
                            "contexts": merged_contexts,
                            "is_influential": merged_influential,
                        }
                    )
                if fetched >= max_links:
                    break

            offset += len(page)
            if not page or len(page) < page_size:
                break
            if total is not None and offset >= total:
                break

        truncated = total is not None and fetched < total
        ordered = sorted(items.values(), key=lambda link: link.record.paper_id)
        return LinkBatch(items=ordered, total=total, truncated=truncated, errors=errors)

    def get_references(
        self, paper_key: str, limit: int = 100, max_links: int = 500
    ) -> LinkBatch:
        return self._links(paper_key, "references", limit=limit, max_links=max_links)

    def get_citations(
        self, paper_key: str, limit: int = 100, max_links: int = 500
    ) -> LinkBatch:
        return self._links(paper_key, "citations", limit=limit, max_links=max_links)


def resolve_paper(parsed_or_record: Any, **kwargs: Any) -> Resolution:
    """Module-level convenience wrapper around :meth:`SemanticScholarGraph.resolve`."""
    return SemanticScholarGraph(**kwargs).resolve(parsed_or_record)


def get_references(paper_key: str, limit: int = 100, max_links: int = 500, **kwargs: Any) -> LinkBatch:
    return SemanticScholarGraph(**kwargs).get_references(paper_key, limit=limit, max_links=max_links)


def get_citations(paper_key: str, limit: int = 100, max_links: int = 500, **kwargs: Any) -> LinkBatch:
    return SemanticScholarGraph(**kwargs).get_citations(paper_key, limit=limit, max_links=max_links)


__all__ = [
    "Resolution",
    "SemanticScholarGraph",
    "get_citations",
    "get_references",
    "resolve_paper",
    "PAPER_FIELDS",
    "TITLE_MATCH_THRESHOLD",
]
