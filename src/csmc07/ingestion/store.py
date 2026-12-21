"""Atomic PDF storage under data/pdfs/{paper_id}.pdf (M2-010)."""
from __future__ import annotations

import hashlib
import os
import tempfile
import threading
import time
from pathlib import Path

from csmc07.config import Settings, get_settings
from csmc07.schemas import IngestResult


def paper_id_from_bytes(data: bytes) -> tuple[str, str]:
    """Return (paper_id, sha256) for uploaded PDF bytes (content-addressed)."""
    digest = hashlib.sha256(data).hexdigest()
    return "p_" + digest[:12], digest


def target_path(paper_id: str, settings: Settings | None = None) -> Path:
    s = settings or get_settings()
    return s.pdfs_dir / f"{paper_id}.pdf"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def link_pdf(
    paper_id: str,
    ingest_result: IngestResult,
    settings: Settings | None = None,
) -> IngestResult:
    """Attach an ingested PDF to a metadata paper id.

    Retrieved ``PaperRecord`` ids are derived from metadata (DOI/arXiv/title)
    while upload ids are content-addressed.  This copies the already validated
    bytes to ``data/pdfs/{paper_id}.pdf`` and returns a result whose id/path
    point at that canonical location.
    """
    if not isinstance(ingest_result, IngestResult):
        raise TypeError("link_pdf expects an IngestResult")
    if not ingest_result.ok:
        return ingest_result
    s = settings or get_settings()
    source = Path(ingest_result.path)
    dest = target_path(paper_id, s)
    if source.resolve() == dest.resolve() and source.exists():
        return ingest_result.model_copy(update={"paper_id": paper_id, "path": str(dest)})
    try:
        data = source.read_bytes()
        stored = store_pdf(paper_id, data, s)
    except OSError:
        # The bytes were validated by ingest_pdf; if the copy fails report it
        # as a storage error rather than pretending the PDF is available.
        return ingest_result.model_copy(
            update={"paper_id": paper_id, "path": "", "ok": False, "error": "STORE_FAILED"}
        )
    return ingest_result.model_copy(update={"paper_id": paper_id, "path": str(stored)})


_STORE_LOCKS: dict[str, threading.Lock] = {}
_STORE_LOCKS_GUARD = threading.Lock()


def _store_lock(dest: Path) -> threading.Lock:
    """Return a process-local lock for a destination path (Windows-safe replacement)."""
    key = os.path.normcase(str(dest.resolve()))
    with _STORE_LOCKS_GUARD:
        lock = _STORE_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _STORE_LOCKS[key] = lock
        return lock


def _matches_existing(dest: Path, size: int, digest: str) -> bool:
    try:
        return dest.stat().st_size == size and sha256_file(dest) == digest
    except OSError:
        return False


def store_pdf(paper_id: str, data: bytes, settings: Settings | None = None) -> Path:
    """Atomically write bytes to ``data/pdfs/{paper_id}.pdf``; skip if identical content exists.

    Concurrent callers that ingest the same content-addressed PDF serialize on
    the destination path so ``os.replace`` cannot race with another writer (or
    with a reader hashing the same file) on Windows.
    """
    dest = target_path(paper_id, settings)
    dest.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    with _store_lock(dest):
        if dest.exists() and _matches_existing(dest, len(data), digest):
            return dest
        fd, tmp_name = tempfile.mkstemp(prefix=f".{paper_id}.", suffix=".tmp", dir=str(dest.parent))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            # A second process may briefly hold the destination open; retry
            # transient Windows sharing violations, and accept identical bytes.
            for attempt in range(5):
                try:
                    os.replace(tmp_name, dest)
                    break
                except PermissionError:
                    if _matches_existing(dest, len(data), digest):
                        break
                    if attempt == 4:
                        raise
                    time.sleep(0.05)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
    return dest
