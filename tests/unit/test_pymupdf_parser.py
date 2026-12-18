"""Tests for the PyMuPDF structured parser (M2-021)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import fitz
import pytest

from csmc07.parsing import PyMuPdfParser
from csmc07.schemas import ParsedPaper

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"
PID = "p_0123456789ab"


def _gen_module():
    spec = importlib.util.spec_from_file_location("make_test_pdfs", GEN)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def pdfs(tmp_path_factory):
    out = tmp_path_factory.mktemp("pdfs")
    mod = _gen_module()
    mod.make_synthetic(out)
    mod.make_two_column(out)
    mod.make_blank(out)
    return {
        "synthetic": out / "synthetic_paper.pdf",
        "two_column": out / "two_column.pdf",
        "blank": out / "no_text.pdf",
    }


@pytest.fixture(scope="module")
def synthetic(pdfs):
    return PyMuPdfParser().parse(str(pdfs["synthetic"]), PID)


def test_parser_info_and_metadata(synthetic: ParsedPaper):
    assert synthetic.parser.name == "pymupdf"
    assert synthetic.parser.version and synthetic.parser.version != "unknown"
    assert synthetic.parser.status == "ok"
    assert synthetic.parser.errors == []
    assert synthetic.metadata.title == "A Synthetic Study of Gaps in Research Summarization"
    assert [a.name for a in synthetic.metadata.authors] == ["Ada Lovelace", "Alan Turing"]
    assert synthetic.metadata.abstract and synthetic.metadata.abstract.startswith("We present a synthetic paper")
    assert len(synthetic.metadata.abstract.split()) < 120


def test_sections_and_heading_norms(synthetic: ParsedPaper):
    assert len(synthetic.sections) >= 1
    norms = [s.heading_norm for s in synthetic.sections]
    assert "introduction" in norms
    assert "method" in norms
    assert "results" in norms
    assert "abstract" in norms
    ids = [s.section_id for s in synthetic.sections]
    assert len(ids) == len(set(ids))
    # heading section ids are s1, s2, ...; front may exist
    numbered = [i for i in ids if i != "front"]
    assert numbered == [f"s{i + 1}" for i in range(len(numbered))]


def test_full_text_excludes_references(synthetic: ParsedPaper):
    assert synthetic.full_text
    assert "References" not in synthetic.full_text
    assert "A Study of Transformers" not in synthetic.full_text
    assert "[1] A. Author" not in synthetic.full_text


def test_references_parsed(synthetic: ParsedPaper):
    assert len(synthetic.references) == 2
    assert synthetic.references[0].ref_id == "b0"
    assert synthetic.references[0].raw.startswith("[1] A. Author")
    assert synthetic.references[0].year == 2017
    assert synthetic.references[1].raw.startswith("[2] B. Writer")
    assert synthetic.references[1].year == 2019


def test_paragraphs_provenance_and_offsets(synthetic: ParsedPaper):
    total_pages = 2
    for sec in synthetic.sections:
        assert sec.page_start is not None and sec.page_end is not None
        for para in sec.paragraphs:
            assert para.para_id.startswith(sec.section_id + ".p")
            assert para.page is not None and 1 <= para.page <= total_pages
            assert para.coords, "PyMuPDF parser must fill coords from block bboxes"
            box = para.coords[0]
            assert box.page == para.page and box.w > 0 and box.h > 0
            assert para.char_start is not None and para.char_end is not None
            assert synthetic.full_text[para.char_start:para.char_end] == para.text
            if sec.page_start is not None and sec.page_end is not None:
                assert sec.page_start <= para.page <= sec.page_end


def test_citation_markers_and_contexts(synthetic: ParsedPaper):
    intro = next(s for s in synthetic.sections if s.heading_norm == "introduction")
    markers = [m for p in intro.paragraphs for m in p.citation_markers]
    assert "[1]" in markers and "[2]" in markers
    contexts = [c for p in intro.paragraphs for c in p.citation_contexts]
    assert any(c.marker == "[1]" and "abstractive summarization" in c.sentence for c in contexts)
    assert any(c.marker == "[2]" and "reproducible evaluation script" in c.sentence for c in contexts)


def test_two_column_reading_order(pdfs):
    parsed = PyMuPdfParser().parse(str(pdfs["two_column"]), PID)
    assert parsed.parser.status == "ok"
    assert parsed.sections
    intro = parsed.sections[0]
    assert intro.heading_norm == "introduction"
    assert len(intro.paragraphs) >= 2
    all_text = [p.text for p in intro.paragraphs]
    assert any("alpha text" in t for t in all_text)
    assert any("beta text" in t for t in all_text)
    alpha_idx = next(i for i, t in enumerate(all_text) if "alpha text" in t)
    beta_idx = next(i for i, t in enumerate(all_text) if "beta text" in t)
    assert alpha_idx < beta_idx, "left column must be read before right column"


def test_scanned_fixture_no_text_layer(pdfs):
    parsed = PyMuPdfParser().parse(str(pdfs["blank"]), PID)
    assert parsed.parser.status == "failed"
    assert "NO_TEXT_LAYER" in parsed.parser.errors
    assert parsed.sections == []
    assert parsed.full_text == ""
    assert parsed.references == []


def test_missing_file_does_not_raise(tmp_path):
    parsed = PyMuPdfParser().parse(str(tmp_path / "nope.pdf"), PID)
    assert parsed.parser.status == "failed"
    assert any(e.startswith("OPEN_FAILED") for e in parsed.parser.errors)


def test_corrupt_file_does_not_raise(tmp_path):
    p = tmp_path / "corrupt.pdf"
    p.write_bytes(b"%PDF-1.7\nthis is not really a pdf")
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert isinstance(parsed, ParsedPaper)
    assert parsed.parser.status in {"failed", "ok"}


def test_header_footer_removal(tmp_path):
    doc = fitz.open()
    for i in range(3):
        page = doc.new_page(width=595, height=842)
        page.insert_text((50, 30), "Journal of Synthetic Tests", fontsize=9)
        page.insert_text((50, 825), f"Page {i + 1}/3", fontsize=9)
        page.insert_text((50, 120), "1 Introduction", fontsize=13)
        page.insert_textbox(
            fitz.Rect(50, 140, 560, 300),
            f"Body paragraph on page {i + 1} with unique content number {i + 1}.",
            fontsize=11,
        )
    p = tmp_path / "header_footer.pdf"
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert parsed.parser.status == "ok"
    assert "Journal of Synthetic Tests" not in parsed.full_text
    assert "Page 1/3" not in parsed.full_text and "Page 2/3" not in parsed.full_text
    for i in range(1, 4):
        assert f"unique content number {i}" in parsed.full_text
    assert parsed.sections[0].heading_norm == "introduction"


def test_limitations_and_future_work_heading(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "A Title Big Enough", fontsize=18)
    page.insert_text((50, 120), "1 Introduction", fontsize=12)
    page.insert_text((50, 150), "We study a problem with some text.", fontsize=11)
    page.insert_text((50, 210), "5.2 Limitations and Future Work", fontsize=12)
    page.insert_text((50, 240), "We note that our study has limits.", fontsize=11)
    p = tmp_path / "limitations.pdf"
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    norms = [s.heading_norm for s in parsed.sections]
    assert "limitations" in norms
    assert parsed.metadata.title == "A Title Big Enough"
    assert any("limits" in para.text for s in parsed.sections if s.heading_norm == "limitations"
               for para in s.paragraphs)


def test_max_pages_option(pdfs):
    parsed = PyMuPdfParser(max_pages=1).parse(str(pdfs["synthetic"]), PID)
    assert parsed.parser.status == "ok"
    pages = {p.page for s in parsed.sections for p in s.paragraphs}
    assert pages == {1}


def test_citation_marker_extraction_variants():
    from csmc07.parsing.pymupdf_parser import _citation_markers

    markers = _citation_markers("See [1], [2-4], [7; 9] and (Smith et al., 2020) plus (Lee and Kim, 2019).")
    assert "[1]" in markers and "[2]" in markers and "[3]" in markers and "[4]" in markers
    assert "[7]" in markers and "[9]" in markers
    assert "(Smith et al., 2020)" in markers
    assert "(Lee and Kim, 2019)" in markers
