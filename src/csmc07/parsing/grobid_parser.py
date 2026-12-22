"""``GrobidParser``: PdfParser adapter around GrobidClient + tei_to_parsed (M2-023)."""
from __future__ import annotations

import logging
import time

from csmc07.config import Settings
from csmc07.parsing.grobid import GrobidClient
from csmc07.parsing.tei import tei_to_parsed
from csmc07.schemas import ParsedPaper

logger = logging.getLogger(__name__)


class GrobidParser:
    """Parse a PDF via a local GROBID service; raises typed parser errors."""

    name = "grobid"

    def __init__(self, client: GrobidClient | None = None, settings: Settings | None = None) -> None:
        self.client = client or GrobidClient(settings=settings)
        self._version: str | None = None

    def version(self) -> str | None:
        if self._version is None:
            try:
                self._version = self.client.version()
            except Exception as exc:  # pragma: no cover - router handles unavailability
                logger.warning("could not read GROBID version: %s", exc)
                return None
        return self._version

    def parse(self, pdf_path: str, paper_id: str) -> ParsedPaper:
        """Parse via GROBID; raises ``GrobidUnavailable`` / ``TeiParseError``."""
        t0 = time.perf_counter()
        version = self.version()
        tei = self.client.process_fulltext(pdf_path, paper_id=paper_id)
        parsed = tei_to_parsed(tei, paper_id, pdf_path=pdf_path,
                               parser_name=self.name, parser_version=version)
        parsed.parser.duration_ms = int((time.perf_counter() - t0) * 1000)
        return parsed
