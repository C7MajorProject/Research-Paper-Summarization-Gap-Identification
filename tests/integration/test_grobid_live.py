"""Live GROBID integration tests (marked ``grobid``; skipped when service is down)."""
from __future__ import annotations

from pathlib import Path

import pytest

from csmc07.parsing.grobid import GrobidClient
from csmc07.parsing.grobid_parser import GrobidParser

ROOT = Path(__file__).resolve().parents[2]
PDFS = sorted((ROOT / "Pavan").glob("*.pdf"))


def _client() -> GrobidClient:
    return GrobidClient()


@pytest.mark.grobid
def test_grobid_service_is_alive():
    client = _client()
    if not client.is_alive():
        pytest.skip("GROBID service not running at configured URL (start docker/docker-compose.grobid.yml)")
    assert client.version()


@pytest.mark.grobid
@pytest.mark.parametrize("pdf", PDFS, ids=[p.name for p in PDFS])
def test_grobid_parses_reference_pdf(pdf: Path):
    client = _client()
    if not client.is_alive():
        pytest.skip("GROBID service not running")
    parsed = GrobidParser(client=client).parse(str(pdf), "p_0123456789ab")
    assert parsed.metadata.title
    assert parsed.sections
    assert parsed.full_text
