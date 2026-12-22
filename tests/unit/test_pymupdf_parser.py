"""Tests for the PyMuPDF structured parser (M2-021)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import fitz
import pytest

from csmc07.parsing import PyMuPdfParser
from csmc07.parsing.pymupdf_parser import (
    _Line,
    _Page,
    _extract_page,
    _heading_continuation,
    _is_heading,
    _line_is_bold,
    _median_body_size,
    _merge_heading_number_tokens,
    _parse_references,
    _remove_repeated_headers_footers,
)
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
    assert synthetic.metadata.provider == "parsed"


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
    # Contract: Paragraph.citation_markers holds resolved Reference.ref_id tokens.
    assert markers == ["b0", "b1"]
    assert all(m in {r.ref_id for r in synthetic.references} for m in markers)
    contexts = [c for p in intro.paragraphs for c in p.citation_contexts]
    assert any(
        c.marker == "[1]" and c.ref_id == "b0" and "abstractive summarization" in c.sentence
        for c in contexts
    )
    assert any(
        c.marker == "[2]" and c.ref_id == "b1" and "reproducible evaluation script" in c.sentence
        for c in contexts
    )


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


def _line(
    text: str,
    *,
    x0: float = 50.0,
    y0: float = 100.0,
    x1: float = 500.0,
    y1: float = 111.0,
    size: float = 11.0,
    bold: bool = True,
    page: int = 1,
    block_no: int = 0,
) -> _Line:
    return _Line(
        page=page, block_no=block_no, x0=x0, y0=y0, x1=x1, y1=y1,
        size=size, bold=bold, text=text,
    )


def test_unresolved_markers_excluded_from_citation_markers(tmp_path):
    p = tmp_path / "unresolved.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "Resolved and Unresolved Citation Markers", fontsize=19, fontname="hebo")
    page.insert_text((50, 110), "1 Introduction", fontsize=13, fontname="hebo")
    page.insert_textbox(
        fitz.Rect(50, 130, 550, 220),
        "We cite [1], [7] and (Doe et al., 2020) in this paragraph.",
        fontsize=11, fontname="helv",
    )
    page.insert_text((50, 260), "References", fontsize=13, fontname="hebo")
    page.insert_text((50, 290), "[1] A. Author. A Study of Things. 2017.", fontsize=10, fontname="helv")
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert parsed.parser.status == "ok"
    intro = next(s for s in parsed.sections if s.heading_norm == "introduction")
    para = intro.paragraphs[0]
    assert para.citation_markers == ["b0"]
    by_marker = {(c.marker, c.ref_id) for c in para.citation_contexts}
    assert ("[1]", "b0") in by_marker
    assert ("[7]", None) in by_marker
    assert ("(Doe et al., 2020)", None) in by_marker


def test_title_authors_abstract_and_provider_from_front_matter(tmp_path):
    p = tmp_path / "front_matter.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "A Wrapped Title on the", fontsize=20, fontname="hebo")
    page.insert_text((50, 84), "Second Line About Gaps", fontsize=17, fontname="hebo")
    page.insert_text((50, 130), "Ada Lovelace1, Alan Turing2,*", fontsize=11, fontname="helv")
    page.insert_text((50, 146), "1 Analytical Engine Lab, London, UK", fontsize=10, fontname="helv")
    page.insert_text((50, 176), "Abstract", fontsize=12, fontname="hebo")
    page.insert_textbox(
        fitz.Rect(50, 190, 550, 260),
        "We study synthetic gaps in research summaries and present a reproducible evaluation.",
        fontsize=11, fontname="helv",
    )
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert parsed.parser.status == "ok"
    assert parsed.metadata.title == "A Wrapped Title on the Second Line About Gaps"
    assert [a.name for a in parsed.metadata.authors] == ["Ada Lovelace", "Alan Turing"]
    assert parsed.metadata.abstract and "synthetic gaps" in parsed.metadata.abstract
    assert parsed.metadata.provider == "parsed"


def test_heading_number_token_merge_order_independent():
    token = _line("6.4", x0=70.9, x1=84.5, y0=644.3, y1=655.2, size=10.9)
    title = _line("Model and Input Variability", x0=95.4, x1=226.9, y0=644.0, y1=655.0, size=10.9)
    for lines in ([token, title], [title, token]):
        merged = _merge_heading_number_tokens(lines)
        assert len(merged) == 1
        assert merged[0].text == "6.4 Model and Input Variability"
        assert merged[0].x0 == pytest.approx(70.9)
    # A numbered subheading on the next baseline must not merge.
    nxt = _line("C.1.1 Hallucination", x0=95.4, x1=250.0, y0=657.8, y1=668.8, size=10.9)
    merged = _merge_heading_number_tokens([token, title, nxt])
    assert [m.text for m in merged] == ["6.4 Model and Input Variability", "C.1.1 Hallucination"]


def test_heading_continuation_rules():
    prev_c11 = _line("C.1 Failure Case Study", x0=70.9, x1=186.5, y0=410.2, y1=421.1, size=10.9)
    sibling = _line("C.1.1 Hallucination Failure Case from", x0=70.9, x1=256.6,
                    y0=428.4, y1=439.3, size=10.9)
    assert not _heading_continuation(
        prev_c11, "C.1 Failure Case Study", sibling, 11.0, None, None
    )
    prev_wrap = _line("4.5 Benchmarking Retrieval Methods for", x0=70.9, x1=260.0,
                      y0=410.2, y1=421.1, size=11.0)
    cont = _line("Scientific Summarization", x0=70.9, x1=220.0, y0=424.0, y1=435.0, size=11.0)
    assert _heading_continuation(
        prev_wrap, "4.5 Benchmarking Retrieval Methods for", cont, 11.0, None, None
    )
    prev_hang = _line("4.6 Dataset Construction", x0=70.9, x1=220.0, y0=410.2, y1=421.1, size=11.0)
    lower_cont = _line("and evaluation protocol", x0=85.0, x1=220.0, y0=424.0, y1=435.0, size=11.0)
    assert _heading_continuation(
        prev_hang, "4.6 Dataset Construction", lower_cont, 11.0, None, None
    )
    prev_rank = _line("4.2 Section Ranking", x0=70.9, x1=200.0, y0=410.2, y1=421.1, size=11.0)
    same_margin = _line("Reasoning-Based Ranking", x0=70.9, x1=200.0,
                        y0=424.0, y1=435.0, size=11.0)
    assert not _heading_continuation(
        prev_rank, "4.2 Section Ranking", same_margin, 11.0, None, None
    )


def test_is_heading_rejects_fragments_and_table_labels():
    not_headings = [
        _line("LLMs evaluated using RAG with abstracts and RAG with full", x1=520),
        _line("A virus (x-axis) using zero-shot prompting. The gray bars", x1=520),
        _line("Each sub-plot corresponds to a comparison of the methods", x1=520),
        _line("X Sim(si, sj)", x1=180),
        _line("A \u00b7 B", x1=120),
        _line("PB2 PB1 NP M1", x1=150),
        _line("2 This is a body sentence with lowercase words", bold=False, x1=480),
    ]
    for ln in not_headings:
        assert not _is_heading(ln, 11.0), ln.text
    assert not _is_heading(
        _line("Method", x1=120), 11.0, table_boxes=[(40, 90, 400, 120)]
    )
    assert not _is_heading(_line("Keywords"), 11.0)
    assert not _is_heading(_line("CCS Concepts"), 11.0)
    assert _is_heading(_line("Study on Confidence Level"), 11.0)
    assert _is_heading(_line("6.4 Robustness of IntrAgent to Mapping", size=12.0), 11.0)
    assert _is_heading(
        _line("PEGASUS: Pre-training with Extracted Gap-sentences", size=12.0), 11.0
    )


def test_is_heading_keeps_structured_headings_in_table_and_figure_regions():
    heading = _line("6.4 Model and Input Variability", x0=50.0, x1=300.0, size=10.9)
    boxes = [(40.0, 90.0, 320.0, 120.0)]
    assert _is_heading(heading, 11.0, table_boxes=boxes)
    assert _is_heading(heading, 11.0, figure_boxes=boxes)


def test_extract_page_filters_rotated_text_and_requires_all_bold_spans(tmp_path):
    p = tmp_path / "spans.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 80), "Bold Heading Line", fontsize=14, fontname="hebo")
    page.insert_text((50, 110), "Plain Heading Line", fontsize=14, fontname="helv")
    page.insert_text((50, 140), "Mixed line has bold", fontsize=11, fontname="helv")
    page.insert_text((165, 140), "word", fontsize=11, fontname="hebo")
    page.insert_text((570, 300), "arXiv:2501.00001v1 [cs.CL] 1 Jan 2025",
                     fontsize=8, fontname="helv", rotate=90)
    extracted = _extract_page(page, 1)
    doc.close()
    texts = [ln.text for ln in extracted.lines]
    assert not any("arXiv" in t or "2501.00001" in t for t in texts)
    assert any(ln.text == "Bold Heading Line" and ln.bold for ln in extracted.lines)
    assert any(ln.text == "Plain Heading Line" and not ln.bold for ln in extracted.lines)
    mixed = [ln for ln in extracted.lines if "Mixed line has bold" in ln.text]
    assert mixed and all(not ln.bold for ln in mixed)


def test_line_is_bold_ignores_script_glyphs_but_not_emphasized_words():
    bold_with_subscript = [
        {"text": "R", "font": "NimbusRomNo9L-Medi", "flags": 20, "size": 10.9},
        {"text": "2", "font": "CMR8", "flags": 5, "size": 7.9},
        {"text": "AG", "font": "NimbusRomNo9L-Medi", "flags": 20, "size": 10.9},
    ]
    assert _line_is_bold(bold_with_subscript)
    emphasized_word = [
        {"text": "body ", "font": "NimbusRomNo9L-Regu", "flags": 4, "size": 11.0},
        {"text": "word", "font": "NimbusRomNo9L-Medi", "flags": 20, "size": 11.0},
    ]
    assert not _line_is_bold(emphasized_word)
    assert not _line_is_bold(
        [{"text": "plain", "font": "NimbusRomNo9L-Regu", "flags": 4, "size": 11.0}]
    )


def test_multicolumn_author_blocks_are_metadata_not_sections(tmp_path):
    p = tmp_path / "authors_two_columns.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((120, 60), "A Study of Side-by-Side Author Blocks",
                     fontsize=18, fontname="hebo")
    # Left column author block
    page.insert_text((90, 110), "Ada Lovelace", fontsize=12, fontname="hebo")
    page.insert_text((90, 126), "Analytical Engine Lab", fontsize=10, fontname="helv")
    page.insert_text((90, 140), "London, UK", fontsize=10, fontname="helv")
    page.insert_text((90, 154), "ada.lovelace@example.org", fontsize=10, fontname="helv")
    # Right column author block at the same vertical band
    page.insert_text((360, 110), "Alan Turing", fontsize=12, fontname="hebo")
    page.insert_text((360, 126), "Computing Research Group", fontsize=10, fontname="helv")
    page.insert_text((360, 140), "Manchester, UK", fontsize=10, fontname="helv")
    page.insert_text((360, 154), "alan.turing@example.org", fontsize=10, fontname="helv")
    # Content starts below the author blocks
    page.insert_text((50, 210), "Abstract", fontsize=12, fontname="hebo")
    page.insert_textbox(
        fitz.Rect(50, 225, 280, 330),
        "We study how author metadata is separated from section headings in papers.",
        fontsize=11, fontname="helv",
    )
    page.insert_text((50, 370), "1 Introduction", fontsize=13, fontname="hebo")
    page.insert_textbox(
        fitz.Rect(50, 385, 280, 470),
        "Introductory body text with enough characters to set the median size.",
        fontsize=11, fontname="helv",
    )
    page.insert_text((320, 210), "Body text in the right column begins below the authors.",
                     fontsize=11, fontname="helv")
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert parsed.parser.status == "ok"
    assert [a.name for a in parsed.metadata.authors] == ["Ada Lovelace", "Alan Turing"]
    headings = [s.heading for s in parsed.sections]
    assert "Alan Turing" not in headings
    assert headings[0] == "Abstract"
    assert "1 Introduction" in headings
    assert not any("example.org" in para.text for s in parsed.sections for para in s.paragraphs)


def test_median_body_size_char_weighted_modal():
    body = _line("x" * 120, size=11.0, bold=False)
    small = [
        _line("y" * 12, size=8.0, bold=False, y0=200.0 + i * 10, y1=210.0 + i * 10)
        for i in range(6)
    ]
    pages = [_Page(number=1, width=595.0, height=842.0, lines=[body, *small])]
    assert _median_body_size(pages) == 11.0


def test_reference_block_terminates_at_appendix_heading(tmp_path):
    p = tmp_path / "references_then_appendix.pdf"
    doc = fitz.open()
    page1 = doc.new_page(width=595, height=842)
    page1.insert_text((50, 60), "A Study of Reference Boundaries", fontsize=19, fontname="hebo")
    page1.insert_text((50, 120), "1 Introduction", fontsize=13, fontname="hebo")
    page1.insert_textbox(
        fitz.Rect(50, 140, 550, 220),
        "We cite a prior study [1] to motivate this work.",
        fontsize=11, fontname="helv",
    )
    page2 = doc.new_page(width=595, height=842)
    page2.insert_text((50, 60), "References", fontsize=13, fontname="hebo")
    page2.insert_text((50, 90), "[1] A. Author. A Reference Paper. 2017.",
                      fontsize=10, fontname="helv")
    page2.insert_text((50, 106), "[2] B. Writer. Another Reference Work. 2019.",
                      fontsize=10, fontname="helv")
    page2.insert_text((50, 150), "A Appendix Details", fontsize=13, fontname="hebo")
    page2.insert_textbox(
        fitz.Rect(50, 170, 550, 240),
        "Appendix body text describing extra experiments in detail.",
        fontsize=11, fontname="helv",
    )
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert parsed.parser.status == "ok"
    assert [r.ref_id for r in parsed.references] == ["b0", "b1"]
    assert "A Reference Paper" in parsed.references[0].raw
    assert "A Reference Paper" not in parsed.full_text
    assert any(s.heading == "A Appendix Details" for s in parsed.sections)
    assert "extra experiments" in parsed.full_text


def test_reference_segmentation_author_year_geometry():
    lines = [
        _line("Smith, J., and Doe, A. First Study Title. In Proc. of Tests, 2020.",
              x0=70.0, y0=90.0, y1=101.0, size=9.0, bold=False),
        _line("continuation of the first entry.", x0=88.0, y0=102.0, y1=113.0,
              size=9.0, bold=False),
        _line("Brown, B. Second Study Title. Journal of Tests, 2021.",
              x0=70.0, y0=116.0, y1=127.0, size=9.0, bold=False),
        _line("Clark, C. Third Study Title. Proceedings, 2022.",
              x0=320.0, y0=90.0, y1=101.0, size=9.0, bold=False),
    ]
    refs = _parse_references(lines)
    assert [r.ref_id for r in refs] == ["b0", "b1", "b2"]
    assert "First Study Title" in refs[0].raw
    assert "continuation of the first entry" in refs[0].raw
    assert "Second Study Title" in refs[1].raw
    assert "Third Study Title" in refs[2].raw
    assert [r.year for r in refs] == [2020, 2021, 2022]


def test_reference_segmentation_numbered_flush_left_with_page_break():
    lines = [
        _line("1. Amershi, S., Weld, D. First Study. In Proc., 2019.",
              x0=70.0, y0=120.0, y1=131.0, size=9.0, bold=False, page=1),
        _line("J., Iqbal, S. continuation of the first entry.",
              x0=88.0, y0=132.0, y1=143.0, size=9.0, bold=False, page=1),
        _line("2. Bansal, G., Nushi, B. Second Study. Journal, 2020.",
              x0=70.0, y0=146.0, y1=157.0, size=9.0, bold=False, page=1),
        # Page break: the next entry is flush-left and must still start a new entry.
        _line("3. Barnett, S., Kurniawan, S. Third Study. Proceedings, 2021.",
              x0=70.0, y0=120.0, y1=131.0, size=9.0, bold=False, page=2),
        _line("4. Bommasani, R. Fourth Study. arXiv, 2022.",
              x0=70.0, y0=134.0, y1=145.0, size=9.0, bold=False, page=2),
    ]
    refs = _parse_references(lines)
    assert [r.ref_id for r in refs] == ["b0", "b1", "b2", "b3"]
    assert "First Study" in refs[0].raw and "continuation" in refs[0].raw
    assert "Second Study" in refs[1].raw
    assert "Third Study" in refs[2].raw
    assert "Fourth Study" in refs[3].raw
    assert [r.year for r in refs] == [2019, 2020, 2021, 2022]


def test_repeated_header_removal_keeps_heading_sized_section_title():
    body_lines = [
        _line("Body text line that establishes the median size.", x0=50.0,
              y0=200.0 + i * 14.0, y1=211.0 + i * 14.0, size=10.0, bold=False)
        for i in range(6)
    ]
    pages = [
        _Page(number=1, width=595.0, height=842.0, lines=list(body_lines)),
        _Page(
            number=2,
            width=595.0,
            height=842.0,
            lines=[
                # Genuine section heading in the top band, larger than body.
                _line("References", x0=50.0, y0=60.0, y1=73.0, size=13.0,
                      bold=True, page=2),
                *body_lines,
            ],
        ),
        _Page(
            number=3,
            width=595.0,
            height=842.0,
            lines=[
                # Table column header repeating the word at body/smaller size.
                _line("References", x0=50.0, y0=60.0, y1=69.0, size=9.0,
                      bold=True, page=3),
                *body_lines,
            ],
        ),
        _Page(
            number=4,
            width=595.0,
            height=842.0,
            lines=[
                _line("References", x0=50.0, y0=60.0, y1=69.0, size=9.0,
                      bold=True, page=4),
                *body_lines,
            ],
        ),
    ]
    _remove_repeated_headers_footers(pages)
    assert any(ln.text == "References" for ln in pages[1].lines)
    assert all(ln.text != "References" for ln in pages[2].lines)
    assert all(ln.text != "References" for ln in pages[3].lines)


def test_reference_block_skips_repeated_top_margin_header(tmp_path):
    p = tmp_path / "references_with_running_header.pdf"
    doc = fitz.open()
    page1 = doc.new_page(width=595, height=842)
    page1.insert_text((50, 60), "A Study of Running Headers", fontsize=19, fontname="hebo")
    page1.insert_text((50, 120), "1 Introduction", fontsize=13, fontname="hebo")
    page1.insert_textbox(
        fitz.Rect(50, 140, 550, 200),
        "We cite a prior study [1] to motivate this work.",
        fontsize=11, fontname="helv",
    )
    for page_no, refs in ((2, (1, 2)), (3, (3, 4))):
        page = doc.new_page(width=595, height=842)
        page.insert_text((50, 70), "Journal of Tests", fontsize=9, fontname="helv")
        if page_no == 2:
            page.insert_text((50, 100), "References", fontsize=13, fontname="hebo")
        for i, ref_no in enumerate(refs):
            page.insert_text(
                (50, 130 + i * 16),
                f"{ref_no}. Author, A. Reference Number {ref_no}. 20{18 + ref_no}.",
                fontsize=10, fontname="helv",
            )
    doc.save(p)
    doc.close()
    parsed = PyMuPdfParser().parse(str(p), PID)
    assert parsed.parser.status == "ok"
    assert [r.ref_id for r in parsed.references] == ["b0", "b1", "b2", "b3"]
    assert all("Journal of Tests" not in (r.raw or "") for r in parsed.references)
    assert "Journal of Tests" not in parsed.full_text
