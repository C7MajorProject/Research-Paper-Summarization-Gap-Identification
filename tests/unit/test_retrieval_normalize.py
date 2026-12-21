"""Tests for M2-041 metadata normalisation."""
from __future__ import annotations

from datetime import date

import pytest

from csmc07.retrieval.normalize import (
    canonical_key,
    first_author_surname,
    normalize_arxiv_id,
    normalize_authors,
    normalize_doi,
    normalize_title,
    to_paper_record,
)
from csmc07.schemas import Author, PaperRecord, make_paper_id


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("10.1038/NATURE12373", "10.1038/nature12373"),
        ("https://doi.org/10.1000/XYZ123", "10.1000/xyz123"),
        ("http://dx.doi.org/10.5555/ABC.1.", "10.5555/abc.1"),
        ("doi: 10.1145/3292500.3330701", "10.1145/3292500.3330701"),
        ("  10.1000/182  ", "10.1000/182"),
        (None, None),
        ("", None),
        ("not-a-doi", None),
        ("N/A", None),
    ],
)
def test_normalize_doi(raw, expected):
    assert normalize_doi(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("arXiv:2601.04377v2", "2601.04377"),
        ("https://arxiv.org/abs/2601.04377", "2601.04377"),
        ("https://arxiv.org/pdf/2601.04377.pdf", "2601.04377"),
        ("2601.04377", "2601.04377"),
        ("cs/0112017v1", "cs/0112017"),
        ("math.GT/0309136", "math.gt/0309136"),
        ("arXiv:hep-th/9901001", "hep-th/9901001"),
        (None, None),
        ("", None),
        ("not-an-id", None),
    ],
)
def test_normalize_arxiv_id(raw, expected):
    assert normalize_arxiv_id(raw) == expected


def test_normalize_title_unicode_and_punctuation():
    assert normalize_title("  ÜBER: the—Test!  ") == "uber the test"
    assert normalize_title("A/B testing & evaluation") == "a b testing evaluation"
    assert normalize_title(None) == ""


def test_normalize_authors_variants():
    authors = normalize_authors(
        [
            {"name": "Ada Lovelace", "affiliation": "Analytical Engine"},
            {"name": "Ada Lovelace"},
            "Alan Turing",
        ]
    )
    assert [a.name for a in authors] == ["Ada Lovelace", "Alan Turing"]
    assert authors[0].affiliation == "Analytical Engine"
    assert normalize_authors(None) == []
    assert [a.name for a in normalize_authors("Ada Lovelace and Alan Turing")] == [
        "Ada Lovelace",
        "Alan Turing",
    ]


def test_first_author_surname_forms():
    assert first_author_surname([Author(name="Ada Lovelace")]) == "lovelace"
    assert first_author_surname([Author(name="Lovelace, Ada")]) == "lovelace"
    assert first_author_surname([]) == ""


def test_canonical_key_precedence():
    record = PaperRecord(
        paper_id=make_paper_id("x"),
        title="T",
        doi="10.1000/ABC",
        arxiv_id="2601.04377",
        s2_paper_id="abc",
        provider="test",
        retrieved_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
    )
    assert canonical_key(record) == "doi:10.1000/abc"
    record = record.model_copy(update={"doi": None})
    assert canonical_key(record) == "arxiv:2601.04377"
    record = record.model_copy(update={"arxiv_id": None})
    assert canonical_key(record) == "s2:abc"
    record = record.model_copy(update={"s2_paper_id": None})
    assert canonical_key(record) == "t:t||"


def test_to_paper_record_full_and_missing_fields():
    raw = {
        "paperId": "s2-1",
        "title": "A Paper",
        "abstract": "  Abstract\ntext  ",
        "year": 2026,
        "venue": "Conf",
        "authors": [{"name": "Ada Lovelace"}],
        "externalIds": {"DOI": "10.1000/ABC", "ArXiv": "2601.04377v2"},
        "openAccessPdf": {"url": "https://example.test/p.pdf"},
        "citationCount": 7,
        "url": "https://s2.test/paper",
        "publicationDate": "2026-01-07",
    }
    record = to_paper_record("semantic_scholar", raw)
    assert record.title == "A Paper"
    assert record.abstract == "Abstract text"
    assert record.year == 2026
    assert record.doi == "10.1000/abc"
    assert record.arxiv_id == "2601.04377"
    assert record.s2_paper_id == "s2-1"
    assert record.pdf_url == "https://example.test/p.pdf"
    assert record.citation_count == 7
    assert record.publication_date == date(2026, 1, 7)
    assert record.provider == "semantic_scholar"

    sparse = to_paper_record(
        "semantic_scholar",
        {"paperId": "s2-2", "title": "Sparse", "externalIds": None, "openAccessPdf": None},
    )
    assert sparse.doi is None
    assert sparse.arxiv_id is None
    assert sparse.pdf_url is None
    assert sparse.abstract is None
    assert sparse.year is None


def test_to_paper_record_is_deterministic():
    raw = {"paperId": "s2-1", "title": "A Paper", "externalIds": {"DOI": "10.1000/ABC"}}
    first = to_paper_record("semantic_scholar", raw)
    second = to_paper_record("semantic_scholar", raw)
    assert first.paper_id == second.paper_id == make_paper_id("doi:10.1000/abc")


def test_to_paper_record_rejects_non_mapping():
    with pytest.raises(ValueError):
        to_paper_record("semantic_scholar", [])  # type: ignore[arg-type]
