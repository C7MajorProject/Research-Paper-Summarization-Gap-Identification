"""Verify the M1-008 closure report and all M1 requirement evidence.

The script reads only tracked files and saved evidence under ``results/`` (no
network), cross-checks the M1 closure claims and writes a machine-readable
report to ``results/M1-008/closure_validation.json``.  Exit status is non-zero
on any failed check.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from csmc07.config import load_settings  # noqa: E402
from csmc07.data.recent import (  # noqa: E402
    ContaminationGateError,
    contamination_validity_status,
    require_full_contamination_validity,
)
from csmc07.licences import load_registry  # noqa: E402
from csmc07.targets import load_targets  # noqa: E402

CLOSURE_REPORT = "m1/reports/M1_CLOSURE.md"
TARGETS_PATH = "config/m3/targets.yaml"
TARGETS_SHA256 = "42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad"
REQUIRED_REPORT_TOKENS = [
    "M1-R1",
    "M1-R2",
    "M1-R3",
    "M1-R4",
    "M1-R5",
    "M1-R6",
    "1.1",
    "1.2",
    "1.3",
    "1.4",
    "1.5",
    "Deliverable: protocol + data cards",
    "PENDING-EXTERNAL",
    "PENDING-HUMAN",
    "VALIDATED",
    "## 5. Mismatches and defects found",
    "## 6. Open human items and blockers before M2/M3 integration",
    "## 7. Artefact index",
]
REQUIREMENTS = {
    "M1-R1": {
        "official": "1.1 arXiv/PubMed long-summarisation subset",
        "recorded_state": "PENDING-EXTERNAL (decision/card complete; content blocked)",
        "evidence": [
            "m1/reports/DATASET_DECISIONS.md",
            "m1/data_cards/arxiv_pubmed_subset.md",
            "results/M1-002/registry_check.json",
            "results/M1-011/cards_summary.json",
        ],
        "pending": "Dataset-level licence UNKNOWN for arxiv and pubmed; active sizes 0/0/0; no content downloaded.",
    },
    "M1-R2": {
        "official": "1.2 SciTLDR, Multi-XScience",
        "recorded_state": "PENDING-EXTERNAL (decisions/cards complete; content blocked)",
        "evidence": [
            "m1/reports/DATASET_DECISIONS.md",
            "m1/data_cards/scitldr.md",
            "m1/data_cards/multixscience.md",
            "results/M1-001/external_checks.json",
            "results/M1-002/registry_check.json",
        ],
        "pending": "Dataset-level licence UNKNOWN for both datasets; active sizes 0/0/0; no content downloaded.",
    },
    "M1-R3": {
        "official": "1.3 BAGELS and LimitGen splits",
        "recorded_state": "TESTED (LimitGen) / PENDING-EXTERNAL (BAGELS content)",
        "evidence": [
            "m1/reports/M1_007_GAP_EVAL_DECISION.md",
            "m1/LABEL_MAPPING.md",
            "m1/data_cards/limitgen.md",
            "m1/data_cards/bagels.md",
            "results/M1-007/external_eval_summary.json",
            "results/M1-007/bagels_split_summary.json",
        ],
        "pending": "BAGELS dataset licence UNKNOWN/PENDING-EXTERNAL; loader fails closed; only ID-only manifest (13,986 IDs) exists.",
    },
    "M1-R4": {
        "official": "1.4 Recent-paper test set with contamination control",
        "recorded_state": "TESTED (local validation complete; full contamination validity PENDING-EXTERNAL Q-07)",
        "evidence": [
            "m1/reports/CONTAMINATION_CONTROL.md",
            "m1/data_cards/recent_test.md",
            "m1/data/recent_test_set.csv",
            "results/M1-009/summary.json",
            "results/M1-009/validation_report.json",
            "results/M1-009/final_audit.json",
            "results/M1-009/contamination_check.json",
        ],
        "pending": "Q-07 Ollama tag/cutoff unresolved: valid_for_all_evaluated_models=false; contamination gate PARTIAL; M3-112 full claim blocked; local checks cannot exclude closed-model/closed-corpus contamination.",
    },
    "M1-R5": {
        "official": "1.5 Numeric targets",
        "recorded_state": "FROZEN and TESTED (approval PENDING-EXTERNAL Q-09)",
        "evidence": [
            "m1/reports/PROTOCOL.md",
            "config/m3/targets.yaml",
            "results/M1-010/protocol_validation.json",
            "results/M1-010/validation_console.txt",
        ],
        "pending": "Q-09 approvals blank; Q-10 budget proposed 61.0 GPU-h not approved (0.0 active); Q-06b fine-tune checkpoints unresolved; no pilot CI.",
    },
    "M1-R6": {
        "official": "Deliverable: protocol + data cards",
        "recorded_state": "TESTED",
        "evidence": [
            "m1/reports/PROTOCOL.md",
            "m1/data_cards/arxiv_pubmed_subset.md",
            "m1/data_cards/scitldr.md",
            "m1/data_cards/multixscience.md",
            "m1/data_cards/bagels.md",
            "m1/data_cards/limitgen.md",
            "m1/data_cards/recent_test.md",
            "m1/scripts/make_data_cards.py",
            "m1/data/licence_registry.yaml",
            "results/M1-011/cards_summary.json",
            "results/M1-002/registry_check.json",
        ],
        "pending": "No team or guide approval claimed; registry review for five UNKNOWN datasets PENDING-EXTERNAL/PENDING-HUMAN.",
    },
}
ARTEFACT_INDEX = [
    ("m1/reports/M1_CLOSURE.md", "M1-008 closure report (this report)"),
    ("m1/scripts/check_m1_closure.py", "M1-008 closure verification script"),
    ("tests/unit/test_m1_closure.py", "M1-008 closure tests"),
    ("m1/reports/M1_AUDIT.md", "M1-001 re-audit report"),
    ("m1/reports/DATASET_DECISIONS.md", "M1-006 dataset decision record"),
    ("m1/reports/M1_007_GAP_EVAL_DECISION.md", "M1-007 LimitGen/BAGELS decision"),
    ("m1/reports/CONTAMINATION_CONTROL.md", "M1-009 recent-test contamination report"),
    ("m1/reports/PROTOCOL.md", "M1-010 frozen protocol report"),
    ("m1/reports/M1_SHORTLIST_APPROVAL.md", "M1-004 shortlist approval record (PENDING-HUMAN)"),
    ("m1/LABEL_MAPPING.md", "M1-007 canonical gap-label mapping"),
    ("m1/data_cards/arxiv_pubmed_subset.md", "M1-011 data card"),
    ("m1/data_cards/scitldr.md", "M1-011 data card"),
    ("m1/data_cards/multixscience.md", "M1-011 data card"),
    ("m1/data_cards/bagels.md", "M1-011 data card"),
    ("m1/data_cards/limitgen.md", "M1-011 data card"),
    ("m1/data_cards/recent_test.md", "M1-011 data card"),
    ("m1/data/licence_registry.yaml", "M1-002 dataset/paper licence registry"),
    ("m1/data/shortlist_licence_check.csv", "M1-003 30-row shortlist licence check"),
    ("m1/data/shortlist_final.csv", "M1-004 full-text shortlist inspection"),
    ("m1/data/corpus_manifest.csv", "M1-005 frozen seed corpus manifest"),
    ("m1/data/limitgen_source_manifest.json", "M1-007 LimitGen source manifest"),
    ("m1/data/limitgen_split_manifest.csv", "M1-007 LimitGen paper split manifest"),
    ("m1/data/external_limitations_eval.jsonl", "M1-007 LimitGen eval items (7,046)"),
    ("m1/data/bagels_split_manifest.csv", "M1-007 BAGELS ID-only split manifest"),
    ("m1/data/model_cutoff_sources.yaml", "M1-009 model cutoff source config"),
    ("m1/data/recent_test_set.csv", "M1-009 recent-paper test set (50 rows)"),
    ("config/m3/targets.yaml", "M1-010 frozen protocol targets"),
    ("src/csmc07/licences.py", "M1-002 programme licence gate"),
    ("src/csmc07/manifest.py", "M1-005 manifest validator"),
    ("src/csmc07/targets.py", "M1-010 targets loader"),
    ("src/csmc07/data/bagels.py", "M1-007 BAGELS fail-closed loader"),
    ("src/csmc07/data/limitgen.py", "M1-007 LimitGen loader"),
    ("src/csmc07/data/recent.py", "M1-009 recent test/contamination gate"),
    ("src/csmc07/data/mapping.py", "M1-007 label mapping helpers"),
    ("m1/scripts/make_data_cards.py", "M1-011 deterministic data-card generator"),
    ("m1/scripts/validate_protocol.py", "M1-010 protocol validator"),
    ("m1/scripts/audit_m1_009.py", "M1-009 final audit script"),
    ("results/M1-001/claims_check.json", "M1-001 claim check (28 claims)"),
    ("results/M1-001/external_checks.json", "M1-001 live HF metadata check"),
    ("results/M1-002/registry_check.json", "M1-002 registry check evidence"),
    ("results/M1-003/summary.json", "M1-003 licence check summary"),
    ("results/M1-004/summary.json", "M1-004 full-text summary"),
    ("results/M1-005/manifest_summary.json", "M1-005 manifest summary"),
    ("results/M1-006/decisions_check.json", "M1-006 decision consistency check"),
    ("results/M1-007/external_eval_summary.json", "M1-007 LimitGen eval summary"),
    ("results/M1-007/bagels_split_summary.json", "M1-007 BAGELS summary"),
    ("results/M1-009/summary.json", "M1-009 recent-test summary"),
    ("results/M1-009/validation_report.json", "M1-009 validator report (45 checks)"),
    ("results/M1-009/final_audit.json", "M1-009 final audit (6 checks)"),
    ("results/M1-009/contamination_check.json", "M1-009 contamination evidence"),
    ("results/M1-010/protocol_validation.json", "M1-010 protocol validation (13 checks)"),
    ("results/M1-011/cards_summary.json", "M1-011 generated cards summary"),
    ("results/M1-011/check_console.txt", "M1-011 --check console log"),
    ("results/M1-011/generate_console.txt", "M1-011 generation console log"),
    ("tests/unit/test_licences.py", "M1-002 tests"),
    ("tests/unit/test_manifest.py", "M1-005 tests"),
    ("tests/unit/test_data_limitgen.py", "M1-007 LimitGen tests"),
    ("tests/unit/test_data_bagels.py", "M1-007 BAGELS tests"),
    ("tests/unit/test_data_recent.py", "M1-009 recent-test tests"),
    ("tests/unit/test_targets.py", "M1-010 targets tests"),
    ("tests/unit/test_data_cards.py", "M1-011 data-card tests"),
]
BLOCKERS = {
    "Q-03": "PR #1 / branch handling unresolved (docs/PLAN_DELTAS.md D-01); do not merge PR #1 or copy M5 code without team direction.",
    "Q-05": "Base paper recommendation BAGELS awaits guide confirmation (STATUS.md M0-005, PENDING-HUMAN).",
    "Q-06b": "Fine-tune mode/checkpoints unresolved; M3-104 must freeze config/m3/protocol.yaml and tag protocol-v1 with guide OK.",
    "Q-07": "Ollama model tag/cutoff unresolved; valid_for_all_evaluated_models=false; recent-test contamination gate PARTIAL and M3-112 full claim blocked.",
    "Q-09": "Numeric targets approval PENDING-EXTERNAL; approval fields blank/null; H1-H5 are proposed hypotheses (NOT_RUN), not approved outcomes.",
    "Q-10": "GPU/Colab/Kaggle budget unresolved; proposed 61.0 GPU-h cap not approved; 0.0 active GPU-h; laptop has no GPU.",
    "licences": "Dataset-level licence UNKNOWN for arxiv, pubmed, scitldr, multixscience, bagels (PENDING-EXTERNAL); only limitgen CC-BY-4.0 cleared; recent_test/own_corpus per-paper OK only.",
    "shortlist": "M1-004 shortlist approval PENDING-HUMAN (all 30 rows approved_by/approval_date=PENDING-HUMAN; 6 provisional Y); no approval claimed.",
    "M1-006": "Dataset decision record DATASET_DECISIONS.md human sign-off blank/PENDING-HUMAN.",
    "recent_test_handoff": "Before M3 fine-tuning, re-run identity + substantive 8-gram overlap checks against every M3 train/val manifest; local M1 checks cannot exclude closed-model/closed-corpus contamination.",
    "CI_width": "No pilot run: pilot_run_exists=false, empirical_half_width=null, PENDING-EXTERNAL; analytic grid only.",
    "M2-022/023": "Live GROBID TEI run PENDING-EXTERNAL (Docker daemon not running; run bash scripts/start_grobid.sh then python scripts/run_grobid_fixtures.py).",
    "M2-031": "papermage mandatory adapter/comparison not yet implemented/run; must appear as third parser column or document exact install blocker.",
    "M2-semanticscholar": "Semantic Scholar live access returned HTTP 429 unauthenticated (docs/PLAN_DELTAS.md D-04); live smoke run PENDING-EXTERNAL pending API key/rate limit.",
}


def canonical_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def sha256_path(path: Path) -> str:
    return hashlib.sha256(canonical_bytes(path)).hexdigest()


def load_json(rel: str) -> Any:
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


def read_csv(rel: str) -> list[dict[str, str]]:
    with (REPO_ROOT / rel).open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "results" / "M1-008",
        help="directory for closure_validation.json",
    )
    args = parser.parse_args(argv)
    out_dir = args.out_dir.resolve()

    checks: list[dict[str, Any]] = []

    def record(name: str, condition: bool, detail: Any = None) -> None:
        checks.append({"name": name, "passed": bool(condition), "detail": detail})

    # 1. Required files / artefact index.
    missing = [
        path for path, _role in ARTEFACT_INDEX if not (REPO_ROOT / path).is_file()
    ]
    record(
        "required_artefacts_exist",
        not missing and (REPO_ROOT / CLOSURE_REPORT).is_file(),
        {"checked": len(ARTEFACT_INDEX) + 1, "missing": missing},
    )

    # 2. Closure report content and traceability markers.
    report_path = REPO_ROOT / CLOSURE_REPORT
    report_text = report_path.read_text(encoding="utf-8") if report_path.is_file() else ""
    missing_tokens = [tok for tok in REQUIRED_REPORT_TOKENS if tok not in report_text]
    missing_index_paths = [
        path for path, _role in ARTEFACT_INDEX if path not in report_text
    ]
    output_paths = [
        "results/M1-008/closure_validation.json",
        "results/M1-008/verification_console.txt",
        "results/M1-008/test_log.txt",
    ]
    missing_outputs_in_report = [p for p in output_paths if p not in report_text]
    approval_markers_ok = (
        "no claim of approval" in report_text.lower()
        or "not an approval" in report_text.lower()
        or "no approval" in report_text.lower()
    )
    record(
        "closure_report_has_requirements_and_artefact_index",
        not missing_tokens and not missing_index_paths and not missing_outputs_in_report and approval_markers_ok,
        {
            "report": CLOSURE_REPORT,
            "missing_tokens": missing_tokens,
            "missing_artefact_paths": missing_index_paths,
            "missing_output_paths": missing_outputs_in_report,
            "no_approval_claim_marker": approval_markers_ok,
        },
    )

    # 3. Licence registry and settings fail-closed consistency.
    registry = load_registry(REPO_ROOT / "m1" / "data" / "licence_registry.yaml")
    registry_check = load_json("results/M1-002/registry_check.json")
    settings = load_settings()
    unknown = sorted(registry_check.get("unknown_datasets", []))
    expected_unknown = ["arxiv", "bagels", "multixscience", "pubmed", "scitldr"]
    record(
        "registry_matches_fail_closed_decisions",
        sorted(registry) == ["arxiv", "bagels", "limitgen", "multixscience", "pubmed", "scitldr"]
        and registry_check.get("dataset_count") == 6
        and registry_check.get("paper_count") == 8
        and unknown == expected_unknown
        and registry_check.get("known_datasets") == ["limitgen"]
        and registry["limitgen"].licence_spdx == "CC-BY-4.0"
        and all(registry[key].licence_spdx == "UNKNOWN" for key in expected_unknown)
        and registry_check["datasets"]["limitgen"]["licence_spdx"] == "CC-BY-4.0"
        and all(
            registry_check["datasets"][key]["permits"]["evaluation"] is False
            for key in expected_unknown
        )
        and registry_check["datasets"]["limitgen"]["permits"]["evaluation"] is True
        and list(settings.evaluation_datasets) == ["limitgen"],
        {
            "registry_ids": sorted(registry),
            "unknown_datasets": unknown,
            "known_datasets": registry_check.get("known_datasets"),
            "evaluation_datasets": list(settings.evaluation_datasets),
        },
    )

    # 4. M1-006 decisions check.
    decisions = load_json("results/M1-006/decisions_check.json")
    record(
        "decisions_check_m1_006_passes",
        decisions.get("passed") is True
        and decisions.get("error_count") == 0
        and decisions.get("errors") == []
        and decisions.get("decisions_parsed", {}).get("limitgen") == "gap-eval"
        and all(
            decisions.get("decisions_parsed", {}).get(key) == "none"
            for key in ("arxiv", "pubmed", "scitldr", "multixscience", "bagels")
        ),
        {
            "passed": decisions.get("passed"),
            "error_count": decisions.get("error_count"),
            "decisions_parsed": decisions.get("decisions_parsed"),
        },
    )

    # 5. Seed corpus manifest.
    corpus = read_csv("m1/data/corpus_manifest.csv")
    gap_dev = {r["arxiv_id"] for r in corpus if r["in_gap_dev"].strip().lower() == "true"}
    gap_test = {r["arxiv_id"] for r in corpus if r["in_gap_test"].strip().lower() == "true"}
    parser_ids = {r["arxiv_id"] for r in corpus if r["in_parser_testset"].strip().lower() == "true"}
    synth_ids = {r["arxiv_id"] for r in corpus if r["in_synthesis_set"].strip().lower() == "true"}
    record(
        "seed_corpus_manifest_consistent",
        len(corpus) == 26
        and all(r["licence_status"] == "OK" for r in corpus)
        and all(r["pdf_sha256"].strip() for r in corpus)
        and len(gap_dev) == 13
        and len(gap_test) == 13
        and not (gap_dev & gap_test)
        and len(parser_ids) == 16
        and len(synth_ids) == 21
        and len({r["arxiv_id"] for r in corpus}) == 26,
        {
            "rows": len(corpus),
            "gap_dev": len(gap_dev),
            "gap_test": len(gap_test),
            "gap_overlap": len(gap_dev & gap_test),
            "parser_test": len(parser_ids),
            "synthesis": len(synth_ids),
        },
    )

    # 6. Shortlist licence and approval state.
    shortlist_licence = read_csv("m1/data/shortlist_licence_check.csv")
    shortlist_final = read_csv("m1/data/shortlist_final.csv")
    licence_counts = {
        status: sum(1 for r in shortlist_licence if r["status"] == status)
        for status in ("OK", "RESTRICTED", "UNKNOWN")
    }
    final_counts = {
        decision: sum(1 for r in shortlist_final if r["final_decision"] == decision)
        for decision in ("Y", "N")
    }
    approval_values = {
        (r["approved_by"], r["approval_date"]) for r in shortlist_final
    }
    record(
        "shortlist_licence_and_approval_pending_human",
        len(shortlist_licence) == 30
        and all(r["status"] in {"OK", "RESTRICTED"} for r in shortlist_licence)
        and licence_counts == {"OK": 19, "RESTRICTED": 11, "UNKNOWN": 0}
        and len(shortlist_final) == 30
        and all(all(v != "" for v in r.values()) for r in shortlist_final)
        and final_counts == {"Y": 6, "N": 24}
        and approval_values == {("PENDING-HUMAN", "PENDING-HUMAN")},
        {
            "licence_counts": licence_counts,
            "final_decision_counts": final_counts,
            "approval_values": sorted(approval_values),
            "row_count": len(shortlist_final),
        },
    )

    # 7. LimitGen evidence.
    limitgen_summary = load_json("results/M1-007/external_eval_summary.json")
    limitgen_jsonl = [
        json.loads(line)
        for line in (REPO_ROOT / "m1/data/external_limitations_eval.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    with (REPO_ROOT / "m1/data/limitgen_split_manifest.csv").open(
        encoding="utf-8", newline=""
    ) as fh:
        split_rows = list(csv.DictReader(fh))
    mapped = sum(1 for item in limitgen_jsonl if item.get("mapped_label") is not None)
    null = len(limitgen_jsonl) - mapped
    labels = {item.get("mapped_label") for item in limitgen_jsonl} - {None}
    record(
        "limitgen_gap_eval_evidence_consistent",
        limitgen_summary.get("licence") == "CC-BY-4.0"
        and limitgen_summary.get("items_total") == 7046
        and len(limitgen_jsonl) == 7046
        and mapped == 4662
        and null == 2384
        and labels == {"Dataset Gap", "Evaluation Gap", "Methodological Gap"}
        and "Application Gap" not in labels
        and "Future Scope Gap" not in labels
        and len(split_rows) == 1442
        and limitgen_summary.get("split_papers_total") == 1442
        and limitgen_summary.get("jsonl_sha256") == sha256_path(
            REPO_ROOT / "m1/data/external_limitations_eval.jsonl"
        )
        and limitgen_summary.get("split_manifest_sha256") == sha256_path(
            REPO_ROOT / "m1/data/limitgen_split_manifest.csv"
        ),
        {
            "items": len(limitgen_jsonl),
            "mapped": mapped,
            "null": null,
            "labels": sorted(labels),
            "split_papers": len(split_rows),
        },
    )

    # 8. BAGELS fail-closed evidence.
    bagels_summary = load_json("results/M1-007/bagels_split_summary.json")
    with (REPO_ROOT / "m1/data/bagels_split_manifest.csv").open(
        encoding="utf-8", newline=""
    ) as fh:
        reader = csv.DictReader(fh)
        bagels_fields = reader.fieldnames or []
        bagels_rows = list(reader)
    bagels_counts = {
        split: sum(1 for r in bagels_rows if r["split"] == split)
        for split in ("dev", "test")
    }
    record(
        "bagels_id_only_blocked_consistent",
        bagels_summary.get("content_downloaded") is False
        and bagels_summary.get("loader_gate", {}).get("blocked") is True
        and bagels_summary.get("loader_gate", {}).get("error_type") == "DatasetLicenceError"
        and bagels_summary.get("json_items_considered") == 13986
        and bagels_summary.get("manifest_sha256")
        == sha256_path(REPO_ROOT / "m1/data/bagels_split_manifest.csv")
        and bagels_fields == ["item_id", "folder", "split", "seed", "source_revision"]
        and len(bagels_rows) == 13986
        and bagels_counts == {"dev": 6993, "test": 6993}
        and all("text" not in f.lower() and "abstract" not in f.lower() for f in bagels_fields),
        {
            "manifest_rows": len(bagels_rows),
            "split_counts": bagels_counts,
            "fields": bagels_fields,
            "content_downloaded": bagels_summary.get("content_downloaded"),
        },
    )

    # 9. Recent-test set and audits.
    recent_rows = read_csv("m1/data/recent_test_set.csv")
    recent_summary = load_json("results/M1-009/summary.json")
    validation = load_json("results/M1-009/validation_report.json")
    final_audit = load_json("results/M1-009/final_audit.json")
    cutoff = recent_summary["cutoff"]
    min_submitted = min(r["submitted_date"] for r in recent_rows)
    validation_checks = validation.get("checks", [])
    record(
        "recent_test_validation_and_final_audit_pass",
        len(recent_rows) == 50
        and all(r["split"] == "test" for r in recent_rows)
        and all(r["licence_status"] == "OK" for r in recent_rows)
        and all(r["has_abstract"].lower() == "true" for r in recent_rows)
        and min_submitted > cutoff["cutoff_timestamp_utc"]
        and cutoff["cutoff_timestamp_utc"] == "2026-10-30T04:34:32Z"
        and cutoff["cutoff_date"] == "2026-10-30"
        and cutoff["safety_margin_hours"] == 48
        and recent_summary.get("accepted_count") == 50
        and recent_summary.get("minimum_met") is True
        and recent_summary.get("target_met") is True
        and recent_summary.get("outputs", {}).get("csv_sha256")
        == sha256_path(REPO_ROOT / "m1/data/recent_test_set.csv")
        and validation.get("passed") is True
        and len(validation_checks) == 45
        and all(c.get("passed") is True for c in validation_checks)
        and final_audit.get("overall_passed") is True
        and final_audit.get("failed_checks") == []
        and len(final_audit.get("passed_checks", [])) == 6,
        {
            "rows": len(recent_rows),
            "min_submitted_date": min_submitted,
            "cutoff_timestamp_utc": cutoff["cutoff_timestamp_utc"],
            "cutoff_date": cutoff["cutoff_date"],
            "validation_checks": len(validation_checks),
            "final_audit_checks": len(final_audit.get("passed_checks", [])),
        },
    )

    # 10. Historical contamination gate.
    model_cutoffs = load_json("results/M1-009/model_cutoffs.json")
    gate = contamination_validity_status(model_cutoffs)
    raised = False
    try:
        require_full_contamination_validity(model_cutoffs)
    except ContaminationGateError:
        raised = True
    record(
        "recent_test_contamination_gate_blocks_full_claim",
        cutoff.get("valid_for_all_evaluated_models") is False
        and gate.get("valid_for_all_evaluated_models") is False
        and gate.get("full_contamination_validity") is False
        and gate.get("m3_112_full_claim_permitted") is False
        and gate.get("closed_model_caveat_required") is True
        and gate.get("status") == "PARTIAL"
        and raised is True
        and recent_summary.get("pairwise_8gram_overlap_pairs") == 25
        and recent_summary.get("rejected_reason_counts", {}).get("reference_8gram_overlap") == 13
        and recent_summary.get("checked_candidates") == 131,
        {
            "status": gate.get("status"),
            "valid_for_all_evaluated_models": gate.get("valid_for_all_evaluated_models"),
            "full_contamination_validity": gate.get("full_contamination_validity"),
            "m3_112_full_claim_permitted": gate.get("m3_112_full_claim_permitted"),
            "require_full_raises": raised,
            "pairwise_8gram_overlap_pairs": recent_summary.get(
                "pairwise_8gram_overlap_pairs"
            ),
        },
    )

    # 11. Protocol frozen/tagged and validation evidence.
    protocol_validation = load_json("results/M1-010/protocol_validation.json")
    targets = load_targets(REPO_ROOT / TARGETS_PATH)
    tag_commit = ""
    tag_subject = ""
    tag_exists = False
    try:
        tag_exists = (
            subprocess.run(
                ["git", "rev-parse", "--verify", "refs/tags/protocol-m1-v1"],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            ).returncode
            == 0
        )
        tag_commit = subprocess.run(
            ["git", "rev-parse", "protocol-m1-v1^{commit}"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        tag_subject = subprocess.run(
            ["git", "show", "-s", "--format=%s", tag_commit],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
    except OSError:
        pass
    record(
        "protocol_targets_frozen_and_validation_passes",
        sha256_path(REPO_ROOT / TARGETS_PATH) == TARGETS_SHA256
        and protocol_validation.get("passed") is True
        and protocol_validation.get("errors") == []
        and len(protocol_validation.get("checks", {})) == 13
        and all(
            c.get("passed") is True
            for c in protocol_validation.get("checks", {}).values()
        )
        and protocol_validation.get("summary", {}).get("targets_sha256")
        == TARGETS_SHA256
        and targets.get("status") == "FROZEN"
        and tag_exists
        and tag_subject.startswith("M1-010:"),
        {
            "targets_sha256": sha256_path(REPO_ROOT / TARGETS_PATH),
            "validation_checks": len(protocol_validation.get("checks", {})),
            "tag_exists": tag_exists,
            "tag_target_commit": tag_commit,
            "tag_target_subject": tag_subject,
        },
    )

    # 12. No fabricated approval and hypotheses remain proposed.
    approval = targets.get("approval", {})
    hypotheses = targets.get("numeric_targets", {}).get("hypotheses", [])
    compute = targets.get("compute_budget", {}).get("gpu_hours", {})
    record(
        "protocol_no_approval_and_hypotheses_proposed",
        approval.get("approval_status") == "PENDING-EXTERNAL"
        and approval.get("approved") is False
        and all(
            approval.get(field) is None
            for field in (
                "team_approver",
                "team_signature",
                "team_date",
                "guide_approver",
                "guide_signature",
                "guide_date",
                "approval_record_path",
            )
        )
        and len(hypotheses) == 5
        and all(
            h.get("status") == "PROPOSED_PENDING_APPROVAL"
            and h.get("evidence_status") == "NOT_RUN"
            for h in hypotheses
        )
        and compute.get("active_now") == 0.0
        and compute.get("total_gpu_hours_cap_if_all_cleared") == 61.0
        and targets.get("compute_budget", {}).get("status")
        == "PROPOSED_PENDING_EXTERNAL",
        {
            "approval_status": approval.get("approval_status"),
            "approved": approval.get("approved"),
            "hypotheses": [
                (h.get("id"), h.get("status"), h.get("evidence_status"))
                for h in hypotheses
            ],
            "active_gpu_hours": compute.get("active_now"),
            "proposed_cap_gpu_hours": compute.get(
                "total_gpu_hours_cap_if_all_cleared"
            ),
        },
    )

    # 13. Data cards script-generated hashes.
    cards_summary = load_json("results/M1-011/cards_summary.json")
    card_keys = [
        "arxiv_pubmed_subset",
        "scitldr",
        "multixscience",
        "bagels",
        "limitgen",
        "recent_test",
    ]
    cards_ok = (
        cards_summary.get("all_checks_passed") is True
        and len(cards_summary.get("checks", {})) == 27
        and all(cards_summary.get("checks", {}).values())
        and cards_summary.get("targets_sha256") == TARGETS_SHA256
        and [c.get("key") for c in cards_summary.get("cards", [])] == card_keys
    )
    card_hashes: dict[str, str] = {}
    for entry in cards_summary.get("cards", []):
        path = REPO_ROOT / entry["path"]
        if path.is_file():
            actual = sha256_path(path)
            card_hashes[entry["key"]] = actual
            cards_ok = cards_ok and actual == entry.get("sha256")
    report_no_approval = "No team or guide approval is claimed." in report_text
    for key in card_keys:
        card_text = (REPO_ROOT / "m1" / "data_cards" / f"{key}.md").read_text(
            encoding="utf-8"
        )
        cards_ok = cards_ok and report_no_approval and (
            "No team or guide approval is claimed." in card_text
        )
    record(
        "data_cards_script_generated_and_hashes_match",
        cards_ok,
        {
            "cards": card_hashes,
            "checks": len(cards_summary.get("checks", {})),
            "generator_sha256": cards_summary.get("generator_sha256"),
        },
    )

    # 14. No approval claimed anywhere in the key closure evidence.
    forbidden = False
    forbidden_hits: list[str] = []
    for rel in (
        "results/M1-011/cards_summary.json",
        "results/M1-010/protocol_validation.json",
        "results/M1-006/decisions_check.json",
    ):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        if '"approved": true' in text or '"approved":true' in text:
            forbidden = True
            forbidden_hits.append(rel)
    record(
        "no_fabricated_approval_claim",
        not forbidden and approval.get("approved") is False,
        {"forbidden_hits": forbidden_hits, "q09_approved": approval.get("approved")},
    )

    # 15. M1-001 claim audit recorded.
    claims = load_json("results/M1-001/claims_check.json")
    record(
        "m1_001_claim_audit_recorded",
        claims.get("claim_count") == 28
        and claims.get("matches") == {"NA": 17, "Y": 10, "N": 1},
        {"claim_count": claims.get("claim_count"), "matches": claims.get("matches")},
    )

    failed = [c["name"] for c in checks if not c["passed"]]
    payload = {
        "task": "M1-008",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "closure_report": CLOSURE_REPORT,
        "overall_passed": not failed,
        "checks": checks,
        "failed_checks": failed,
        "requirements": REQUIREMENTS,
        "artefact_index": [
            {"path": path, "role": role} for path, role in ARTEFACT_INDEX
        ],
        "blockers": BLOCKERS,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "closure_validation.json"
    out_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {out_path.as_posix()}")
    print(f"checks: {len(checks)} total, {len(checks) - len(failed)} passed, {len(failed)} failed")
    for check in checks:
        status = "PASS" if check["passed"] else "FAIL"
        print(f"{status} {check['name']}")
    if failed:
        print(f"ERROR: failed checks: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("M1-008 closure verification passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
