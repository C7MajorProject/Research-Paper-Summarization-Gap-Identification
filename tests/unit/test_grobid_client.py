"""Mocked HTTP tests for GrobidClient (M2-022) using respx."""
from __future__ import annotations

import httpx
import pytest
import respx

from csmc07.config import Settings
from csmc07.parsing.base import GrobidUnavailable
from csmc07.parsing.grobid import GrobidClient

BASE = "http://grobid.test:8070"
TEI = "<TEI xmlns='http://www.tei-c.org/ns/1.0'><text><body/></text></TEI>"


def _settings(tmp_path, **kw) -> Settings:
    return Settings(
        grobid_url=BASE,
        grobid_timeout_s=5,
        paths={"data": str(tmp_path / "data"), "pdfs": str(tmp_path / "data" / "pdfs"),
               "cache": str(tmp_path / "data" / "cache"),
               "tei_cache": str(tmp_path / "data" / "cache" / "tei"),
               "results": str(tmp_path / "results")},
        **kw,
    )


@pytest.fixture
def pdf(tmp_path) -> str:
    p = tmp_path / "paper.pdf"
    p.write_bytes(b"%PDF-1.4 fake pdf bytes")
    return str(p)


@pytest.fixture
def client(tmp_path):
    return GrobidClient(settings=_settings(tmp_path), sleep_fn=lambda s: None)


@respx.mock
def test_is_alive_true_and_false(client):
    route = respx.get(f"{BASE}/api/isalive").mock(return_value=httpx.Response(200, text="true"))
    assert client.is_alive() is True
    route.mock(return_value=httpx.Response(200, text="false"))
    assert client.is_alive() is False
    route.mock(side_effect=httpx.ConnectError("refused"))
    assert client.is_alive() is False


@respx.mock
def test_version_ok_and_unavailable(client):
    respx.get(f"{BASE}/api/version").mock(return_value=httpx.Response(200, text="0.8.1"))
    assert client.version() == "0.8.1"
    respx.get(f"{BASE}/api/version").mock(return_value=httpx.Response(500, text="err"))
    with pytest.raises(GrobidUnavailable):
        client.version()


@respx.mock
def test_process_fulltext_200_returns_tei_and_persists_cache(client, pdf):
    route = respx.post(f"{BASE}/api/processFulltextDocument").mock(
        return_value=httpx.Response(200, text=TEI)
    )
    tei = client.process_fulltext(pdf, paper_id="p_0123456789ab")
    assert tei == TEI
    assert route.called
    request = route.calls[0].request
    url = request.url
    assert url.params.get("consolidateHeader") == "0"
    assert url.params.get("consolidateCitations") == "0"
    assert url.params.get("segmentSentences") == "1"
    coords = url.params.get_list("teiCoordinates")
    assert coords == ["head", "s", "biblStruct", "ref"]
    assert b"application/pdf" in request.content or b"filename=" in request.content
    cached = client.tei_cache_dir / "p_0123456789ab.tei.xml"
    assert cached.exists() and cached.read_text(encoding="utf-8") == TEI


@respx.mock
def test_204_no_content_raises(client, pdf):
    respx.post(f"{BASE}/api/processFulltextDocument").mock(return_value=httpx.Response(204))
    with pytest.raises(GrobidUnavailable, match="204"):
        client.process_fulltext(pdf)


@respx.mock
def test_503_retries_then_succeeds(client, pdf):
    calls = {"n": 0}

    def responder(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, headers={"Retry-After": "0"})
        return httpx.Response(200, text=TEI)

    respx.post(f"{BASE}/api/processFulltextDocument").mock(side_effect=responder)
    assert client.process_fulltext(pdf) == TEI
    assert calls["n"] == 2


@respx.mock
def test_503_exhausts_retries(client, pdf):
    route = respx.post(f"{BASE}/api/processFulltextDocument").mock(return_value=httpx.Response(503))
    with pytest.raises(GrobidUnavailable):
        client.process_fulltext(pdf)
    assert route.call_count == client.max_retries + 1


@respx.mock
def test_400_not_retried(client, pdf):
    route = respx.post(f"{BASE}/api/processFulltextDocument").mock(return_value=httpx.Response(400))
    with pytest.raises(GrobidUnavailable):
        client.process_fulltext(pdf)
    assert route.call_count == 1


@respx.mock
def test_timeout_raises_grobid_unavailable(client, pdf):
    respx.post(f"{BASE}/api/processFulltextDocument").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(GrobidUnavailable, match="timeout"):
        client.process_fulltext(pdf)


@respx.mock
def test_connection_error_raises_grobid_unavailable(client, pdf):
    respx.post(f"{BASE}/api/processFulltextDocument").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(GrobidUnavailable):
        client.process_fulltext(pdf)


def test_missing_pdf_raises_grobid_unavailable(client, tmp_path):
    with pytest.raises(GrobidUnavailable):
        client.process_fulltext(str(tmp_path / "missing.pdf"))
