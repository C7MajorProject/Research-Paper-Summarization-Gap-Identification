"""Tests for the Semantic Scholar search provider (M2-040)."""
from __future__ import annotations

import httpx
import pytest
import respx

from csmc07.config import Settings
from csmc07.retrieval.base import ProviderError
from csmc07.retrieval.http import JsonDiskCache
from csmc07.retrieval.semantic_scholar import MAX_PAGE_SIZE, SEARCH_FIELDS, SemanticScholarProvider
from csmc07.retrieval import semantic_scholar

BASE = "https://api.example.test/graph/v1"


def make_provider(tmp_path, **overrides):
    settings = Settings(
        semantic_scholar_base_url=BASE,
        semantic_scholar_max_retries=overrides.pop("max_retries", 0),
        paths={"s2_cache": str(tmp_path / "s2cache")},
    )
    cache = JsonDiskCache(tmp_path / "cache", ttl_days=7)
    return SemanticScholarProvider(
        settings,
        cache=cache,
        sleep=lambda _: None,
        rng=lambda: 0.0,
    )


def paper(pid: str, title: str = "Title", **extra):
    base = {"paperId": pid, "title": title, "year": 2026}
    base.update(extra)
    return base


@respx.mock
def test_search_normal_and_missing_fields(tmp_path):
    route = respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "total": 2,
                "data": [
                    paper(
                        "s2-1",
                        "First",
                        abstract=None,
                        externalIds=None,
                        openAccessPdf=None,
                        authors=[{"name": "Ada Lovelace"}],
                    ),
                    paper(
                        "s2-2",
                        "Second",
                        externalIds={"DOI": "10.1000/ABC"},
                        openAccessPdf={"url": "https://example.test/2.pdf"},
                    ),
                ],
            },
        )
    )
    provider = make_provider(tmp_path)
    records = provider.search("query", limit=10)
    assert len(records) == 2
    assert records[0].provider == "semantic_scholar"
    assert records[0].abstract is None
    assert records[1].doi == "10.1000/abc"
    assert records[1].pdf_url == "https://example.test/2.pdf"
    params = route.calls[0].request.url.params
    assert params["query"] == "query"
    assert params["fields"] == SEARCH_FIELDS


@respx.mock
def test_search_paginates(monkeypatch, tmp_path):
    monkeypatch.setattr(semantic_scholar, "MAX_PAGE_SIZE", 2)
    assert MAX_PAGE_SIZE == 100 or MAX_PAGE_SIZE == 2
    offsets: list[int] = []

    def handler(request):
        offsets.append(int(request.url.params["offset"]))
        if request.url.params["offset"] == "0":
            return httpx.Response(
                200, json={"total": 3, "data": [paper("a"), paper("b")]}
            )
        return httpx.Response(200, json={"total": 3, "data": [paper("c")]})

    respx.get(f"{BASE}/paper/search").mock(side_effect=handler)
    provider = make_provider(tmp_path)
    records = provider.search("query", limit=3)
    assert [r.s2_paper_id for r in records] == ["a", "b", "c"]
    assert offsets == [0, 2]


@respx.mock
def test_search_year_filter(tmp_path):
    route = respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )
    provider = make_provider(tmp_path)
    assert provider.search("q", limit=5, year_min=2020, year_max=2024) == []
    assert route.calls[0].request.url.params["year"] == "2020-2024"


@respx.mock
def test_search_429_retry_after_then_success(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "rate"}),
            httpx.Response(200, json={"total": 1, "data": [paper("ok")]}),
        ]
    )
    provider = make_provider(tmp_path, max_retries=2)
    records = provider.search("q", limit=1)
    assert [r.s2_paper_id for r in records] == ["ok"]


@respx.mock
def test_search_empty_results(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )
    provider = make_provider(tmp_path)
    assert provider.search("nothing", limit=10) == []


@respx.mock
def test_search_total_failure_raises(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(503, json={"error": "busy"})
    )
    provider = make_provider(tmp_path, max_retries=1)
    with pytest.raises(ProviderError):
        provider.search("q", limit=5)


@respx.mock
def test_search_partial_page_returns_collected(monkeypatch, tmp_path):
    monkeypatch.setattr(semantic_scholar, "MAX_PAGE_SIZE", 1)
    respx.get(f"{BASE}/paper/search").mock(
        side_effect=[
            httpx.Response(200, json={"total": 2, "data": [paper("a")]}),
            httpx.Response(503, json={"error": "busy"}),
        ]
    )
    provider = make_provider(tmp_path, max_retries=0)
    records = provider.search("q", limit=2)
    assert [r.s2_paper_id for r in records] == ["a"]
    assert provider.last_errors


@respx.mock
def test_search_malformed_json_raises(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, content=b"{broken")
    )
    provider = make_provider(tmp_path)
    with pytest.raises(ProviderError):
        provider.search("q", limit=1)


@respx.mock
def test_api_key_header_is_sent(tmp_path):
    route = respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )
    settings = Settings(
        semantic_scholar_base_url=BASE,
        s2_api_key="secret-key",
        paths={"s2_cache": str(tmp_path / "s2cache")},
    )
    provider = SemanticScholarProvider(settings, cache=JsonDiskCache(tmp_path / "c"))
    provider.search("q", limit=1)
    assert route.calls[0].request.headers["x-api-key"] == "secret-key"
