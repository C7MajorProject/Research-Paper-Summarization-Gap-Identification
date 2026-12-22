"""Tests for GROBID TEI → ParsedPaper converter and GrobidParser (M2-023)."""
from __future__ import annotations

from pathlib import Path

import pytest

from csmc07.parsing.base import TeiParseError
from csmc07.parsing.grobid_parser import GrobidParser
from csmc07.parsing.tei import parse_coords, tei_to_parsed
from csmc07.schemas import ParsedPaper

ROOT = Path(__file__).resolve().parents[2]
TEI_FIXTURE = ROOT / "tests" / "fixtures" / "tei" / "sample.tei.xml"
PID = "p_0123456789ab"


@pytest.fixture(scope="module")
def tei_xml() -> str:
    return TEI_FIXTURE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def parsed(tei_xml) -> ParsedPaper:
    return tei_to_parsed(tei_xml, PID, pdf_path="data/pdfs/x.pdf", parser_version="0.8.1")


def test_title_authors_abstract(parsed: ParsedPaper):
    assert parsed.metadata.title == "A Synthetic TEI Study of Gaps"
    assert [a.name for a in parsed.metadata.authors] == ["Ada Lovelace", "Alan Turing"]
    assert parsed.metadata.authors[0].affiliation == "Analytical Engine Lab"
    assert parsed.metadata.abstract and "synthetic paper for TEI converter tests" in parsed.metadata.abstract
    assert parsed.metadata.provider == "parsed"


def test_sections_nested_heading_paths(parsed: ParsedPaper):
    assert len(parsed.sections) >= 3
    headings = [s.heading for s in parsed.sections]
    assert "1 Introduction > 1.1 Background" in headings
    assert "1 Introduction > 1.2 Motivation" in headings
    assert "2 Method" in headings
    assert "3 Results" in headings
    norms = {s.heading_norm for s in parsed.sections}
    assert {"introduction", "method", "results", "limitations"} <= norms
    assert [s.section_id for s in parsed.sections] == [f"s{i + 1}" for i in range(len(parsed.sections))]


def test_paragraphs_coords_pages_offsets(parsed: ParsedPaper):
    for sec in parsed.sections:
        assert sec.page_start is not None and sec.page_end is not None
        for i, para in enumerate(sec.paragraphs):
            assert para.para_id == f"{sec.section_id}.p{i}"
            assert para.page in {1, 2}
            assert para.coords and para.coords[0].page == para.page
            assert para.char_start is not None and para.char_end is not None
            assert parsed.full_text[para.char_start:para.char_end] == para.text
            assert sec.page_start <= para.page <= sec.page_end


def test_pages_from_coords(parsed: ParsedPaper):
    intro = parsed.sections[0]
    assert intro.page_start == 1 and intro.page_end == 1
    method = next(s for s in parsed.sections if s.heading == "2 Method")
    assert method.page_start == 2 and method.page_end == 2


def test_citation_markers_link_to_references(parsed: ParsedPaper):
    ref_ids = {r.ref_id for r in parsed.references}
    markers = [m for s in parsed.sections for p in s.paragraphs for m in p.citation_markers]
    assert markers, "expected citation markers"
    resolved = [m for m in markers if m in ref_ids]
    ratio = len(resolved) / len(markers)
    assert ratio >= 0.70, f"marker→reference linkage only {ratio:.2%}"
    contexts = [c for s in parsed.sections for p in s.paragraphs for c in p.citation_contexts]
    assert any(c.ref_id == "b0" and "Recent work studies summarization" in c.sentence for c in contexts)
    assert any(c.ref_id == "b1" and "evaluation is limited" in c.sentence for c in contexts)


def test_references_fields(parsed: ParsedPaper):
    assert len(parsed.references) == 3
    b0 = next(r for r in parsed.references if r.ref_id == "b0")
    assert b0.title == "A Study of Transformers"
    assert b0.authors == ["A. Author"]
    assert b0.year == 2017
    assert b0.doi == "10.1000/abc123"
    assert b0.venue and "Synthetic Conf" in b0.venue
    assert b0.raw and "A Study of Transformers" in b0.raw
    b1 = next(r for r in parsed.references if r.ref_id == "b1")
    assert b1.year == 2019 and b1.doi is None


def test_full_text_excludes_references(parsed: ParsedPaper):
    assert "integration" not in parsed.full_text.lower()
    assert "Uncited Reference" not in parsed.full_text
    assert "1 Introduction > 1.1 Background" not in parsed.full_text
    assert "cross entropy" in parsed.full_text


def test_output_validates_as_parsed_paper(parsed: ParsedPaper):
    assert ParsedPaper.model_validate_json(parsed.model_dump_json()) == parsed
    assert parsed.parser.name == "grobid" and parsed.parser.version == "0.8.1"
    assert parsed.parser.status == "ok"


def test_malformed_xml_raises_tei_parse_error():
    with pytest.raises(TeiParseError):
        tei_to_parsed("<TEI><text><body>", PID)
    with pytest.raises(TeiParseError):
        tei_to_parsed("", PID)
    with pytest.raises(TeiParseError):
        tei_to_parsed("<notTEI/>", PID)


def test_missing_parts_tolerated():
    minimal = (
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
        '<div><p coords="1,1,2,3,4">Only text.</p></div></body></text></TEI>'
    )
    p = tei_to_parsed(minimal, PID)
    assert p.metadata.title == ""
    assert p.metadata.authors == [] and p.metadata.abstract is None
    assert len(p.sections) == 1
    assert p.sections[0].heading is None and p.sections[0].paragraphs[0].text == "Only text."
    assert p.references == []


def test_unresolved_marker_reduces_linkage():
    xml = (
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
        '<div><head>1 Introduction</head><p>A <ref type="bibr" target="#b0">[1]</ref> '
        'and <ref type="bibr" target="#missing">[9]</ref>.</p></div>'
        '</body><back><div><listBibl><biblStruct xml:id="b0"><analytic><title>T</title>'
        '</analytic></biblStruct></listBibl></div></back></text></TEI>'
    )
    p = tei_to_parsed(xml, PID)
    para = p.sections[0].paragraphs[0]
    # Contract: citation_markers only contain valid resolved Reference.ref_id tokens.
    assert para.citation_markers == ["b0"]
    assert len([m for m in para.citation_markers if m in {r.ref_id for r in p.references}]) == 1
    contexts = {(c.marker, c.ref_id) for c in para.citation_contexts}
    assert ("[1]", "b0") in contexts
    assert ("[9]", None) in contexts


def test_numeric_marker_fallback_resolves_and_preserves_contexts():
    xml = (
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
        '<div><head>1 Introduction</head><p>See [1] and [5].</p></div>'
        '</body><back><div><listBibl><biblStruct xml:id="b0"><analytic><title>T</title>'
        '</analytic></biblStruct></listBibl></div></back></text></TEI>'
    )
    p = tei_to_parsed(xml, PID)
    para = p.sections[0].paragraphs[0]
    assert para.citation_markers == ["b0"]
    contexts = {(c.marker, c.ref_id) for c in para.citation_contexts}
    assert ("[1]", "b0") in contexts
    assert ("[5]", None) in contexts


@pytest.mark.parametrize(
    ("coords", "expected"),
    [
        ("1,10,20,30,40", [(1, 10.0, 20.0, 30.0, 40.0)]),
        ("1,10,20,30,40;2,5,6,7,8", [(1, 10.0, 20.0, 30.0, 40.0), (2, 5.0, 6.0, 7.0, 8.0)]),
        ("garbage", []),
        (None, []),
        ("", []),
        ("0,1,2,3,4", []),
    ],
)
def test_parse_coords(coords, expected):
    boxes = parse_coords(coords)
    assert [(b.page, b.x, b.y, b.w, b.h) for b in boxes] == expected


def test_grobid_parser_uses_client(tei_xml):
    class FakeClient:
        def __init__(self):
            self.calls = []

        def version(self):
            return "0.8.1"

        def process_fulltext(self, pdf_path, paper_id=None):
            self.calls.append((str(pdf_path), paper_id))
            return tei_xml

    client = FakeClient()
    parser = GrobidParser(client=client)
    out = parser.parse("some.pdf", PID)
    assert client.calls == [("some.pdf", PID)]
    assert out.parser.name == "grobid" and out.parser.version == "0.8.1"
    assert out.parser.status == "ok"
    assert out.parser.duration_ms >= 0
    assert len(out.sections) >= 3
