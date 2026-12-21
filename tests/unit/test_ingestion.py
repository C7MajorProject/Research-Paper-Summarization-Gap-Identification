"""Tests for PDF intake & validation (M2-010)."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz

from csmc07.config import Settings
from csmc07.ingestion import ingest_pdf
from csmc07.ingestion.store import target_path


def _settings(tmp_path: Path, max_mb: float = 50) -> Settings:
    return Settings(
        max_pdf_mb=max_mb,
        paths={
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "cache": str(tmp_path / "data" / "cache"),
            "results": str(tmp_path / "results"),
        },
    )


def _make_pdf(path: Path, pages: int = 1, text: str = "Hello PDF") -> Path:
    doc = fitz.open()
    for i in range(pages):
        p = doc.new_page()
        p.insert_text((72, 72), f"{text} page {i + 1}")
    doc.save(path)
    doc.close()
    return path


def test_valid_pdf_from_path(tmp_path):
    s = _settings(tmp_path)
    pdf = _make_pdf(tmp_path / "paper.pdf", pages=2)
    res = ingest_pdf(str(pdf), settings=s)
    assert res.ok and res.error is None
    assert res.paper_id.startswith("p_") and len(res.paper_id) == 14
    assert res.page_count == 2
    assert res.size_bytes == pdf.stat().st_size
    assert Path(res.path) == target_path(res.paper_id, s)
    assert Path(res.path).exists()
    assert res.sha256 == __import__("hashlib").sha256(pdf.read_bytes()).hexdigest()


def test_valid_pdf_from_bytes_and_upper_extension(tmp_path):
    s = _settings(tmp_path)
    pdf = _make_pdf(tmp_path / "paper.pdf")
    res = ingest_pdf(pdf.read_bytes(), filename="PAPER.PDF", settings=s)
    assert res.ok and res.page_count == 1


def test_valid_pdf_with_wrong_extension_accepted_by_magic(tmp_path):
    s = _settings(tmp_path)
    pdf = _make_pdf(tmp_path / "paper.pdf")
    renamed = tmp_path / "paper.txt"
    renamed.write_bytes(pdf.read_bytes())
    res = ingest_pdf(str(renamed), settings=s)
    assert res.ok


def test_renamed_non_pdf_rejected(tmp_path):
    s = _settings(tmp_path)
    fake = tmp_path / "fake.pdf"
    fake.write_bytes(b"this is not a pdf at all")
    res = ingest_pdf(str(fake), settings=s)
    assert not res.ok and res.error == "NOT_PDF"
    assert res.path == ""
    assert not (s.pdfs_dir / f"{res.paper_id}.pdf").exists()


def test_bytes_non_pdf_rejected(tmp_path):
    res = ingest_pdf(b"plain text", filename="x.txt", settings=_settings(tmp_path))
    assert not res.ok and res.error == "NOT_PDF"


def test_missing_file_returns_error(tmp_path):
    res = ingest_pdf(str(tmp_path / "missing.pdf"), settings=_settings(tmp_path))
    assert not res.ok and res.error == "NOT_FOUND"


def test_truncated_pdf_is_corrupt(tmp_path):
    s = _settings(tmp_path)
    pdf = _make_pdf(tmp_path / "paper.pdf", pages=1)
    data = pdf.read_bytes()
    trunc = tmp_path / "trunc.pdf"
    trunc.write_bytes(data[: len(data) // 3])
    res = ingest_pdf(str(trunc), settings=s)
    assert not res.ok and res.error in {"CORRUPT", "NOT_PDF"}


def test_encrypted_pdf_rejected(tmp_path):
    s = _settings(tmp_path)
    enc = tmp_path / "enc.pdf"
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "secret")
    doc.save(str(enc), encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    doc.close()
    res = ingest_pdf(str(enc), settings=s)
    assert not res.ok and res.error == "ENCRYPTED"
    assert res.page_count == 0


def test_empty_file_rejected(tmp_path):
    s = _settings(tmp_path)
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    res = ingest_pdf(str(empty), settings=s)
    assert not res.ok and res.error == "NOT_PDF"


def test_too_large_rejected(tmp_path):
    pdf = _make_pdf(tmp_path / "paper.pdf")
    size_mb = pdf.stat().st_size / (1024 * 1024)
    s = _settings(tmp_path, max_mb=max(size_mb / 2, 1e-6))
    res = ingest_pdf(str(pdf), settings=s)
    assert not res.ok and res.error == "TOO_LARGE"


def test_duplicate_upload_idempotent(tmp_path):
    s = _settings(tmp_path)
    pdf = _make_pdf(tmp_path / "paper.pdf")
    r1 = ingest_pdf(str(pdf), settings=s)
    mtime = Path(r1.path).stat().st_mtime_ns
    r2 = ingest_pdf(str(pdf), settings=s)
    assert r1.ok and r2.ok and r1.paper_id == r2.paper_id and r1.sha256 == r2.sha256
    assert Path(r2.path).stat().st_mtime_ns == mtime
    assert len(list(s.pdfs_dir.glob("*.pdf"))) == 1


def test_two_valid_pdfs_get_distinct_ids(tmp_path):
    s = _settings(tmp_path)
    a = _make_pdf(tmp_path / "a.pdf", text="A")
    b = _make_pdf(tmp_path / "b.pdf", text="B")
    ra, rb = ingest_pdf(str(a), settings=s), ingest_pdf(str(b), settings=s)
    assert ra.ok and rb.ok and ra.paper_id != rb.paper_id
    assert len(list(s.pdfs_dir.glob("*.pdf"))) == 2


def test_no_text_layer_still_valid_for_ingestion(tmp_path):
    s = _settings(tmp_path)
    p = tmp_path / "blank.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(p))
    doc.close()
    res = ingest_pdf(str(p), settings=s)
    assert res.ok and res.page_count == 1


def test_concurrent_identical_ingest_is_thread_safe(tmp_path):
    """Regression: prefetch threads ingesting identical bytes must not race ``os.replace``."""
    s = _settings(tmp_path)
    pdf = _make_pdf(tmp_path / "paper.pdf")
    data = pdf.read_bytes()
    workers = 8
    barrier = threading.Barrier(workers)

    def _run(_: int):
        barrier.wait()
        return ingest_pdf(data, filename="paper.pdf", settings=s)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_run, range(workers)))

    assert all(r.ok and r.error is None for r in results), [(r.ok, r.error) for r in results]
    assert len({r.paper_id for r in results}) == 1
    assert len({r.path for r in results}) == 1
    assert Path(results[0].path).exists()
    assert list(s.pdfs_dir.glob(".*.tmp")) == []
