"""GROBID REST client (M2-022).

Typed failures are raised as :class:`GrobidUnavailable` and consumed by the parser
router (M2-024), which falls back to PyMuPDF.
"""
from __future__ import annotations

import logging
import random
import time
from pathlib import Path

import httpx

from csmc07.config import Settings, get_settings
from csmc07.parsing.base import GrobidUnavailable

logger = logging.getLogger(__name__)

_RETRY_STATUSES = {429, 500, 502, 503, 504}


class GrobidClient:
    """Thin synchronous client for the GROBID REST API."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout_s: float | None = None,
        max_retries: int = 3,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep_fn=None,
    ) -> None:
        s = settings or get_settings()
        self.base_url = (base_url or s.grobid_url).rstrip("/")
        self.timeout_s = float(timeout_s if timeout_s is not None else s.grobid_timeout_s)
        self.max_retries = max_retries
        self.tei_cache_dir = s.tei_cache_dir
        self._transport = transport
        self._sleep = sleep_fn or time.sleep
        self._client_kwargs: dict = {"timeout": self.timeout_s}
        if transport is not None:
            self._client_kwargs["transport"] = transport

    def _client(self) -> httpx.Client:
        return httpx.Client(**self._client_kwargs)

    def is_alive(self) -> bool:
        """Return True if ``GET /api/isalive`` answers 200 with a truthy body."""
        try:
            with self._client() as client:
                resp = client.get(f"{self.base_url}/api/isalive")
            return resp.status_code == 200 and resp.text.strip().lower() in {"true", "1", "yes"}
        except Exception:
            return False

    def version(self) -> str:
        """Return the GROBID version string or raise ``GrobidUnavailable``."""
        try:
            with self._client() as client:
                resp = client.get(f"{self.base_url}/api/version")
        except httpx.TimeoutException as exc:
            raise GrobidUnavailable(f"timeout contacting GROBID at {self.base_url}") from exc
        except httpx.HTTPError as exc:
            raise GrobidUnavailable(f"GROBID unavailable at {self.base_url}: {exc}") from exc
        if resp.status_code != 200:
            raise GrobidUnavailable(f"GROBID /api/version returned HTTP {resp.status_code}")
        return resp.text.strip()

    def process_fulltext(self, pdf_path: str | Path, paper_id: str | None = None) -> str:
        """POST ``/api/processFulltextDocument`` and return the TEI XML string.

        Persists raw TEI to ``data/cache/tei/{paper_id}.tei.xml`` when ``paper_id`` is given.
        """
        path = Path(pdf_path)
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise GrobidUnavailable(f"cannot read PDF {path}: {exc}") from exc

        params = [
            ("consolidateHeader", "0"),
            ("consolidateCitations", "0"),
            ("segmentSentences", "1"),
        ]
        coord_params = [("teiCoordinates", c) for c in ("head", "s", "biblStruct", "ref")]
        files = {"input": (path.name, data, "application/pdf")}
        url = f"{self.base_url}/api/processFulltextDocument"

        last_error = "unknown"
        for attempt in range(self.max_retries + 1):
            try:
                with self._client() as client:
                    resp = client.post(url, params=params + coord_params, files=files)
            except httpx.TimeoutException as exc:
                raise GrobidUnavailable(f"GROBID timeout after {self.timeout_s}s: {exc}") from exc
            except httpx.HTTPError as exc:
                raise GrobidUnavailable(f"GROBID unavailable at {self.base_url}: {exc}") from exc

            if resp.status_code == 200:
                tei = resp.text
                if not tei.strip():
                    raise GrobidUnavailable("GROBID returned HTTP 200 with empty body")
                if paper_id:
                    self.tei_cache_dir.mkdir(parents=True, exist_ok=True)
                    target = self.tei_cache_dir / f"{paper_id}.tei.xml"
                    target.write_text(tei, encoding="utf-8")
                return tei
            if resp.status_code == 204:
                raise GrobidUnavailable("GROBID returned HTTP 204 (no content)")
            last_error = f"HTTP {resp.status_code}"
            if resp.status_code in _RETRY_STATUSES and attempt < self.max_retries:
                retry_after = resp.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after is not None else None
                except ValueError:
                    delay = None
                if delay is None:
                    delay = min(8.0, 0.5 * (2 ** attempt)) + random.uniform(0, 0.25)
                logger.info("GROBID %s; retrying in %.2fs (attempt %d/%d)", last_error, delay,
                            attempt + 1, self.max_retries)
                self._sleep(delay)
                continue
            raise GrobidUnavailable(f"GROBID returned {last_error}")
        raise GrobidUnavailable(f"GROBID failed after {self.max_retries} retries: {last_error}")
