"""Build the ID-level BAGELS split manifest (M1-007, no content download).

BAGELS (``IbrahimAlAzhar/limitation-generation-dataset-bagels``) has **no
established dataset licence** (registry status UNKNOWN; HF metadata
``license:other`` with no terms; paper states no dataset licence; GitHub
LICENSE API 404).  The loader therefore fails closed with
:class:`DatasetLicenceError` (PENDING-EXTERNAL).

This script only lists public repository paths at the pinned revision via the
Hugging Face API — **no JSON record content is downloaded or cached** — and
writes a deterministic dev/test split manifest keyed by ``item_id`` (relative
path) so the split is ready if a human clears the licence later.

Outputs:
    * ``m1/data/bagels_split_manifest.csv``
    * ``results/M1-007/bagels_split_summary.json``
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csmc07.data import DatasetLicenceError
from csmc07.data.bagels import (
    BAGELS_FOLDERS,
    DATASET_ID,
    DEFAULT_REVISION,
    LICENCE_STATUS,
    build_split_manifest_rows,
    ensure_bagels_permitted,
    read_split_manifest,
    validate_split_manifest_rows,
    write_split_manifest,
)
from csmc07.data.splits import DEFAULT_SEED

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "m1" / "data" / "bagels_split_manifest.csv"
DEFAULT_SUMMARY = REPO_ROOT / "results" / "M1-007" / "bagels_split_summary.json"
USER_AGENT = "csmc07-m1-007/1.0 (mailto:csm-c07@example.edu)"
_NEXT_LINK_RE = re.compile(r'<([^>]+)>;\s*rel="next"')


def list_repo_files(repo_id: str, revision: str, *,
                    timeout: int = 120, retries: int = 3) -> list[str]:
    """List repository file paths via the public HF API (metadata only, paginated)."""
    url = f"https://huggingface.co/api/datasets/{repo_id}/tree/{revision}?recursive=true"
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            paths: list[str] = []
            next_url: str | None = url
            pages = 0
            while next_url:
                pages += 1
                if pages > 200:
                    raise ValueError("HF tree API pagination exceeded 200 pages")
                req = urllib.request.Request(next_url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    payload = json.load(resp)
                    link = resp.headers.get("Link", "")
                if not isinstance(payload, list):
                    raise ValueError("HF tree API returned a non-list payload")
                for entry in payload:
                    if not isinstance(entry, dict) or entry.get("type") != "file":
                        continue
                    path = str(entry.get("path") or "").strip()
                    if path:
                        paths.append(path)
                match = _NEXT_LINK_RE.search(link or "")
                next_url = match.group(1) if match else None
            if not paths:
                raise ValueError("HF tree API returned zero files")
            return sorted(set(paths))
        except Exception as exc:  # noqa: BLE001 - retry all network/parse errors
            last_error = exc
            if attempt + 1 < retries:
                import time

                time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Failed to list {repo_id}@{revision}: {last_error}")


def bagels_json_items(files: list[str]) -> list[tuple[str, str]]:
    """Return ``(item_id, folder)`` for every JSON file inside a known folder."""
    items: list[tuple[str, str]] = []
    for path in files:
        if "/" not in path or not path.lower().endswith(".json"):
            continue
        folder = path.split("/", 1)[0]
        if folder not in BAGELS_FOLDERS:
            raise ValueError(f"Unexpected BAGELS folder {folder!r} for path {path!r}")
        items.append((path, folder))
    if not items:
        raise ValueError("No BAGELS JSON files found in listing")
    return sorted(set(items))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY))
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    # Prove the licence gate is fail-closed (expected: DatasetLicenceError).
    gate_blocked = False
    gate_message = ""
    try:
        ensure_bagels_permitted("evaluation")
    except DatasetLicenceError as exc:
        gate_blocked = True
        gate_message = str(exc)

    listing = list_repo_files(DATASET_ID, args.revision)
    all_folder_counts = Counter(p.split("/", 1)[0] for p in listing if "/" in p)
    root_files = sorted(p for p in listing if "/" not in p)
    pairs = bagels_json_items(listing)

    rows = build_split_manifest_rows(pairs, seed=args.seed, revision=args.revision)
    validate_split_manifest_rows(rows)
    manifest_path = Path(args.manifest)
    write_split_manifest(rows, manifest_path)
    reloaded = read_split_manifest(manifest_path)
    assert len(reloaded) == len(rows)

    splits_by_folder: dict[str, Counter[str]] = {}
    for row in rows:
        splits_by_folder.setdefault(row.folder, Counter())[row.split] += 1
    split_totals = Counter(row.split for row in rows)

    summary: dict[str, Any] = {
        "task": "M1-007",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_id": DATASET_ID,
        "source_revision": args.revision,
        "licence_status": LICENCE_STATUS,
        "content_downloaded": False,
        "listing_source": f"https://huggingface.co/api/datasets/{DATASET_ID}/tree/{args.revision}?recursive=true",
        "listing_files_total": len(listing),
        "listing_root_files": root_files,
        "listing_folder_counts": dict(sorted(all_folder_counts.items())),
        "json_items_considered": len(pairs),
        "json_items_excluded_non_folder_or_non_json": len(listing) - len(pairs),
        "seed": args.seed,
        "split_method": "sha256(f'{seed}:bagels:{item_id}') hash-ranked alternating dev/test",
        "manifest_path": "m1/data/bagels_split_manifest.csv",
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "split_counts": {"dev": split_totals.get("dev", 0), "test": split_totals.get("test", 0)},
        "split_counts_by_folder": {
            folder: {"dev": counts.get("dev", 0), "test": counts.get("test", 0)}
            for folder, counts in sorted(splits_by_folder.items())
        },
        "loader_gate": {
            "blocked": gate_blocked,
            "error_type": "DatasetLicenceError" if gate_blocked else None,
            "message": gate_message,
        },
        "decision": (
            "PENDING-EXTERNAL: BAGELS cannot supply limitation text until a human "
            "records an established licence permitting the intended use in "
            "m1/data/licence_registry.yaml. No content was downloaded; only the "
            "ID-level split manifest is committed."
        ),
    }
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"listing files={len(listing)} root={len(root_files)} json_items={len(pairs)}")
    print(f"folders={dict(sorted(all_folder_counts.items()))}")
    print(f"split dev={split_totals.get('dev', 0)} test={split_totals.get('test', 0)}")
    print(f"loader gate blocked={gate_blocked}")
    print(f"wrote {manifest_path} and {summary_path}")
    return 0 if gate_blocked else 1


if __name__ == "__main__":
    raise SystemExit(main())
