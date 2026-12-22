"""Validate the M1-002 licence registry and write a machine-readable summary.

Usage (repo root):
    python m1/scripts/check_licence_registry.py --out results/M1-002/registry_check.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from csmc07.config import load_settings
from csmc07.licences import (
    PERMITTED_USES,
    is_paper_pdf_redistribution_permitted,
    is_use_permitted,
    load_registry,
    load_registry_document,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="results/M1-002/registry_check.json")
    args = parser.parse_args()

    doc = load_registry_document()
    reg = load_registry()
    settings = load_settings()

    unknown = sorted(k for k, v in reg.items() if v.licence_spdx == "UNKNOWN")
    known = sorted(k for k, v in reg.items() if v.licence_spdx != "UNKNOWN")
    eval_checks = {
        ds: {
            "in_registry": ds in reg,
            "licence_spdx": reg[ds].licence_spdx if ds in reg else None,
            "is_unknown": (reg[ds].licence_spdx == "UNKNOWN") if ds in reg else None,
            "evaluation_permitted": is_use_permitted(ds, "evaluation") if ds in reg else False,
        }
        for ds in settings.evaluation_datasets
    }
    papers = doc.papers
    summary = {
        "task": "M1-002",
        "registry_schema_version": doc.schema_version,
        "dataset_count": len(reg),
        "datasets": {
            d.id: {
                "licence_spdx": d.licence_spdx,
                "accessed": d.accessed.isoformat(),
                "evidence_url": d.evidence_url,
                "permits": {
                    use: is_use_permitted(d.id, use) for use in sorted(PERMITTED_USES)
                },
            }
            for d in doc.datasets
        },
        "unknown_datasets": unknown,
        "known_datasets": known,
        "paper_count": len(papers),
        "paper_pdf_redistribution": {
            p.id: is_paper_pdf_redistribution_permitted(doi=p.doi, arxiv_id=p.arxiv_id)
            for p in papers
        },
        "settings_evaluation_datasets": list(settings.evaluation_datasets),
        "evaluation_dataset_checks": eval_checks,
        "all_evaluation_datasets_known": bool(settings.evaluation_datasets)
        and all(v["evaluation_permitted"] and not v["is_unknown"] for v in eval_checks.values()),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"datasets={len(reg)} unknown={len(unknown)} known={len(known)} "
        f"papers={len(papers)} evaluation_ok={summary['all_evaluation_datasets_known']}"
    )
    return 0 if summary["all_evaluation_datasets_known"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
