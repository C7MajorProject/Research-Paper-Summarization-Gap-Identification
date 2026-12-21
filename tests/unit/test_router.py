"""Tests for the parser router with quality gate, fallback and cache (M2-024)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import fitz
import pytest

from csmc07.config import Settings
from csmc07.parsing.base import GrobidUnavailable, TeiParseError
from csmc07.parsing.pymupdf_parser import PyMuPdfParser
from csmc07.parsing.router import ParserRouter
from csmc07.schemas import (
    PaperRecord,
    Paragraph,
    ParsedPaper,
    ParserInfo,
    Section,
    utcnow,
)

ROOT = Path(__file__).resolve().parents[2]
PID = "p_0123456789ab"


def _settings(tmp_path) -> Settings:
    return Settings(
        paths={
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "cache": str(tmp_path / "data" / "cache"),
            "parsed_cache": str(tmp_path / "data" / "cache" / "parsed"),
            "tei_cache": str(tmp_path / "data" / "cache" / "tei"),
            "results": str(tmp_path / "results"),
        }
    )


def _parsed(parser: str, title: str = "A Title", n_sections: int = 3, text: str = "x" * 3500,
            version: str = "1.0", status: str = "ok") -> ParsedPaper:
    sections = []
    for i in range(n_sections):
        sections.append(Section(
            section_id=f"s{i + 1}", heading=f"Section {i + 1}", heading_norm="method",
            page_start=1, page_end=1,
            paragraphs=[Paragraph(para_id=f"s{i + 1}.p0", page=1, text=text)],
        ))
    return ParsedPaper(
        paper_id=PID,
        metadata=PaperRecord(paper_id=PID, title=title, provider="parsed", retrieved_at=utcnow()),
        sections=sections, full_text=text,
        parser=ParserInfo(name=parser, version=version, status=status),
    )


class FakeParser:
    def __init__(self, name, version="1.0", result=None, exc=None):
        self.name = name
        self.version = version
        self.result = result
        self.exc = exc
        self.calls = 0

    def parse(self, pdf_path, paper_id):
        self.calls += 1
        if self.exc is not None:
            raise self.exc
        return self.result


@pytest.fixture
def pdf(tmp_path) -> Path:
    p = tmp_path / "paper.pdf"
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "hello")
    doc.save(p)
    doc.close()
    return p


def test_grobid_ok_is_used_without_fallback(tmp_path, pdf):
    g = FakeParser("grobid", result=_parsed("grobid"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.name == "grobid" and out.parser.status == "ok"
    assert g.calls == 1 and p.calls == 0


def test_grobid_down_falls_back_to_pymupdf(tmp_path, pdf):
    g = FakeParser("grobid", exc=GrobidUnavailable("connection refused"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.name == "pymupdf"
    assert out.parser.status == "fallback"
    assert out.parser.fallback_from == "grobid"
    assert any("connection refused" in e for e in out.parser.errors)


def test_grobid_tei_parse_error_falls_back(tmp_path, pdf):
    g = FakeParser("grobid", exc=TeiParseError("bad xml"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.status == "fallback"
    assert any("bad xml" in e for e in out.parser.errors)


def test_grobid_poor_quality_falls_back(tmp_path, pdf):
    g = FakeParser("grobid", result=_parsed("grobid", n_sections=1))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.name == "pymupdf" and out.parser.status == "fallback"
    assert "quality_gate_failed" in out.parser.errors
    assert g.calls == 1 and p.calls == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"title": ""},
        {"n_sections": 2},
        {"text": "too short"},
    ],
)
def test_quality_gate_thresholds(tmp_path, pdf, kwargs):
    g = FakeParser("grobid", result=_parsed("grobid", **kwargs))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.name == "pymupdf"
    assert "quality_gate_failed" in out.parser.errors


def test_forced_grobid_no_fallback_and_failed_object(tmp_path, pdf):
    g = FakeParser("grobid", exc=GrobidUnavailable("down"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID, prefer="grobid")
    assert out.parser.status == "failed" and out.parser.name == "grobid"
    assert p.calls == 0
    assert any("down" in e for e in out.parser.errors)


def test_forced_pymupdf_only(tmp_path, pdf):
    g = FakeParser("grobid", result=_parsed("grobid"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID, prefer="pymupdf")
    assert out.parser.name == "pymupdf" and out.parser.status == "ok"
    assert g.calls == 0 and p.calls == 1


def test_both_fail_returns_failed_object_not_exception(tmp_path, pdf):
    g = FakeParser("grobid", exc=GrobidUnavailable("down"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf", status="failed"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.status == "failed"
    assert out.parser.fallback_from is None
    assert any("down" in e for e in out.parser.errors)


def test_unexpected_grobid_exception_falls_back(tmp_path, pdf):
    g = FakeParser("grobid", exc=RuntimeError("boom"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    out = router.parse(str(pdf), PID)
    assert out.parser.status == "fallback"
    assert any("GROBID_CRASH" in e for e in out.parser.errors)


def test_cache_hit_skips_parsers_and_force_bypasses(tmp_path, pdf):
    g = FakeParser("grobid", exc=GrobidUnavailable("down"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    r1 = router.parse(str(pdf), PID)
    assert r1.parser.status == "fallback" and p.calls == 1
    r2 = router.parse(str(pdf), PID)
    assert p.calls == 1, "second call must hit cache"
    assert r2.sections == r1.sections and r2.full_text == r1.full_text
    assert r2.parser.status == "fallback"
    cache_file = router.cache_dir / f"{PID}.pymupdf.json"
    assert cache_file.exists()
    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    assert payload["parser_version"] == "1.0" and len(payload["sha256"]) == 64
    router.parse(str(pdf), PID, force=True)
    assert p.calls == 2


def test_cache_invalidated_when_pdf_content_changes(tmp_path, pdf):
    g = FakeParser("grobid", exc=GrobidUnavailable("down"))
    p = FakeParser("pymupdf", result=_parsed("pymupdf"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    router.parse(str(pdf), PID)
    assert p.calls == 1
    # rewrite same path with different bytes
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "different content")
    doc.save(str(pdf))
    doc.close()
    router.parse(str(pdf), PID)
    assert p.calls == 2


def test_version_change_invalidates_cache(tmp_path, pdf):
    g = FakeParser("grobid", exc=GrobidUnavailable("down"))
    p = FakeParser("pymupdf", version="1.0", result=_parsed("pymupdf", version="1.0"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": p}, settings=_settings(tmp_path))
    router.parse(str(pdf), PID)
    p.version = "2.0"
    p.result = _parsed("pymupdf", version="2.0")
    router.parse(str(pdf), PID)
    assert p.calls == 2


def test_unknown_prefer_and_missing_pdf(tmp_path):
    router = ParserRouter(parsers={}, settings=_settings(tmp_path))
    out = router.parse("x.pdf", PID, prefer="magic")
    assert out.parser.status == "failed" and "UNKNOWN_PREFER" in out.parser.errors[0]
    out2 = router.parse(str(tmp_path / "missing.pdf"), PID)
    assert out2.parser.status == "failed"
    assert any("PDF_NOT_READABLE" in e for e in out2.parser.errors)


def test_router_with_real_pymupdf_fallback_and_scanned(tmp_path):
    out_dir = tmp_path / "gen"
    out_dir.mkdir()
    gen_path = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"
    spec = importlib.util.spec_from_file_location("make_test_pdfs_router", gen_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.make_synthetic(out_dir)
    mod.make_blank(out_dir)

    g = FakeParser("grobid", exc=GrobidUnavailable("down"))
    router = ParserRouter(parsers={"grobid": g, "pymupdf": PyMuPdfParser()},
                          settings=_settings(tmp_path))
    ok = router.parse(str(out_dir / "synthetic_paper.pdf"), PID)
    assert ok.parser.status == "fallback"
    assert ok.metadata.title.startswith("A Synthetic Study")
    blank = router.parse(str(out_dir / "no_text.pdf"), "p_111111111111")
    assert blank.parser.status == "failed"
    assert "NO_TEXT_LAYER" in blank.parser.errors
    assert any("down" in e for e in blank.parser.errors)
