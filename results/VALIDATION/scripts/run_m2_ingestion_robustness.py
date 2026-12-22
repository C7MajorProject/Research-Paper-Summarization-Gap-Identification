"""Independent M2 Phase-2 batch: PDF ingestion/validation robustness + corpus batch.

Creates synthetic edge-case PDFs in a temp dir, exercises ``ingest_pdf`` and records
pass/fail with actual returned error codes. Also ingests all 26 M1 corpus PDFs.

Writes results/VALIDATION/phase2/ingestion_robustness.json and prints summary.
No project files are modified; stored PDFs go to a temporary directory.
"""
from __future__ import annotations

import json
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz

from csmc07.config import PathSettings, Settings
from csmc07.ingestion.validate import ingest_pdf

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase2"


def _settings(tmp: Path, max_mb: float = 50.0) -> Settings:
    return Settings(
        max_pdf_mb=max_mb,
        paths=PathSettings(
            data=str(tmp / "data"), cache=str(tmp / "data" / "cache"),
            pdfs=str(tmp / "data" / "pdfs"),
            parsed_cache=str(tmp / "data" / "cache" / "parsed"),
            tei_cache=str(tmp / "data" / "cache" / "tei"),
            s2_cache=str(tmp / "data" / "cache" / "s2"),
            db=str(tmp / "data" / "csmc07.sqlite"),
        ),
    )


def _make_valid(path: Path, text: str = "Independent validation PDF text. " * 20) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(50, 50, 545, 780), text, fontsize=11)
    doc.save(path)
    doc.close()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results: dict = {"captured_at_utc": datetime.now(timezone.utc).isoformat(), "cases": {}, "corpus_batch": {}}
    with tempfile.TemporaryDirectory(prefix="csmc07_val_ingest_") as td:
        tmp = Path(td)
        s = _settings(tmp)
        s_small = _settings(tmp / "small", max_mb=0.0001)  # ~105 bytes -> any real PDF is TOO_LARGE

        # build fixtures
        valid = tmp / "valid.pdf"
        _make_valid(valid)
        valid_bytes = valid.read_bytes()

        garbage = tmp / "garbage.pdf"
        garbage.write_text("This is not a PDF at all.", encoding="utf-8")

        empty = tmp / "empty.pdf"
        empty.write_bytes(b"")

        truncated = tmp / "truncated.pdf"
        truncated.write_bytes(valid_bytes[: len(valid_bytes) // 3])

        encrypted = tmp / "encrypted.pdf"
        doc = fitz.open()
        pg = doc.new_page()
        pg.insert_text((72, 72), "secret encrypted pdf")
        doc.save(encrypted, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
        doc.close()

        scanned = tmp / "scanned.pdf"
        doc = fitz.open()
        doc.new_page(width=595, height=842)  # blank/no text layer
        doc.save(scanned)
        doc.close()

        wrong_ext = tmp / "valid_but_named.txt"
        wrong_ext.write_bytes(valid_bytes)

        renamed_pdf = tmp / "garbage_but_named.pdf"
        renamed_pdf.write_text("plain text pretending to be a pdf via extension only", encoding="utf-8")

        junk_prefix = tmp / "junk_prefix.pdf"
        junk_prefix.write_bytes(b"JUNK" * 10 + valid_bytes)  # magic within first 1024 bytes

        big_small_limit = tmp / "too_large.pdf"
        doc = fitz.open()
        for i in range(8):
            pg = doc.new_page()
            pg.insert_textbox(fitz.Rect(20, 20, 575, 820),
                              ("large page filler content " * 150) + f" page {i}", fontsize=8)
        doc.save(big_small_limit)
        doc.close()
        upper = tmp / "UPPER.PDF"
        upper.write_bytes(valid_bytes)
        # > tiny limit (settings max_pdf_mb=0.05 MB -> 52,428 bytes)
        huge = tmp / "huge_for_limit.pdf"
        huge.write_bytes(big_small_limit.read_bytes())

        def run(name: str, source, expect_ok: bool, expect_error: str | None = None,
                settings=None, filename=None) -> None:
            t0 = time.perf_counter()
            res = ingest_pdf(source, filename=filename, settings=settings or s)
            dt = (time.perf_counter() - t0) * 1000
            passed = (res.ok == expect_ok) and (expect_error is None or res.error == expect_error)
            results["cases"][name] = {
                "expect_ok": expect_ok, "expect_error": expect_error,
                "actual_ok": res.ok, "actual_error": res.error,
                "paper_id": res.paper_id, "size_bytes": res.size_bytes,
                "page_count": res.page_count, "duration_ms": round(dt, 2),
                "stored_exists": bool(res.path and Path(res.path).exists()),
                "passed": bool(passed),
            }

        run("valid_pdf_path", str(valid), True)
        run("valid_pdf_uppercase_ext", str(upper), True)
        run("garbage_named_pdf", str(garbage), False, "NOT_PDF")
        run("empty_file", str(empty), False, "NOT_PDF")
        run("truncated_pdf", str(truncated), False, "CORRUPT")
        run("encrypted_pdf", str(encrypted), False, "ENCRYPTED")
        run("renamed_non_pdf", str(renamed_pdf), False, "NOT_PDF")
        run("valid_wrong_extension_magic_authoritative", str(wrong_ext), True)
        run("magic_at_offset_within_1024", str(junk_prefix), True)
        run("too_large_small_limit", str(huge), False, "TOO_LARGE", settings=s_small)
        run("missing_file", str(tmp / "nope.pdf"), False, "NOT_FOUND")
        run("scanned_no_text_accepted", str(scanned), True)
        run("bytes_valid_upload", valid_bytes, True, filename="upload.pdf")

        # duplicate upload idempotent
        r1 = ingest_pdf(str(valid), settings=s)
        r2 = ingest_pdf(valid_bytes, filename="copy.pdf", settings=s)
        results["cases"]["duplicate_idempotent"] = {
            "same_paper_id": r1.paper_id == r2.paper_id,
            "same_sha": r1.sha256 == r2.sha256,
            "both_ok": r1.ok and r2.ok,
            "path": r1.path,
            "passed": bool(r1.ok and r2.ok and r1.paper_id == r2.paper_id and r1.sha256 == r2.sha256),
        }

        # two distinct valid PDFs
        second = tmp / "second.pdf"
        _make_valid(second, "Second distinct validation PDF content. " * 25)
        a = ingest_pdf(str(valid), settings=s)
        b = ingest_pdf(str(second), settings=s)
        results["cases"]["two_valid_distinct_ids"] = {
            "id1": a.paper_id, "id2": b.paper_id, "distinct": a.paper_id != b.paper_id,
            "passed": bool(a.ok and b.ok and a.paper_id != b.paper_id),
        }

        # corpus batch (26 M1 corpus PDFs)
        corpus_dir = ROOT / "data" / "corpus_pdfs"
        pdfs = sorted(corpus_dir.glob("*.pdf"))
        cs = _settings(tmp / "corpus")
        rows = []
        times = []
        for p in pdfs:
            t0 = time.perf_counter()
            r = ingest_pdf(str(p), settings=cs)
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            rows.append({"file": p.name, "ok": r.ok, "error": r.error, "paper_id": r.paper_id,
                         "size_bytes": r.size_bytes, "page_count": r.page_count,
                         "sha256": r.sha256, "duration_ms": round(ms, 2)})
        results["corpus_batch"] = {
            "n_pdfs": len(rows), "n_ok": sum(1 for x in rows if x["ok"]),
            "n_failed": sum(1 for x in rows if not x["ok"]),
            "success_rate": round(sum(1 for x in rows if x["ok"]) / len(rows), 4) if rows else 0.0,
            "total_size_bytes": sum(x["size_bytes"] for x in rows),
            "median_ms": round(statistics.median(times), 2) if times else None,
            "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2) if times else None,
            "rows": rows,
        }

    results["summary"] = {
        "synthetic_cases": len(results["cases"]),
        "synthetic_passed": sum(1 for v in results["cases"].values() if v.get("passed")),
        "synthetic_failed": sum(1 for v in results["cases"].values() if not v.get("passed")),
        "corpus_success_rate": results["corpus_batch"]["success_rate"],
    }
    (OUT / "ingestion_robustness.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results["summary"], indent=2))
    for k, v in results["cases"].items():
        print(f"  {k}: passed={v.get('passed')} ok={v.get('actual_ok')} err={v.get('actual_error')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
