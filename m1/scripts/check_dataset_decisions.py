"""Consistency check for M1-006 dataset decisions vs licence registry (no network).

Validates that:
  * every dataset id in ``m1/data/licence_registry.yaml`` appears in the
    decision summary table of ``m1/reports/DATASET_DECISIONS.md``;
  * datasets whose registry status denies evaluation are marked ``none``;
    cleared datasets are marked ``gap-eval`` or ``summarisation-eval``;
  * ``config/settings.yaml`` ``evaluation_datasets`` is a subset of the
    registry-cleared datasets and each appears in the decisions;
  * the M1-005 corpus manifest rows are all ``licence_status=OK``;
  * the M1-007 artefacts exist and agree with their summaries (LimitGen JSONL
    present; BAGELS loader gate blocked).

Writes ``results/M1-006/decisions_check.json``.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csmc07.config import load_settings
from csmc07.licences import is_use_permitted, load_registry

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DOC = REPO_ROOT / "m1" / "reports" / "DATASET_DECISIONS.md"
DEFAULT_CORPUS = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"
DEFAULT_OUT = REPO_ROOT / "results" / "M1-006" / "decisions_check.json"
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_USE_VALUES = {"summarisation-eval", "gap-eval", "none"}


def parse_decision_uses(markdown: str) -> dict[str, str]:
    """Extract ``registry/evidence id -> use`` from the §1 summary table."""
    section = markdown.split("## 1.", 1)[1].split("## 2.", 1)[0]
    uses: dict[str, str] = {}
    for line in section.splitlines():
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        id_cell, use_cell = cells[1], cells[2]
        ids = _BACKTICK_RE.findall(id_cell)
        use_match = _BACKTICK_RE.findall(use_cell)
        if not ids or not use_match:
            continue
        use = use_match[0]
        if use not in _USE_VALUES:
            raise ValueError(f"Unexpected use token {use!r} in decisions row: {line}")
        # Keep canonical id tokens; skip parenthetical file-path references.
        for raw_id in ids:
            if "/" in raw_id or raw_id.endswith(".csv") or raw_id.endswith(".json"):
                continue
            if raw_id in uses:
                raise ValueError(f"Duplicate decisions row for id {raw_id!r}")
            uses[raw_id] = use
    return uses


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doc", default=str(DEFAULT_DOC))
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    doc_path = Path(args.doc)
    doc = doc_path.read_text(encoding="utf-8")
    uses = parse_decision_uses(doc)
    registry = load_registry()
    settings = load_settings()

    errors: list[str] = []
    dataset_checks: dict[str, Any] = {}
    for dataset_id, entry in sorted(registry.items()):
        permitted = is_use_permitted(dataset_id, "evaluation")
        doc_use = uses.get(dataset_id)
        if doc_use is None:
            errors.append(f"{dataset_id}: missing from DATASET_DECISIONS.md summary table")
            continue
        if not permitted and doc_use != "none":
            errors.append(f"{dataset_id}: registry licence {entry.licence_spdx} denies use but doc says {doc_use!r}")
        if permitted and doc_use == "none":
            errors.append(f"{dataset_id}: registry permits evaluation but doc says 'none'")
        if not permitted and dataset_id in settings.evaluation_datasets:
            errors.append(f"{dataset_id}: listed in settings.evaluation_datasets without licence")
        dataset_checks[dataset_id] = {
            "licence_spdx": entry.licence_spdx,
            "registry_permits_evaluation": permitted,
            "decision_use": doc_use,
            "in_settings_evaluation_datasets": dataset_id in settings.evaluation_datasets,
        }

    for ds in settings.evaluation_datasets:
        if ds not in registry:
            errors.append(f"settings.evaluation_datasets entry {ds!r} missing from registry")
        elif ds not in uses:
            errors.append(f"settings.evaluation_datasets entry {ds!r} missing from decisions doc")

    if not any(v == "none" or v.startswith(("gap-eval", "summarisation-eval")) for v in uses.values()):
        errors.append("no decisions parsed from DATASET_DECISIONS.md")

    with Path(args.corpus).open(encoding="utf-8", newline="") as fh:
        corpus_rows = list(csv.DictReader(fh))
    non_ok = sorted({r.get("licence_status", "") for r in corpus_rows} - {"OK"})
    if non_ok:
        errors.append(f"corpus menu contains non-OK licence_status values: {non_ok}")
    corpus_summary = {
        "rows": len(corpus_rows),
        "licence_status_counts": {
            status: sum(1 for r in corpus_rows if r.get("licence_status") == status)
            for status in sorted({r.get("licence_status", "") for r in corpus_rows})
        },
    }

    m1_007_summary_path = REPO_ROOT / "results" / "M1-007" / "external_eval_summary.json"
    bagels_summary_path = REPO_ROOT / "results" / "M1-007" / "bagels_split_summary.json"
    m1_007 = {
        "limitgen_jsonl_exists": (REPO_ROOT / "m1" / "data" / "external_limitations_eval.jsonl").exists(),
        "limitgen_summary_exists": m1_007_summary_path.exists(),
        "bagels_manifest_exists": (REPO_ROOT / "m1" / "data" / "bagels_split_manifest.csv").exists(),
        "bagels_summary_exists": bagels_summary_path.exists(),
    }
    if m1_007_summary_path.exists():
        lg = json.loads(m1_007_summary_path.read_text(encoding="utf-8"))
        m1_007["limitgen_items_total"] = lg.get("items_total")
        m1_007["limitgen_licence"] = lg.get("licence")
        if lg.get("licence") != "CC-BY-4.0":
            errors.append(f"LimitGen summary licence is {lg.get('licence')!r}, expected CC-BY-4.0")
    if bagels_summary_path.exists():
        bg = json.loads(bagels_summary_path.read_text(encoding="utf-8"))
        m1_007["bagels_gate_blocked"] = bg.get("loader_gate", {}).get("blocked")
        m1_007["bagels_content_downloaded"] = bg.get("content_downloaded")
        if bg.get("loader_gate", {}).get("blocked") is not True:
            errors.append("BAGELS loader gate is expected to be blocked (PENDING-EXTERNAL)")
        if bg.get("content_downloaded") is not False:
            errors.append("BAGELS summary must state content_downloaded=false")
    if not all(m1_007[k] for k in ("limitgen_jsonl_exists", "limitgen_summary_exists", "bagels_manifest_exists", "bagels_summary_exists")):
        errors.append("M1-007 artefacts missing")

    report = {
        "task": "M1-006",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "doc": str(doc_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "registry_datasets": sorted(registry),
        "decisions_parsed": uses,
        "settings_evaluation_datasets": settings.evaluation_datasets,
        "dataset_checks": dataset_checks,
        "corpus_manifest": corpus_summary,
        "m1_007": m1_007,
        "error_count": len(errors),
        "errors": errors,
        "passed": not errors,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"registry_datasets={len(registry)} decisions={len(uses)} "
        f"corpus_rows={len(corpus_rows)} errors={len(errors)} passed={not errors}"
    )
    for error in errors:
        print(f"ERROR: {error}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
