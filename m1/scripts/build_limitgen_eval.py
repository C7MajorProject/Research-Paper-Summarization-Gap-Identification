"""Build the licence-checked LimitGen external limitation-evaluation set (M1-007).

Reads the pinned LimitGen annotation files from the ignored local cache
(``data/limitgen/``, populated by ``m1/scripts/fetch_limitgen_annotations.py``)
and writes:

    * ``m1/data/limitgen_split_manifest.csv`` — per-subset deterministic
      dev/test paper split (seed 42, hash-ranked alternating).
    * ``m1/data/external_limitations_eval.jsonl`` — one JSON object per
      limitation comment/annotation with at least
      ``{text, source_dataset, mapped_label|null}``.
    * ``results/M1-007/external_eval_summary.json`` — counts by subset,
      split, source category and mapped label, mapped-label coverage,
      SHA-256 digests and licence/revision provenance.

The script fails closed: :func:`csmc07.data.limitgen.ensure_limitgen_permitted`
raises :class:`DatasetLicenceError` if the registry no longer permits
``evaluation`` use, and no output is written in that case.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csmc07.data.limitgen import (
    DEFAULT_REVISION,
    LICENCE,
    LICENCE_EVIDENCE_URL,
    build_items,
    build_split_manifest_rows,
    ensure_limitgen_permitted,
    read_human_annotations,
    read_split_manifest,
    read_syn_annotations,
    write_split_manifest,
)
from csmc07.data.splits import DEFAULT_SEED

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_DIR = REPO_ROOT / "data" / "limitgen"
DEFAULT_SPLIT_MANIFEST = REPO_ROOT / "m1" / "data" / "limitgen_split_manifest.csv"
DEFAULT_EVAL_JSONL = REPO_ROOT / "m1" / "data" / "external_limitations_eval.jsonl"
DEFAULT_SUMMARY = REPO_ROOT / "results" / "M1-007" / "external_eval_summary.json"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _jsonl_line(item: dict[str, Any]) -> str:
    return json.dumps(item, ensure_ascii=False, sort_keys=False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    parser.add_argument("--split-manifest", default=str(DEFAULT_SPLIT_MANIFEST))
    parser.add_argument("--jsonl", default=str(DEFAULT_EVAL_JSONL))
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    args = parser.parse_args()

    ensure_limitgen_permitted("evaluation")

    cache_dir = Path(args.cache_dir)
    split_manifest_path = Path(args.split_manifest)
    jsonl_path = Path(args.jsonl)

    split_rows = build_split_manifest_rows(cache_dir, seed=args.seed, revision=args.revision)
    write_split_manifest(split_rows, split_manifest_path)
    splits = read_split_manifest(split_manifest_path)

    syn = read_syn_annotations(cache_dir)
    human = read_human_annotations(cache_dir)
    items, stats = build_items(syn, human, splits, revision=args.revision)

    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as fh:
        for item in items:
            fh.write(_jsonl_line(item.model_dump()) + "\n")

    split_counts = Counter(f"{row.subset}:{row.split}" for row in split_rows)
    item_split_counts = Counter(f"{item.subset}:{item.split}" for item in items)
    category_counts = Counter(f"{item.subset}:{item.source_category}" for item in items)
    label_counts = Counter(
        f"{item.subset}:{'NULL' if item.mapped_label is None else item.mapped_label}" for item in items
    )
    syn_items = [item for item in items if item.subset == "syn"]
    human_items = [item for item in items if item.subset == "human"]

    def _coverage(subset_items: list[Any]) -> dict[str, Any]:
        mapped = sum(1 for item in subset_items if item.mapped_label is not None)
        return {
            "items": len(subset_items),
            "mapped": mapped,
            "null": len(subset_items) - mapped,
            "mapped_fraction": (mapped / len(subset_items)) if subset_items else 0.0,
        }

    summary = {
        "task": "M1-007",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_id": "yale-nlp/LimitGen",
        "source_revision": args.revision,
        "licence": LICENCE,
        "licence_evidence_url": LICENCE_EVIDENCE_URL,
        "licence_check": "ensure_limitgen_permitted('evaluation') passed via m1/data/licence_registry.yaml",
        "seed": args.seed,
        "split_method": "sha256(f'{seed}:limitgen:{subset}:{paper_id}') hash-ranked alternating dev/test per subset",
        "split_manifest_path": "m1/data/limitgen_split_manifest.csv",
        "split_manifest_sha256": _sha256_file(split_manifest_path),
        "split_paper_counts": dict(sorted(split_counts.items())),
        "split_papers_total": len(split_rows),
        "jsonl_path": "m1/data/external_limitations_eval.jsonl",
        "jsonl_sha256": _sha256_file(jsonl_path),
        "jsonl_bytes": jsonl_path.stat().st_size,
        "items_total": len(items),
        "item_counts_by_subset_split": dict(sorted(item_split_counts.items())),
        "item_counts_by_category": dict(sorted(category_counts.items())),
        "item_counts_by_mapped_label": dict(sorted(label_counts.items())),
        "mapping_coverage": {
            "syn": _coverage(syn_items),
            "human": _coverage(human_items),
        },
        "stats": stats,
        "required_fields": ["text", "source_dataset", "mapped_label"],
        "extra_fields": [
            "mapped_discourse",
            "subset",
            "source_id",
            "source_category",
            "split",
            "mapping_note",
            "source_revision",
            "context",
            "source_file",
        ],
        "null_label_policy": (
            "mapped_label is null where the source category is ambiguous under "
            "m0/GAP_DEFINITION.md (LimitGen-Syn review/citation/description; "
            "LimitGen-Human experimental design); never guessed."
        ),
        "bagels_status": "PENDING-EXTERNAL (licence UNKNOWN; no BAGELS content downloaded or included)",
    }
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"wrote {split_manifest_path.name}: papers={len(split_rows)} {dict(sorted(split_counts.items()))}"
    )
    print(
        f"wrote {jsonl_path.name}: items={len(items)} syn={stats['syn_annotations_read']} "
        f"(built {len(syn_items)}) human_comments={stats['human_comments_read']} "
        f"(built {len(human_items)}) skipped_empty_syn={stats['skipped_empty_syn']}"
    )
    print(
        f"mapping coverage: syn={summary['mapping_coverage']['syn']['mapped']}/{summary['mapping_coverage']['syn']['items']} "
        f"human={summary['mapping_coverage']['human']['mapped']}/{summary['mapping_coverage']['human']['items']}"
    )
    print(f"sha256 jsonl={summary['jsonl_sha256']} split_manifest={summary['split_manifest_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
