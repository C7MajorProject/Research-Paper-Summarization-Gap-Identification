"""Tests for M2-042 deduplication."""
from __future__ import annotations

from csmc07.retrieval.dedup import deduplicate
from csmc07.retrieval.normalize import canonical_key
from csmc07.schemas import Author, PaperRecord, make_paper_id, utcnow


def rec(title="Paper Title", *, provider="semantic_scholar", **kwargs):
    data = {
        "title": title,
        "authors": kwargs.pop("authors", [Author(name="Ada Lovelace")]),
        "year": kwargs.pop("year", 2026),
        "provider": provider,
        "retrieved_at": utcnow(),
    }
    data.update(kwargs)
    key = canonical_key(type("View", (), data)())
    return PaperRecord(paper_id=make_paper_id(key), **data)


def test_strong_doi_merge_and_merge_log():
    a = rec(doi="https://doi.org/10.1000/ABC", abstract=None, venue=None)
    b = rec(
        doi="10.1000/abc",
        provider="crossref",
        abstract="Much longer abstract text",
        venue="Venue",
        s2_paper_id="s2-1",
    )
    merged, events = deduplicate([a, b])
    assert len(merged) == 1
    assert merged[0].venue == "Venue"
    assert merged[0].abstract == "Much longer abstract text"
    assert merged[0].s2_paper_id == "s2-1"
    assert merged[0].paper_id == make_paper_id("doi:10.1000/abc")
    assert len(events) == 1
    assert events[0].kept_id == merged[0].paper_id
    assert len(events[0].merged_ids) == 1
    assert "strong:doi" in events[0].reason
    assert a.paper_id in merged[0].merged_from


def test_strong_arxiv_merge():
    a = rec(arxiv_id="2601.04377v1")
    b = rec(arxiv_id="arXiv:2601.04377")
    merged, events = deduplicate([a, b])
    assert len(merged) == 1
    assert len(events) == 1


def test_strong_s2_merge():
    a = rec(s2_paper_id="s2-x")
    b = rec(s2_paper_id="s2-x")
    merged, events = deduplicate([a, b])
    assert len(merged) == 1


def test_weak_merge_preprint_published_same_title():
    a = rec("Attention Is All You Need", year=2017, arxiv_id="1706.03762")
    b = rec("Attention Is All You Need.", year=2018, doi="10.5555/3295222")
    merged, events = deduplicate([a, b])
    assert len(merged) == 1
    assert merged[0].doi == "10.5555/3295222"
    assert merged[0].arxiv_id == "1706.03762"
    assert events[0].reason == "weak:title"


def test_part_i_and_part_ii_never_merge():
    a = rec("A Survey of Methods, Part I", year=2024)
    b = rec("A Survey of Methods, Part II", year=2024)
    merged, events = deduplicate([a, b])
    assert len(merged) == 2
    assert events == []


def test_same_title_different_year_never_merge():
    a = rec("Same Title", year=2015)
    b = rec("Same Title", year=2020)
    merged, events = deduplicate([a, b])
    assert len(merged) == 2


def test_same_title_different_authors_never_merge():
    a = rec("Same Title", year=2026, authors=[Author(name="Ada Lovelace")])
    b = rec("Same Title", year=2026, authors=[Author(name="Alan Turing")])
    merged, _ = deduplicate([a, b])
    assert len(merged) == 2


def test_authors_missing_allows_weak_merge():
    a = rec("Same Title", year=2026, authors=[])
    b = rec("Same Title", year=2026, authors=[])
    merged, _ = deduplicate([a, b])
    assert len(merged) == 1


def test_deterministic_output_regardless_of_input_order():
    records = [
        rec("Unique One", year=2020, doi="10.1000/one"),
        rec("Unique Two", year=2021, doi="10.1000/two"),
        rec("Unique One", year=2020, doi="10.1000/one", venue="V"),
    ]
    first, events_first = deduplicate(records)
    second, events_second = deduplicate(list(reversed(records)))
    assert [r.paper_id for r in first] == [r.paper_id for r in second]
    assert [e.model_dump() for e in events_first] == [e.model_dump() for e in events_second]


def test_empty_input():
    assert deduplicate([]) == ([], [])
