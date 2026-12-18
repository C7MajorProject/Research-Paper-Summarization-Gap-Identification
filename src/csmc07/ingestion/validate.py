"""PDF intake & validation (M2-010).

``ingest_pdf`` never raises for bad input: it returns an ``IngestResult`` with
``ok=False`` and a stable ``error`` code (``NOT_PDF``, ``TOO_LARGE``, ``ENCRYPTED``,
``CORRUPT``, ``NOT_FOUND``).
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

import fitz  # PyMuPDF

from csmc07.config import Settings, get_settings
from csmc07.ingestion.store import paper_id_from_bytes, store_pdf
from csmc07.schemas import IngestResult

logger = logging.getLogger(__name__)

_MAGIC_SCAN_BYTES = 1024


def _looks_pdf(data: bytes) -> bool:
    return b"%PDF-" in data[:_MAGIC_SCAN_BYTES]


def _inspect_pdf(data: bytes) -> tuple[bool, int, str | None]:
    """Return (ok, page_count, error). Uses PyMuPDF; catches all parse exceptions."""
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # corrupt / not a pdf
        return False, 0, "CORRUPT"
    try:
        if getattr(doc, "needs_pass", False):
            return False, 0, "ENCRYPTED"
        page_count = int(doc.page_count)
        if page_count <= 0:
            return False, 0, "CORRUPT"
        # Touch page 0 to detect badly corrupt streams that open lazily.
        try:
            _ = doc[0].get_text("text")
        except Exception:
            return False, 0, "CORRUPT"
        return True, page_count, None
    finally:
        doc.close()


def ingest_pdf(
    source: str | bytes | Path,
    filename: str | None = None,
    settings: Settings | None = None,
) -> IngestResult:
    """Validate a PDF path/bytes, hash it, assign ``paper_id`` and store it atomically."""
    t0 = time.perf_counter()
    s = settings or get_settings()
    name = filename
    data: bytes | None = None
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    else:
        p = Path(source)
        name = name or p.name
        try:
            data = p.read_bytes()
        except OSError:
            logger.warning("pdf file not found: %s", p)
            return IngestResult(paper_id="p_" + "0" * 12, sha256="", path="", size_bytes=0, page_count=0,
                                ok=False, error="NOT_FOUND")

    pid, digest = paper_id_from_bytes(data)
    size = len(data)
    max_bytes = int(s.max_pdf_mb * 1024 * 1024)

    ext_ok = bool(name and name.lower().endswith(".pdf"))
    magic_ok = _looks_pdf(data)
    error: str | None = None
    if size == 0:
        error = "NOT_PDF"
    elif not magic_ok and not ext_ok:
        error = "NOT_PDF"
    elif not magic_ok:
        # extension says .pdf but content is not a PDF -> corrupt/non-pdf
        error = "NOT_PDF"
    elif size > max_bytes:
        error = "TOO_LARGE"

    page_count = 0
    stored_path = ""
    if error is None:
        ok, page_count, err = _inspect_pdf(data)
        if not ok:
            error = err
        else:
            try:
                dest = store_pdf(pid, data, s)
                stored_path = str(dest)
            except OSError as exc:  # disk failure should not crash a batch
                logger.error("failed storing pdf %s: %s", pid, exc)
                return IngestResult(paper_id=pid, sha256=digest, path="", size_bytes=size,
                                    page_count=page_count, ok=False, error="STORE_FAILED")

    result = IngestResult(
        paper_id=pid,
        sha256=digest,
        path=stored_path,
        size_bytes=size,
        page_count=page_count,
        ok=error is None,
        error=error,
    )
    logger.info("ingest paper_id=%s ok=%s error=%s duration_ms=%d", pid, result.ok, error,
                int((time.perf_counter() - t0) * 1000))
    return result
