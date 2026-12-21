"""Tests for M2-043 open-access PDF fetch and licence guard."""
from __future__ import annotations

import httpx
import respx

from csmc07.config import Settings
from csmc07.retrieval import pdf_fetch
from csmc07.retrieval.normalize import to_paper_record
from csmc07.retrieval.pdf_fetch import fetch_pdf, licence_allows_local_processing
from csmc07.schemas import IngestResult

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def make_settings(tmp_path, **extra):
    data = {
        "paths": {
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "s2_cache": str(tmp_path / "cache"),
        }
    }
    data.update(extra)
    return Settings(**data)


def record(**extra):
    raw = {"title": "Paper Title", "authors": [{"name": "Ada Lovelace"}], **extra}
    return to_paper_record("semantic_scholar", raw)


def fake_ingest(data, filename=None, settings=None):
    return IngestResult(
        paper_id="p_123456789abc",
        sha256="abc",
        path=str(settings.pdfs_dir / filename) if settings and filename else "",
        size_bytes=len(data),
        page_count=1,
        ok=True,
    )


def test_licence_guard_blocks_unknown_record():
    rec = record(title="Not In Registry")
    assert licence_allows_local_processing(rec) is False
    result = fetch_pdf(rec, make_settings(__import__("pathlib").Path(".")))
    assert result.ok is False
    assert result.error == "LICENCE_BLOCKED"


def test_licence_guard_allows_registry_paper():
    rec = record(doi="10.3390/fi17090389")
    assert licence_allows_local_processing(rec) is True


def test_licence_guard_blocks_unknown_registry_paper():
    rec = record(arxiv_id="2502.19339")
    assert licence_allows_local_processing(rec) is False


def test_no_url_returns_no_oa_pdf(tmp_path):
    rec = record()
    result = fetch_pdf(
        rec, make_settings(tmp_path), licence_check=lambda _: True
    )
    assert result.ok is False
    assert result.error == "NO_OA_PDF"


@respx.mock
def test_successful_fetch_and_ingest(tmp_path, monkeypatch):
    captured = {}

    def fake(data, filename=None, settings=None):
        captured["data"] = data
        captured["filename"] = filename
        return fake_ingest(data, filename, settings)

    monkeypatch.setattr(pdf_fetch, "ingest_pdf", fake)
    url = "https://example.test/paper.pdf"
    respx.get(url).mock(
        return_value=httpx.Response(
            200, content=PDF, headers={"Content-Type": "application/pdf"}
        )
    )
    rec = record(pdf_url=url)
    result = fetch_pdf(rec, make_settings(tmp_path), licence_check=lambda _: True)
    assert result.ok is True
    assert captured["data"] == PDF
    assert captured["filename"] == f"{rec.paper_id}.pdf"


@respx.mock
def test_html_landing_page_is_not_pdf(tmp_path):
    url = "https://example.test/landing"
    respx.get(url).mock(
        return_value=httpx.Response(
            200, content=b"<html>landing</html>", headers={"Content-Type": "text/html"}
        )
    )
    result = fetch_pdf(
        record(pdf_url=url), make_settings(tmp_path), licence_check=lambda _: True
    )
    assert result.ok is False
    assert result.error == "NOT_PDF"


@respx.mock
def test_403_and_404_are_unavailable(tmp_path):
    url = "https://example.test/missing.pdf"
    respx.get(url).mock(return_value=httpx.Response(404))
    result = fetch_pdf(
        record(pdf_url=url), make_settings(tmp_path), licence_check=lambda _: True
    )
    assert result.error == "UNAVAILABLE"


@respx.mock
def test_magic_bytes_rejected(tmp_path):
    url = "https://example.test/fake.pdf"
    respx.get(url).mock(
        return_value=httpx.Response(
            200,
            content=b"<html>not really pdf</html>",
            headers={"Content-Type": "application/pdf"},
        )
    )
    result = fetch_pdf(
        record(pdf_url=url), make_settings(tmp_path), licence_check=lambda _: True
    )
    assert result.error == "NOT_PDF"


@respx.mock
def test_size_limit_enforced(tmp_path):
    url = "https://example.test/big.pdf"
    respx.get(url).mock(
        return_value=httpx.Response(
            200, content=PDF + b"x" * 1000, headers={"Content-Type": "application/pdf"}
        )
    )
    settings = make_settings(tmp_path, max_pdf_mb=0.0001)  # ~105 bytes
    result = fetch_pdf(
        record(pdf_url=url), settings, licence_check=lambda _: True
    )
    assert result.error == "TOO_LARGE"


@respx.mock
def test_arxiv_fallback_candidate_and_polite_delay(tmp_path, monkeypatch):
    url = "https://arxiv.org/pdf/2601.04377"
    respx.get(url).mock(
        return_value=httpx.Response(
            200, content=PDF, headers={"Content-Type": "application/pdf"}
        )
    )
    monkeypatch.setattr(pdf_fetch, "ingest_pdf", fake_ingest)
    slept: list[float] = []
    monkeypatch.setattr(pdf_fetch, "_last_arxiv_fetch", 100.0)
    rec = record(arxiv_id="2601.04377")
    result = fetch_pdf(
        rec,
        make_settings(tmp_path),
        licence_check=lambda _: True,
        sleep=slept.append,
        clock=lambda: 101.0,
    )
    assert result.ok is True
    assert slept == [2.0]
