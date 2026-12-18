"""Atomic PDF storage under data/pdfs/{paper_id}.pdf (M2-010)."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from csmc07.config import Settings, get_settings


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


def store_pdf(paper_id: str, data: bytes, settings: Settings | None = None) -> Path:
    """Atomically write bytes to ``data/pdfs/{paper_id}.pdf``; skip if identical content exists."""
    dest = target_path(paper_id, settings)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == len(data) and sha256_file(dest) == hashlib.sha256(data).hexdigest():
        return dest
    fd, tmp_name = tempfile.mkstemp(prefix=f".{paper_id}.", suffix=".tmp", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, dest)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return dest
