"""Open-access PDF fetching with a deny-by-default licence guard (M2-043)."""
from __future__ import annotations

import csv
import logging
import time
from functools import lru_cache
from pathlib import Path
from typing import Callable

import httpx

from csmc07.config import REPO_ROOT, Settings, get_settings
from csmc07.ingestion.validate import ingest_pdf
from csmc07.licences import find_paper
from csmc07.retrieval.normalize import normalize_arxiv_id, normalize_doi
from csmc07.schemas import IngestResult, PaperRecord

logger = logging.getLogger(__name__)

MANIFEST_PATH = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"
ARXIV_MIN_INTERVAL_S = 3.0
_MAGIC_SCAN_BYTES = 1024
_last_arxiv_fetch: float | None = None


def _manifest_entry(record: PaperRecord) -> dict[str, str] | None:
    if not MANIFEST_PATH.exists():
        return None
    arxiv_id = normalize_arxiv_id(record.arxiv_id)
    doi = normalize_doi(record.doi)
    try:
        with MANIFEST_PATH.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                row_arxiv = normalize_arxiv_id(row.get("arxiv_id"))
                row_doi = normalize_doi(row.get("doi"))
                if arxiv_id and row_arxiv == arxiv_id:
                    return row
                if doi and row_doi == doi:
                    return row
    except OSError:
        return None
    return None


def licence_allows_local_processing(record: PaperRecord) -> bool:
    """Return True only when M1-002 evidence grants local research processing.

    Paper-level registry entries win.  Otherwise the corpus manifest is used,
    but only an explicit ``licence_status=OK`` with a known ``licence_found``
    counts.  Everything else is denied (never guessed).
    """
    paper = find_paper(doi=record.doi, arxiv_id=record.arxiv_id)
    if paper is not None:
        return paper.licence.strip().upper() != "UNKNOWN"
    row = _manifest_entry(record)
    if row is None:
        return False
    status = (row.get("licence_status") or "").strip().upper()
    found = (row.get("licence_found") or "").strip()
    return status == "OK" and bool(found) and found.upper() != "UNKNOWN"


def _candidate_urls(record: PaperRecord) -> list[str]:
    urls: list[str] = []
    if record.pdf_url:
        urls.append(record.pdf_url)
    arxiv_id = normalize_arxiv_id(record.arxiv_id)
    if arxiv_id:
        urls.append(f"https://arxiv.org/pdf/{arxiv_id}")
    # Preserve order but remove duplicates.
    return list(dict.fromkeys(urls))


def _blocked(record: PaperRecord, error: str) -> IngestResult:
    return IngestResult(
        paper_id=record.paper_id,
        sha256="",
        path="",
        size_bytes=0,
        page_count=0,
        ok=False,
        error=error,
    )


def fetch_pdf(
    record: PaperRecord,
    settings: Settings | None = None,
    *,
    client: httpx.Client | None = None,
    licence_check: Callable[[PaperRecord], bool] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> IngestResult:
    """Fetch one open-access PDF and ingest it.

    Stable error codes: ``NO_OA_PDF``, ``LICENCE_BLOCKED``, ``UNAVAILABLE``,
    ``NOT_PDF``, ``TOO_LARGE`` plus any code returned by :func:`ingest_pdf`.
    """
    global _last_arxiv_fetch
    s = settings or get_settings()
    check = licence_check or licence_allows_local_processing

    if not check(record):
        logger.info("licence blocked for %s", record.paper_id)
        return _blocked(record, "LICENCE_BLOCKED")

    urls = _candidate_urls(record)
    if not urls:
        return _blocked(record, "NO_OA_PDF")

    owns_client = client is None
    http = client or httpx.Client(
        follow_redirects=True,
        headers={
            "Accept": "application/pdf",
            "User-Agent": f"csm-c07/0.1 ({s.contact_email})",
        },
    )
    max_bytes = int(s.max_pdf_mb * 1024 * 1024)
    last_error = "UNAVAILABLE"

    try:
        for url in urls:
            if "arxiv.org" in url:
                now = clock()
                if _last_arxiv_fetch is not None:
                    remaining = ARXIV_MIN_INTERVAL_S - (now - _last_arxiv_fetch)
                    if remaining > 0:
                        sleep(remaining)
                _last_arxiv_fetch = clock()
            try:
                with http.stream("GET", url, timeout=s.semantic_scholar_timeout_s) as response:
                    if response.status_code in {403, 404}:
                        last_error = "UNAVAILABLE"
                        continue
                    if response.status_code != 200:
                        last_error = "UNAVAILABLE"
                        continue
                    content_type = (response.headers.get("Content-Type") or "").lower()
                    if "pdf" not in content_type and "octet-stream" not in content_type:
                        last_error = "NOT_PDF"
                        continue

                    chunks: list[bytes] = []
                    size = 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > max_bytes:
                            last_error = "TOO_LARGE"
                            chunks = []
                            break
                        chunks.append(chunk)
                    if not chunks:
                        continue
                    data = b"".join(chunks)
            except httpx.HTTPError as exc:
                logger.warning("pdf fetch failed for %s: %s", url, exc)
                last_error = "UNAVAILABLE"
                continue

            if b"%PDF-" not in data[:_MAGIC_SCAN_BYTES]:
                last_error = "NOT_PDF"
                continue

            result = ingest_pdf(data, filename=f"{record.paper_id}.pdf", settings=s)
            return result
    finally:
        if owns_client:
            http.close()

    return _blocked(record, last_error)


__all__ = ["fetch_pdf", "licence_allows_local_processing", "MANIFEST_PATH"]
