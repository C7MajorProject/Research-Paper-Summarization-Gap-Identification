"""Semantic Scholar Graph API search provider (M2-040)."""
from __future__ import annotations

import logging
from typing import Any, Callable

import httpx

from csmc07.config import Settings, get_settings
from csmc07.retrieval.base import ProviderError
from csmc07.retrieval.http import JsonDiskCache, fetch_json, make_client
from csmc07.retrieval.normalize import to_paper_record
from csmc07.schemas import PaperRecord

logger = logging.getLogger(__name__)

PROVIDER_NAME = "semantic_scholar"
SEARCH_FIELDS = (
    "paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,"
    "citationCount,url,publicationDate"
)
MAX_PAGE_SIZE = 100


class SemanticScholarProvider:
    """``PaperSearchProvider`` implementation backed by ``/paper/search``."""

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
        self.last_errors: list[str] = []

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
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

    @staticmethod
    def _year_filter(year_min: int | None, year_max: int | None) -> str | None:
        if year_min is None and year_max is None:
            return None
        return f"{year_min if year_min is not None else ''}-{year_max if year_max is not None else ''}"

    def search(
        self,
        query: str,
        limit: int = 20,
        year_min: int | None = None,
        year_max: int | None = None,
        **_: Any,
    ) -> list[PaperRecord]:
        """Return up to ``limit`` normalised records, paginating as needed."""
        if limit <= 0:
            return []
        self.last_errors = []
        records: list[PaperRecord] = []
        offset = 0
        page_size = min(MAX_PAGE_SIZE, limit)

        while len(records) < limit:
            params: dict[str, Any] = {
                "query": query,
                "limit": page_size,
                "offset": offset,
                "fields": SEARCH_FIELDS,
            }
            year = self._year_filter(year_min, year_max)
            if year:
                params["year"] = year
            try:
                payload = self._get("/paper/search", params)
            except ProviderError as exc:
                if not records:
                    raise
                self.last_errors.append(str(exc))
                logger.warning("partial search results for %r: %s", query, exc)
                break

            page = payload.get("data") or []
            if not isinstance(page, list):
                raise ProviderError(
                    "search payload 'data' is not a list", provider=self.name
                )
            for raw in page:
                if not isinstance(raw, dict):
                    continue
                try:
                    records.append(to_paper_record(self.name, raw))
                except ValueError as exc:  # missing/odd fields are tolerated
                    self.last_errors.append(f"skipped record: {exc}")
                if len(records) >= limit:
                    break

            total = payload.get("total")
            offset += len(page)
            if not page or len(page) < page_size:
                break
            if isinstance(total, int) and offset >= total:
                break

        return records[:limit]


__all__ = ["SemanticScholarProvider", "SEARCH_FIELDS", "PROVIDER_NAME"]
