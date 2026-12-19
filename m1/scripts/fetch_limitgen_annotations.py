"""Fetch LimitGen annotation files (pinned revision) into the ignored cache.

Only the licence-cleared LimitGen dataset (CC-BY-4.0 per arXiv:2507.02694 p. 10,
``m1/data/licence_registry.yaml``) is downloaded, and only the small annotation
files needed for M1-007/BL-011 external evaluation:

    syn/sections/<11 categories>.json
    human/classified_limitations.json

Files are written under ``data/limitgen/`` (ignored, never committed); a tracked
manifest of names, sizes and SHA-256 hashes is written to
``m1/data/limitgen_source_manifest.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csmc07.data.limitgen import (
    DEFAULT_REVISION,
    LICENCE,
    LICENCE_EVIDENCE_URL,
    SYN_CATEGORIES,
    ensure_limitgen_permitted,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "limitgen"
DEFAULT_MANIFEST = REPO_ROOT / "m1" / "data" / "limitgen_source_manifest.json"
USER_AGENT = "csmc07-m1-007/1.0 (mailto:csm-c07@example.edu)"


def source_url(rel_path: str, revision: str) -> str:
    return f"https://huggingface.co/datasets/yale-nlp/LimitGen/resolve/{revision}/{rel_path}"


def download_file(url: str, timeout: int = 120, retries: int = 3) -> bytes:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Failed to download {url}: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument("--sleep", type=float, default=0.5)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_limitgen_permitted("evaluation")
    out_dir = Path(args.out_dir)
    rel_paths = [f"syn/sections/{category}.json" for category in SYN_CATEGORIES] + [
        "human/classified_limitations.json"
    ]
    files: list[dict[str, Any]] = []
    console: list[str] = []
    for index, rel in enumerate(rel_paths):
        dest = out_dir / rel
        url = source_url(rel, args.revision)
        data: bytes | None = None
        fetched = False
        if dest.exists() and not args.force:
            try:
                existing = dest.read_bytes()
                json.loads(existing.decode("utf-8"))
                data = existing
            except (ValueError, UnicodeDecodeError):
                data = None
        if data is None:
            data = download_file(url)
            json.loads(data.decode("utf-8"))  # verify JSON before caching
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            fetched = True
        sha = hashlib.sha256(data).hexdigest()
        files.append(
            {
                "path": rel,
                "source_url": url,
                "sha256": sha,
                "bytes": len(data),
                "fetched_this_run": fetched,
            }
        )
        line = f"[{index + 1}/{len(rel_paths)}] {rel}: bytes={len(data)} sha256={sha[:16]} {'(downloaded)' if fetched else '(cached)'}"
        console.append(line)
        print(line)
        if fetched and index + 1 < len(rel_paths) and args.sleep > 0:
            time.sleep(args.sleep)

    manifest = {
        "dataset_id": "yale-nlp/LimitGen",
        "revision": args.revision,
        "licence": LICENCE,
        "licence_evidence_url": LICENCE_EVIDENCE_URL,
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "local_cache_dir": "data/limitgen (ignored, never committed)",
        "file_count": len(files),
        "files": files,
    }
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log_path = REPO_ROOT / "results" / "M1-007" / "fetch_limitgen_console.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(console) + "\n", encoding="utf-8")
    print(f"wrote {manifest_path} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
