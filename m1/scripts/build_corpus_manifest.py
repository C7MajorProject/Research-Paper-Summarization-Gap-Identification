"""Build the frozen M1-005 seed corpus manifest.

Sources:
    * ``m1/data/shortlist_final.csv`` (M1-004; only ``licence_status=OK`` rows)
    * ``results/M1-005/extra_licence_check.csv`` (M1-005 extra OK candidates)
    * ``Gnana Prasuna/reference/m1_4_targeted_relevance_screening.csv``
      (metadata for the extra candidates, read-only)
    * PDF SHA-256 values from M1-004 full-text checks and the M1-005 PDF
      fetch report (``results/M1-005/pdf_fetch.json``).

Output:
    * ``m1/data/corpus_manifest.csv`` (canonical columns, deterministic splits)
    * ``results/M1-005/manifest_summary.json``

Split assignment uses ``csmc07.manifest.assign_splits`` seeded with 42 by
``corpus_id`` hash.  Only ``OK`` licensed papers are admitted; RESTRICTED and
UNKNOWN rows are excluded (never guessed).
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csmc07.manifest import DEFAULT_SEED, MANIFEST_FIELDS, assign_splits, manifest_rows_to_csv, manifest_summary, validate_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SHORTLIST = REPO_ROOT / "m1" / "data" / "shortlist_final.csv"
DEFAULT_EXTRA = REPO_ROOT / "results" / "M1-005" / "extra_licence_check.csv"
DEFAULT_SCREENING = REPO_ROOT / "Gnana Prasuna" / "reference" / "m1_4_targeted_relevance_screening.csv"
DEFAULT_M1_004_HASHES = REPO_ROOT / "results" / "M1-004" / "fulltext_checks.json"
DEFAULT_HASH_REPORT = REPO_ROOT / "results" / "M1-005" / "pdf_fetch.json"
DEFAULT_OUT = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"
DEFAULT_SUMMARY = REPO_ROOT / "results" / "M1-005" / "manifest_summary.json"


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _hash_map_from_report(path: Path, *, key: str = "arxiv_id") -> dict[str, str]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload.get("records", payload if isinstance(payload, list) else [])
    out: dict[str, str] = {}
    for record in records:
        arxiv_id = str(record.get(key, "")).strip()
        sha = str(record.get("pdf_sha256", "")).strip().lower()
        if arxiv_id and sha:
            out[arxiv_id] = sha
    return out


def _merge_hashes(*sources: dict[str, str]) -> dict[str, str]:
    merged: dict[str, str] = {}
    for source in sources:
        for arxiv_id, sha in source.items():
            if arxiv_id in merged and merged[arxiv_id] != sha:
                raise ValueError(
                    f"Conflicting SHA-256 for {arxiv_id}: {merged[arxiv_id]} vs {sha}"
                )
            merged[arxiv_id] = sha
    return merged


def build_rows(
    shortlist_rows: list[dict[str, str]],
    extra_rows: list[dict[str, str]],
    screening: dict[str, dict[str, str]],
    hashes: dict[str, str],
) -> list[dict[str, Any]]:
    """Assemble manifest rows for OK-licensed shortlist and extra papers."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in shortlist_rows:
        if (row.get("licence_status") or "").strip().upper() != "OK":
            continue
        arxiv_id = (row.get("arxiv_id") or "").strip()
        if not arxiv_id or arxiv_id in seen:
            continue
        seen.add(arxiv_id)
        rows.append(
            {
                "corpus_id": f"C07-{arxiv_id}",
                "arxiv_id": arxiv_id,
                "doi": (row.get("doi") or "N/A").strip() or "N/A",
                "title": (row.get("title") or "").strip(),
                "year": (row.get("published") or "")[:4],
                "topic_tag": "",
                "licence_status": "OK",
                "licence_found": (row.get("licence_found") or "").strip(),
                "licence_evidence_url": (row.get("licence_evidence_url") or "").strip(),
                "pdf_local_path": f"data/corpus_pdfs/{arxiv_id}.pdf",
                "pdf_sha256": hashes.get(arxiv_id, (row.get("pdf_sha256") or "").strip().lower()),
                "published": (row.get("published") or "").strip(),
                "primary_category": (row.get("primary_category") or "").strip(),
                "matched_groups": (row.get("matched_groups") or "").strip(),
                "source_list": "m1_004_shortlist",
            }
        )
    for row in extra_rows:
        if (row.get("status") or "").strip().upper() != "OK":
            continue
        arxiv_id = (row.get("arxiv_id") or "").strip()
        if not arxiv_id or arxiv_id in seen:
            continue
        seen.add(arxiv_id)
        meta = screening.get(arxiv_id)
        if meta is None:
            raise ValueError(f"Extra OK paper {arxiv_id} missing from screening metadata")
        rows.append(
            {
                "corpus_id": f"C07-{arxiv_id}",
                "arxiv_id": arxiv_id,
                "doi": (row.get("doi") or "N/A").strip() or "N/A",
                "title": (meta.get("title") or row.get("title") or "").strip(),
                "year": (meta.get("published") or "")[:4],
                "topic_tag": "",
                "licence_status": "OK",
                "licence_found": (row.get("licence_found") or "").strip(),
                "licence_evidence_url": (row.get("evidence_url") or "").strip(),
                "pdf_local_path": f"data/corpus_pdfs/{arxiv_id}.pdf",
                "pdf_sha256": hashes.get(arxiv_id, ""),
                "published": (meta.get("published") or "").strip(),
                "primary_category": (meta.get("primary_category") or "").strip(),
                "matched_groups": (meta.get("matched_groups") or "").strip(),
                "source_list": "m1_005_targeted_extra",
            }
        )
    rows.sort(key=lambda r: str(r["arxiv_id"]))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shortlist", default=str(DEFAULT_SHORTLIST))
    parser.add_argument("--extra", default=str(DEFAULT_EXTRA))
    parser.add_argument("--screening", default=str(DEFAULT_SCREENING))
    parser.add_argument("--m1-004-hashes", default=str(DEFAULT_M1_004_HASHES))
    parser.add_argument("--hash-report", default=str(DEFAULT_HASH_REPORT))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--allow-missing-hashes",
        action="store_true",
        help="bootstrap mode: write manifest before PDF hashes are fetched",
    )
    args = parser.parse_args()

    shortlist_rows = _read_csv(Path(args.shortlist))
    extra_rows = _read_csv(Path(args.extra))
    screening = {r["arxiv_id"]: r for r in _read_csv(Path(args.screening)) if r.get("arxiv_id")}
    hashes = _merge_hashes(
        _hash_map_from_report(Path(args.m1_004_hashes)),
        _hash_map_from_report(Path(args.hash_report)),
    )

    rows = build_rows(shortlist_rows, extra_rows, screening, hashes)
    rows = assign_splits(rows, seed=args.seed)
    missing_hashes = [r["arxiv_id"] for r in rows if not r["pdf_sha256"]]
    if missing_hashes and not args.allow_missing_hashes:
        raise SystemExit(
            f"Missing PDF SHA-256 for {len(missing_hashes)} OK rows ({missing_hashes[:5]}); "
            "run m1/scripts/fetch_corpus_pdfs.py --update-manifest first or pass "
            "--allow-missing-hashes to bootstrap"
        )
    if not missing_hashes:
        validate_manifest(rows)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(manifest_rows_to_csv(rows), encoding="utf-8", newline="")

    summary = {
        "task": "M1-005",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": args.seed,
        "manifest_path": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/")
        if out_path.is_relative_to(REPO_ROOT)
        else str(out_path),
        "fields": MANIFEST_FIELDS,
        **manifest_summary(rows, seed=args.seed),
        "missing_sha256_ids": [r["arxiv_id"] for r in rows if not r["pdf_sha256"]],
    }
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {out_path}: rows={len(rows)} parser_test={summary['parser_test_count']} "
        f"gap_dev={summary['gap_dev_count']} gap_test={summary['gap_test_count']} "
        f"synthesis={summary['synthesis_topic_counts']} missing_sha256={len(summary['missing_sha256_ids'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
