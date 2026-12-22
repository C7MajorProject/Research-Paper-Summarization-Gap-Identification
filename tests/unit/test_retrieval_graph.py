"""Tests for M2-045/M2-046 Semantic Scholar graph and links."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from csmc07.config import Settings
from csmc07.retrieval.base import ProviderError
from csmc07.retrieval.http import JsonDiskCache
from csmc07.retrieval.links import build_links
from csmc07.retrieval.semantic_scholar_graph import (
    SemanticScholarGraph,
    get_citations,
    get_references,
    resolve_paper,
)
from csmc07.schemas import (
    ParserInfo,
    ParsedPaper,
    Reference,
    utcnow,
)
from csmc07.retrieval.normalize import to_paper_record

BASE = "https://api.example.test/graph/v1"


def make_graph(tmp_path, **overrides):
    settings = Settings(
        semantic_scholar_base_url=BASE,
        semantic_scholar_max_retries=overrides.pop("max_retries", 0),
        paths={"s2_cache": str(tmp_path / "s2cache")},
    )
    cache = JsonDiskCache(tmp_path / "cache", ttl_days=7)
    return SemanticScholarGraph(
        settings, cache=cache, sleep=lambda _: None, rng=lambda: 0.0
    )


def s2_paper(pid="s2-1", title="Paper Title", **extra):
    data = {
        "paperId": pid,
        "title": title,
        "abstract": "Abstract",
        "year": 2026,
        "venue": "Venue",
        "authors": [{"name": "Ada Lovelace"}],
        "externalIds": {},
        "openAccessPdf": None,
        "citationCount": 3,
        "url": f"https://s2.test/{pid}",
        "publicationDate": "2026-02-01",
    }
    data.update(extra)
    return data


def record(title="Paper Title", **extra):
    raw = {"title": title, **extra}
    return to_paper_record("upload", raw)


def parsed_paper(metadata, references):
    return ParsedPaper(
        paper_id=metadata.paper_id,
        metadata=metadata,
        references=references,
        parser=ParserInfo(name="pymupdf"),
    )


@respx.mock
def test_resolve_by_doi(tmp_path):
    route = respx.get(f"{BASE}/paper/DOI:10.1000/abc").mock(
        return_value=httpx.Response(200, json=s2_paper("s2-doi"))
    )
    metadata = record("Paper Title", doi="https://doi.org/10.1000/ABC")
    resolution = make_graph(tmp_path).resolve(metadata)
    assert resolution.s2_paper_id == "s2-doi"
    assert resolution.matched_by == "doi"
    assert route.call_count == 1


@respx.mock
def test_resolve_by_arxiv_after_doi_404(tmp_path):
    respx.get(f"{BASE}/paper/DOI:10.1000/missing").mock(
        return_value=httpx.Response(404, json={"error": "not found"})
    )
    respx.get(f"{BASE}/paper/ARXIV:2601.04377").mock(
        return_value=httpx.Response(200, json=s2_paper("s2-arxiv"))
    )
    metadata = record("Paper Title", doi="10.1000/missing", arxiv_id="2601.04377v2")
    resolution = make_graph(tmp_path).resolve(metadata)
    assert resolution.s2_paper_id == "s2-arxiv"
    assert resolution.matched_by == "arxiv"


@respx.mock
def test_resolve_by_title_fuzzy(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    s2_paper("s2-bad", "Completely Different", year=2026),
                    s2_paper(
                        "s2-good",
                        "Attention Is All You Need",
                        year=2017,
                        authors=[{"name": "Ashish Vaswani"}],
                    ),
                ]
            },
        )
    )
    metadata = record(
        "Attention is all you need!",
        year=2017,
        authors=[{"name": "Ashish Vaswani"}],
    )
    resolution = make_graph(tmp_path).resolve(metadata)
    assert resolution.s2_paper_id == "s2-good"
    assert resolution.matched_by == "title"


@respx.mock
def test_resolve_unresolved(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    resolution = make_graph(tmp_path).resolve(record("Nothing Matches"))
    assert resolution.s2_paper_id is None
    assert resolution.matched_by == "none"


@respx.mock
def test_resolve_uses_existing_s2_id_without_http(tmp_path):
    metadata = record("Paper", s2_paper_id="s2-existing")
    resolution = make_graph(tmp_path).resolve(metadata)
    assert resolution.s2_paper_id == "s2-existing"


@respx.mock
def test_references_pagination_and_contexts(tmp_path):
    def handler(request):
        offset = request.url.params["offset"]
        if offset == "0":
            return httpx.Response(
                200,
                json={
                    "total": 3,
                    "data": [
                        {
                            "citedPaper": s2_paper("r1", "Ref One"),
                            "contexts": ["ctx a"],
                            "isInfluential": True,
                        },
                        {
                            "citedPaper": s2_paper("r2", "Ref Two"),
                            "contexts": [],
                            "isInfluential": False,
                        },
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "total": 3,
                "data": [
                    {
                        "citedPaper": s2_paper("r3", "Ref Three"),
                        "contexts": ["ctx c"],
                        "isInfluential": None,
                    }
                ],
            },
        )

    respx.get(f"{BASE}/paper/s2-root/references").mock(side_effect=handler)
    batch = make_graph(tmp_path).get_references("s2-root", limit=2)
    assert {item.record.s2_paper_id for item in batch.items} == {"r1", "r2", "r3"}
    by_id = {item.record.s2_paper_id: item for item in batch.items}
    assert by_id["r1"].source == "s2"
    assert by_id["r1"].is_influential is True
    assert by_id["r1"].contexts == ["ctx a"]
    assert batch.total == 3
    assert batch.truncated is False


@respx.mock
def test_citations_truncation_when_max_links(tmp_path):
    respx.get(f"{BASE}/paper/s2-root/citations").mock(
        return_value=httpx.Response(
            200,
            json={
                "total": 10,
                "data": [
                    {"citingPaper": s2_paper(f"c{i}", f"Cite {i}"), "contexts": ["x"]}
                    for i in range(3)
                ],
            },
        )
    )
    batch = make_graph(tmp_path).get_citations("s2-root", limit=10, max_links=2)
    assert len(batch.items) == 2
    assert batch.total == 10
    assert batch.truncated is True


@respx.mock
def test_graph_failure_raises(tmp_path):
    respx.get(f"{BASE}/paper/s2-root/references").mock(
        return_value=httpx.Response(500, json={"error": "boom"})
    )
    with pytest.raises(ProviderError):
        make_graph(tmp_path).get_references("s2-root")


@respx.mock
def test_build_links_cross_checks_parsed_references(tmp_path):
    respx.get(f"{BASE}/paper/DOI:10.1000/root").mock(
        return_value=httpx.Response(200, json=s2_paper("s2-root"))
    )
    respx.get(f"{BASE}/paper/s2-root/references").mock(
        return_value=httpx.Response(
            200,
            json={
                "total": 2,
                "data": [
                    {
                        "citedPaper": s2_paper(
                            "r-doi",
                            "Matched By DOI",
                            year=2020,
                            externalIds={"DOI": "10.1000/REF1"},
                        ),
                        "contexts": ["a"],
                    },
                    {
                        "citedPaper": s2_paper(
                            "r-title",
                            "Matched By Title Only",
                            year=2021,
                            authors=[{"name": "Alan Turing"}],
                        ),
                        "contexts": [],
                    },
                ],
            },
        )
    )
    respx.get(f"{BASE}/paper/s2-root/citations").mock(
        return_value=httpx.Response(
            200,
            json={"total": 1, "data": [{"citingPaper": s2_paper("c-1", "Citing")}]},
        )
    )
    metadata = record("Root", doi="10.1000/root")
    refs = [
        Reference(ref_id="b0", title="Different parsed title", year=2020, doi="10.1000/ref1"),
        Reference(ref_id="b1", title="Matched by title only", year=2021),
        Reference(ref_id="b2", title="Not in S2 at all", year=2022),
    ]
    links = build_links(parsed_paper(metadata, refs), graph=make_graph(tmp_path))
    assert links.status == "OK"
    assert links.s2_paper_id == "s2-root"
    assert links.matched_by == "doi"
    assert links.n_parsed_refs == 3
    assert links.n_matched_refs == 2
    sources = {link.record.s2_paper_id: (link.source, link.parsed_ref_id) for link in links.references}
    assert sources["r-doi"] == ("both", "b0")
    assert sources["r-title"] == ("both", "b1")
    assert [link.record.s2_paper_id for link in links.citations] == ["c-1"]
    assert links.truncated is False


@respx.mock
def test_build_links_matches_raw_only_reference(tmp_path):
    respx.get(f"{BASE}/paper/s2-root/references").mock(
        return_value=httpx.Response(
            200,
            json={
                "total": 2,
                "data": [
                    {
                        "citedPaper": s2_paper(
                            "r-raw",
                            "A Very Specific Reference Title",
                            year=2023,
                        )
                    },
                    {
                        "citedPaper": s2_paper(
                            "r-doi-raw",
                            "Another Work",
                            year=2022,
                            externalIds={"DOI": "10.1000/RAWTEXT"},
                        )
                    },
                ],
            },
        )
    )
    respx.get(f"{BASE}/paper/s2-root/citations").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )
    metadata = record("Root", s2_paper_id="s2-root")
    refs = [
        Reference(
            ref_id="b0",
            raw="Ada Lovelace. 2023. A Very Specific Reference Title. In Venue.",
            year=2023,
        ),
        Reference(
            ref_id="b1",
            raw="Alan Turing. 2022. Another Work. https://doi.org/10.1000/rawtext.",
            year=2022,
        ),
    ]
    links = build_links(parsed_paper(metadata, refs), graph=make_graph(tmp_path))
    assert links.n_matched_refs == 2
    sources = {link.record.s2_paper_id: link.source for link in links.references}
    assert sources == {"r-raw": "both", "r-doi-raw": "both"}


@respx.mock
def test_build_links_unresolved(tmp_path):
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    metadata = record("Unknown Paper")
    refs = [Reference(ref_id="b0", title="Ref")]
    links = build_links(parsed_paper(metadata, refs), graph=make_graph(tmp_path))
    assert links.status == "UNRESOLVED"
    assert links.matched_by == "none"
    assert links.n_parsed_refs == 1
    assert links.n_matched_refs == 0
    assert links.references == []


@respx.mock
def test_build_links_provider_error(tmp_path):
    respx.get(f"{BASE}/paper/s2-root/references").mock(
        return_value=httpx.Response(503, json={"error": "busy"})
    )
    metadata = record("Root", s2_paper_id="s2-root")
    links = build_links(parsed_paper(metadata, []), graph=make_graph(tmp_path))
    assert links.status == "ERROR"
    assert links.s2_paper_id == "s2-root"
    assert links.errors


@respx.mock
def test_recorded_reference_fixture_round_trip(tmp_path):
    fixture = (
        Path(__file__).resolve().parents[2]
        / "tests"
        / "fixtures"
        / "s2"
        / "references_attention.json"
    )
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    respx.get(
        f"{BASE}/paper/DOI:10.48550/arXiv.1706.03762/references"
    ).mock(return_value=httpx.Response(200, json=payload))
    batch = make_graph(tmp_path).get_references(
        "DOI:10.48550/arXiv.1706.03762", limit=3
    )
    assert len(batch.items) == 3
    assert all(item.source == "s2" for item in batch.items)
    assert all(item.record.title for item in batch.items)
    assert batch.truncated is False


@respx.mock
def test_module_wrappers(tmp_path):
    respx.get(f"{BASE}/paper/DOI:10.1000/x").mock(
        return_value=httpx.Response(200, json=s2_paper("s2-x"))
    )
    respx.get(f"{BASE}/paper/s2-x/references").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )
    respx.get(f"{BASE}/paper/s2-x/citations").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )
    graph = make_graph(tmp_path)
    resolution = resolve_paper(record("X", doi="10.1000/x"), settings=graph.settings)
    assert resolution.s2_paper_id == "s2-x"
    assert get_references("s2-x", settings=graph.settings).items == []
    assert get_citations("s2-x", settings=graph.settings).items == []
