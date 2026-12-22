"""Fetch corpus PDFs for M1-005 (OK-licensed manifest rows only).

For every ``licence_status=OK`` row in ``m1/data/corpus_manifest.csv`` this
script ensures ``data/corpus_pdfs/<arxiv_id>.pdf`` exists (ignored cache; never
committed), verifies the ``%PDF`` magic bytes, computes SHA-256 and records it.
Rows with any other licence status are skipped and never downloaded.

To respect arXiv's request guidance, network requests are spaced by
``--sleep`` seconds (default 3 s).  The canonical local cache
``data/shortlist_pdfs/`` (populated by M1-004) is reused first so previously
inspected PDFs are not re-fetched.

Outputs:
    * ``results/M1-005/pdf_fetch.json`` — per-paper hash/provenance report
    * optional ``--update-manifest`` fills blank ``pdf_sha256`` cells; an
      existing non-matching SHA-256 is reported as a mismatch (exit 1) and is
      never silently overwritten.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "corpus_pdfs"
DEFAULT_CACHE_DIR = REPO_ROOT / "data" / "shortlist_pdfs"
DEFAULT_REPORT = REPO_ROOT / "results" / "M1-005" / "pdf_fetch.json"
USER_AGENT = "csmc07-corpus-fetch/1.0 (mailto:csm-c07@example.edu)"


def is_pdf_bytes(data: bytes) -> bool:
    """Return True when bytes start with the PDF magic header."""
    return data[:4] == b"%PDF"


def sha256_bytes(data: bytes) -> str:
    """Return the lowercase hex SHA-256 of bytes."""
    return hashlib.sha256(data).hexdigest()


def select_ok_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return only rows whose licence_status is exactly ``OK``."""
    return [r for r in rows if (r.get("licence_status") or "").strip().upper() == "OK"]


def download_pdf(
    arxiv_id: str,
    dest: Path,
    *,
    sleep_s: float,
    timeout: int = 60,
    retries: int = 3,
) -> tuple[bool, str | None, bool]:
    """Download ``arxiv.org/pdf/<id>`` to ``dest``.

    Returns ``(ok, error, did_network_request)``.
    """
    url = f"https://arxiv.org/pdf/{arxiv_id}"
    last_error: str | None = None
    did_request = False
    for attempt in range(retries):
        did_request = True
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if not is_pdf_bytes(data):
                raise ValueError("response does not start with %PDF")
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return (True, None, did_request)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < retries:
                time.sleep(5 * (attempt + 1))
        finally:
            if sleep_s > 0:
                time.sleep(sleep_s)
    return (False, last_error, did_request)


def ensure_pdf(
    arxiv_id: str,
    target: Path,
    *,
    cache_dir: Path,
    sleep_s: float,
) -> dict[str, Any]:
    """Ensure ``target`` holds a valid PDF for ``arxiv_id``; return provenance."""
    if target.exists() and is_pdf_bytes(target.read_bytes()):
        data = target.read_bytes()
        return {"source": "existing", "pdf_sha256": sha256_bytes(data), "bytes": len(data), "error": None}

    cached = cache_dir / f"{arxiv_id}.pdf"
    if cached.exists() and is_pdf_bytes(cached.read_bytes()):
        data = cached.read_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return {"source": "cache_copy", "pdf_sha256": sha256_bytes(data), "bytes": len(data), "error": None}

    ok, error, did_request = download_pdf(arxiv_id, target, sleep_s=sleep_s)
    if not ok:
        return {"source": "download_failed", "pdf_sha256": "", "bytes": 0, "error": error}
    data = target.read_bytes()
    return {
        "source": "download" if did_request else "existing",
        "pdf_sha256": sha256_bytes(data),
        "bytes": len(data),
        "error": None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--sleep", type=float, default=3.0)
    parser.add_argument("--update-manifest", action="store_true")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    with manifest_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        all_rows = list(reader)

    ok_rows = select_ok_rows(all_rows)
    skipped = len(all_rows) - len(ok_rows)
    out_dir = Path(args.out_dir)
    cache_dir = Path(args.cache_dir)

    records: list[dict[str, Any]] = []
    failures = 0
    mismatches = 0
    updated = 0
    for index, row in enumerate(ok_rows):
        arxiv_id = (row.get("arxiv_id") or "").strip()
        if not arxiv_id:
            continue
        target = out_dir / f"{arxiv_id}.pdf"
        result = ensure_pdf(arxiv_id, target, cache_dir=cache_dir, sleep_s=args.sleep)
        expected = (row.get("pdf_sha256") or "").strip().lower()
        actual = result["pdf_sha256"]
        if result["error"]:
            state = "failed"
            failures += 1
        elif expected and expected != actual:
            state = "sha256_mismatch"
            mismatches += 1
        else:
            state = "verified"
            if not expected and actual and args.update_manifest:
                row["pdf_sha256"] = actual
                row["pdf_local_path"] = f"data/corpus_pdfs/{arxiv_id}.pdf"
                updated += 1
        record = {
            "arxiv_id": arxiv_id,
            "corpus_id": row.get("corpus_id", ""),
            "pdf_local_path": f"data/corpus_pdfs/{arxiv_id}.pdf",
            "pdf_sha256": actual,
            "expected_sha256": expected,
            "bytes": result["bytes"],
            "fetch_source": result["source"],
            "state": state,
            "error": result["error"],
        }
        records.append(record)
        print(
            f"[{index + 1}/{len(ok_rows)}] {arxiv_id}: {state} "
            f"source={result['source']} sha256={actual[:16] or '-'} error={result['error'] or '-'}"
        )

    if args.update_manifest and updated:
        with manifest_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(all_rows)

    report = {
        "task": "M1-005",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "manifest": str(manifest_path),
        "out_dir": str(out_dir),
        "sleep_s": args.sleep,
        "rows_total": len(all_rows),
        "ok_rows": len(ok_rows),
        "non_ok_skipped": skipped,
        "verified": sum(1 for r in records if r["state"] == "verified"),
        "failures": failures,
        "sha256_mismatches": mismatches,
        "manifest_hashes_filled": updated,
        "records": records,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"verified={report['verified']} failed={failures} mismatch={mismatches} "
        f"skipped_non_ok={skipped} manifest_filled={updated}"
    )
    return 0 if failures == 0 and mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
