"""Independent validation of the frozen M1-010 protocol and targets.

Checks performed:
    * ``config/m3/targets.yaml`` loads through the structural validator and
      its SHA-256 matches the value recorded in ``m1/reports/PROTOCOL.md``;
    * Q-09 approval fields are blank/null (PENDING-EXTERNAL), no target is
      marked approved, and every hypothesis is PROPOSED_PENDING_APPROVAL with
      evidence_status NOT_RUN;
    * the licence registry / per-paper evidence cross-check each dataset:
      UNKNOWN datasets stay use=none with zero active sizes, LimitGen is
      CC-BY-4.0 gap-eval only, recent_test and own_corpus are per-paper OK;
    * tracked manifests/JSONL/CSV counts and SHA-256 hashes match targets:
      LimitGen splits/items/mapped/null counts, BAGELS ID-only fail-closed
      manifest, own-corpus 26 paper splits, recent-test 50-paper cutoff set;
    * the M1-009 cutoff recomputation, pending Ollama blocker and
      contamination gate (PARTIAL; full claim forbidden) match the policy;
    * CI-width honesty (no pilot, null empirical width, analytic grid
      recomputed) and proposed compute-budget arithmetic (60 runs + 1 pilot =
      61.0 GPU-h, active 0.0 GPU-h);
    * all referenced evidence paths exist and the report contains the
      required sections, values, hashes and caveats.

Writes ``results/M1-010/protocol_validation.json`` and exits non-zero on any
failed check.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from csmc07.config import load_settings  # noqa: E402
from csmc07.data.recent import (  # noqa: E402
    ALLOWED_CATEGORIES,
    ContaminationGateError,
    compute_cutoff,
    contamination_validity_status,
    load_recent_test_set,
    require_full_contamination_validity,
    validate_recent_rows,
)
from csmc07.licences import is_use_permitted, load_registry  # noqa: E402
from csmc07.manifest import load_manifest, parse_bool, validate_manifest  # noqa: E402
from csmc07.targets import (  # noqa: E402
    EXPECTED_HYPOTHESES,
    M3_EQUAL_BUDGET_TAG,
    PROTOCOL_ID,
    dataset_sizes,
    load_targets,
    targets_sha256,
)

DEFAULT_TARGETS = REPO_ROOT / "config" / "m3" / "targets.yaml"
DEFAULT_REPORT = REPO_ROOT / "m1" / "reports" / "PROTOCOL.md"
DEFAULT_EVIDENCE_DIR = REPO_ROOT / "results" / "M1-010"
CORPUS_CSV = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"
RECENT_CSV = REPO_ROOT / "m1" / "data" / "recent_test_set.csv"
LIMITGEN_SPLIT_CSV = REPO_ROOT / "m1" / "data" / "limitgen_split_manifest.csv"
LIMITGEN_JSONL = REPO_ROOT / "m1" / "data" / "external_limitations_eval.jsonl"
BAGELS_CSV = REPO_ROOT / "m1" / "data" / "bagels_split_manifest.csv"
M1_007_DIR = REPO_ROOT / "results" / "M1-007"
M1_009_DIR = REPO_ROOT / "results" / "M1-009"
M1_005_SUMMARY = REPO_ROOT / "results" / "M1-005" / "manifest_summary.json"
M1_002_CHECK = REPO_ROOT / "results" / "M1-002" / "registry_check.json"

EXPECTED_CORPUS_SHA = "6271a8ed9b0d017ebb1ccf8a64a4126c666d5d137aa8e5b2a1e2038909db9b23"
EXPECTED_RECENT_SHA = "f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5"
EXPECTED_LIMITGEN_SPLIT_SHA = "c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75"
EXPECTED_LIMITGEN_JSONL_SHA = "5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70"
EXPECTED_BAGELS_SHA = "358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358"
REGISTRY_DATASETS = ("arxiv", "pubmed", "scitldr", "multixscience", "bagels", "limitgen")
PER_PAPER_DATASETS = ("recent_test", "own_corpus")
LABEL_SET = {"Dataset Gap", "Evaluation Gap", "Methodological Gap", None}
REQUIRED_REPORT_SECTIONS = [
    "# M1-010",
    "## 1. Scope and non-claims",
    "## 2. Dataset selection, subset definitions and split sizes",
    "## 3. Evaluation metrics and statistics",
    "## 4. Numeric targets: proposed hypotheses (Q-09)",
    "## 5. Seeds, reproducibility and artefacts",
    "## 6. CI width for test n=500 (no pilot yet)",
    "## 7. Compute budget and GPU-hours (Q-10)",
    "## 8. Recent-test contamination policy (M1-009 / M3-112 gate)",
    "## 9. Human approval and outstanding blockers",
    "## 10. Versioning, validation and reproduction",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


class CheckReport:
    def __init__(self) -> None:
        self.checks: dict[str, dict[str, Any]] = {}
        self.errors: list[str] = []

    def check(self, name: str, condition: bool, details: Any = None) -> None:
        passed = bool(condition)
        self.checks[name] = {"passed": passed, "details": details}
        if not passed:
            self.errors.append(name)


def normalized(text: str) -> str:
    return " ".join(text.split())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", type=Path, default=DEFAULT_TARGETS)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    args = parser.parse_args(argv)

    targets_path = args.targets.resolve()
    report_path = args.report.resolve()
    evidence_dir = args.evidence_dir.resolve()
    report = CheckReport()
    generated_utc = datetime.now(timezone.utc).isoformat()

    targets = load_targets(targets_path)
    target_sha = targets_sha256(targets_path)
    report_text = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
    report_norm = normalized(report_text)
    report_sha = sha256_file(report_path) if report_path.exists() else None

    # ------------------------------------------------------------------
    # 1) Freeze metadata, tags, approval blanks, hypotheses
    # ------------------------------------------------------------------
    approval = targets["approval"]
    blank_fields = [
        "team_approver",
        "team_signature",
        "team_date",
        "guide_approver",
        "guide_signature",
        "guide_date",
        "approval_record_path",
    ]
    report.check(
        "protocol_frozen_with_m1_tag_and_later_m3_tag",
        targets["protocol_id"] == PROTOCOL_ID
        and targets["status"] == "FROZEN"
        and targets["protocol_tags"]["m1_freeze_tag"] == PROTOCOL_ID
        and targets["protocol_tags"]["m3_equal_budget_freeze_tag_later"] == M3_EQUAL_BUDGET_TAG
        and M3_EQUAL_BUDGET_TAG == "protocol-v1"
        and "M3-104" in targets["protocol_tags"]["m3_note"],
        {
            "protocol_id": targets["protocol_id"],
            "protocol_version": targets["protocol_version"],
            "status": targets["status"],
            "frozen_on": targets["frozen_on"],
            "tags": targets["protocol_tags"],
        },
    )
    report.check(
        "approval_q09_pending_with_blank_fields_and_no_approval_claim",
        approval["question"] == "Q-09"
        and approval["approval_status"] == "PENDING-EXTERNAL"
        and approval["approved"] is False
        and all(approval.get(f) is None for f in blank_fields)
        and "PENDING-EXTERNAL" in report_norm
        and "Q-09" in report_norm
        and "no team or guide approval signature/date" in report_norm.lower()
        and "approved=false" in report_norm
        and "approval=true" not in report_norm.lower()
        and "approval_status: approved" not in report_norm.lower(),
        {
            "approval": {k: approval.get(k) for k in ["question", "approval_status", "approved", *blank_fields]},
            "statement": approval.get("statement"),
        },
    )
    hypotheses = targets["numeric_targets"]["hypotheses"]
    report.check(
        "numeric_targets_are_proposed_hypotheses_not_outcomes",
        targets["numeric_targets"]["approval_status"] == "PENDING-EXTERNAL"
        and targets["numeric_targets"]["approval_question"] == "Q-09"
        and [h["id"] for h in hypotheses] == list(EXPECTED_HYPOTHESES)
        and all(
            h["status"] == "PROPOSED_PENDING_APPROVAL" and h["evidence_status"] == "NOT_RUN"
            for h in hypotheses
        )
        and "PROPOSED hypotheses" in report_norm
        and "not outcomes" in report_norm.lower()
        and "NOT_RUN" in report_norm
        and "not an approved commitment" in report_norm.lower(),
        [
            {
                "id": h["id"],
                "name": h["name"],
                "status": h["status"],
                "evidence_status": h["evidence_status"],
            }
            for h in hypotheses
        ],
    )

    # ------------------------------------------------------------------
    # 2) Licence registry and per-paper gates
    # ------------------------------------------------------------------
    registry = load_registry()
    settings = load_settings()
    licence_problems: list[str] = []
    licence_rows: list[dict[str, Any]] = []
    for name in REGISTRY_DATASETS:
        cfg = targets["datasets"][name]
        if name not in registry:
            licence_problems.append(f"{name}: missing from licence registry")
            continue
        reg = registry[name]
        permit = is_use_permitted(name, "evaluation")
        licence_rows.append(
            {"dataset": name, "registry_licence": reg.licence_spdx, "target_licence": cfg["licence_status"], "permit": permit}
        )
        if cfg["licence_status"] != reg.licence_spdx:
            licence_problems.append(f"{name}: target licence {cfg['licence_status']!r} != registry {reg.licence_spdx!r}")
        if cfg["licence_permits_use"] is not permit:
            licence_problems.append(f"{name}: licence_permits_use {cfg['licence_permits_use']} != registry {permit}")
        if permit and cfg["use"] == "none":
            licence_problems.append(f"{name}: registry permits use but target use is none")
        if not permit:
            if cfg["use"] != "none":
                licence_problems.append(f"{name}: denied by registry but target use is {cfg['use']!r}")
            if any(cfg["sizes"][s] != 0 for s in ("train", "val", "test")):
                licence_problems.append(f"{name}: denied by registry but active sizes are non-zero")
        if name == "limitgen" and not (cfg["use"] == "gap-eval" and cfg["licence_permits_use"] is True):
            licence_problems.append("limitgen must be active gap-eval with permit true")
    report.check(
        "licence_registry_matches_target_gates",
        not licence_problems and set(settings.evaluation_datasets) == {"limitgen"},
        {
            "registry_datasets": licence_rows,
            "settings_evaluation_datasets": settings.evaluation_datasets,
            "problems": licence_problems,
        },
    )

    # Own corpus manifest
    corpus_rows = load_manifest(CORPUS_CSV)
    validate_manifest(corpus_rows)
    corpus_sha = sha256_file(CORPUS_CSV)
    corpus_counts = {
        "total": len(corpus_rows),
        "all_licence_ok": all(str(r.get("licence_status", "")).upper() == "OK" for r in corpus_rows),
        "parser_test": sum(1 for r in corpus_rows if parse_bool(r["in_parser_testset"])),
        "gap_dev": sum(1 for r in corpus_rows if parse_bool(r["in_gap_dev"])),
        "gap_test": sum(1 for r in corpus_rows if parse_bool(r["in_gap_test"])),
        "synthesis_total": sum(1 for r in corpus_rows if parse_bool(r["in_synthesis_set"])),
        "synthesis_by_topic": dict(
            sorted(Counter(r["topic_tag"] for r in corpus_rows if parse_bool(r["in_synthesis_set"])).items())
        ),
    }
    corpus_summary = load_json(M1_005_SUMMARY)
    own = targets["datasets"]["own_corpus"]
    corpus_gap_dev_ids = {r["corpus_id"] for r in corpus_rows if parse_bool(r["in_gap_dev"])}
    corpus_gap_test_ids = {r["corpus_id"] for r in corpus_rows if parse_bool(r["in_gap_test"])}
    report.check(
        "own_corpus_manifest_counts_hashes_and_target_sizes_match",
        corpus_sha == EXPECTED_CORPUS_SHA
        and corpus_counts["total"] == 26
        and corpus_counts["all_licence_ok"] is True
        and corpus_counts["parser_test"] == 16
        and corpus_counts["gap_dev"] == 13
        and corpus_counts["gap_test"] == 13
        and len(corpus_gap_dev_ids & corpus_gap_test_ids) == 0
        and corpus_counts["synthesis_total"] == 21
        and corpus_counts["synthesis_by_topic"] == {
            "limitations_and_gaps": 8,
            "scientific_literature": 5,
            "summarization_evaluation": 8,
        }
        and own["sizes"] == {"train": 0, "val": 13, "test": 13}
        and own["split_details"]["total_papers"] == 26
        and own["split_details"]["val_gap_dev"] == 13
        and own["split_details"]["test_gap_test"] == 13
        and own["split_details"]["parser_test"] == 16
        and own["split_details"]["synthesis_total"] == 21
        and own["split_details"]["synthesis_by_topic"] == corpus_counts["synthesis_by_topic"]
        and corpus_summary["row_count"] == 26
        and corpus_summary["parser_test_count"] == 16
        and corpus_summary["gap_dev_count"] == 13
        and corpus_summary["gap_test_count"] == 13
        and corpus_summary["gap_dev_test_overlap"] == 0
        and corpus_summary["synthesis_set_count"] == 21
        and corpus_summary["synthesis_topic_counts"] == corpus_counts["synthesis_by_topic"],
        {"sha256": corpus_sha, "counts": corpus_counts, "target_sizes": own["sizes"]},
    )

    # Recent test CSV and M1-009 cutoff/gate
    recent_rows = load_recent_test_set(RECENT_CSV)
    recent_sha = sha256_file(RECENT_CSV)
    recent_summary = load_json(M1_009_DIR / "summary.json")
    cutoffs = load_json(M1_009_DIR / "model_cutoffs.json")
    final_audit = load_json(M1_009_DIR / "final_audit.json")
    m1_009_validation = load_json(M1_009_DIR / "validation_report.json")
    contam = targets["contamination_control"]
    validate_recent_rows(
        recent_rows,
        cutoff_timestamp_utc=contam["cutoff_timestamp_utc"],
        cutoff_date=contam["cutoff_date"],
        min_papers=contam["minimum_papers"],
    )
    recent_target = targets["datasets"]["recent_test"]
    expected_cutoff = compute_cutoff(
        cutoffs["max_training_dataset_published_utc"], safety_margin_hours=48
    )
    gate_status = contamination_validity_status(cutoffs)
    gate_raised = False
    try:
        require_full_contamination_validity(cutoffs)
    except ContaminationGateError:
        gate_raised = True
    pending_target = contam["pending_model_cutoffs"]
    pending_cutoffs = cutoffs.get("pending_model_cutoffs", [])
    pending_match = len(pending_target) == len(pending_cutoffs) and all(
        t.get("id") == c.get("id") and t.get("blocker") == c.get("blocker")
        for t, c in zip(pending_target, pending_cutoffs)
    )
    recent_report_ok = (
        recent_sha == EXPECTED_RECENT_SHA
        and recent_sha == recent_summary["outputs"]["csv_sha256"]
        and len(recent_rows) == 50
        and recent_target["sizes"] == {"train": 0, "val": 0, "test": 50}
        and all(str(r["licence_status"]).upper() == "OK" for r in recent_rows)
        and all(r["category"] in ALLOWED_CATEGORIES for r in recent_rows)
        and dict(sorted(Counter(r["licence_found"] for r in recent_rows).items()))
        == {"CC BY 4.0": 48, "CC BY-SA 4.0": 1, "CC0 1.0": 1}
        and recent_summary["accepted_count"] == 50
        and recent_summary["minimum_required"] == 30
        and recent_summary["target"] == 50
        and recent_summary["minimum_met"] is True
        and recent_summary["target_met"] is True
        and recent_summary["outputs"]["csv_bytes"] == RECENT_CSV.stat().st_size
        and contam["cutoff_timestamp_utc"] == expected_cutoff["cutoff_timestamp_utc"]
        == cutoffs["cutoff_timestamp_utc"]
        == recent_summary["cutoff"]["cutoff_timestamp_utc"]
        and contam["cutoff_date"] == expected_cutoff["cutoff_date"] == cutoffs["cutoff_date"]
        and contam["cutoff_base_utc"] == cutoffs["cutoff_base_utc"] == cutoffs["max_training_dataset_published_utc"]
        and contam["safety_margin_hours"] == cutoffs["safety_margin_hours"] == 48
        and contam["valid_for_all_evaluated_models"] is False
        and cutoffs["valid_for_all_evaluated_models"] is False
        and recent_summary["cutoff"]["valid_for_all_evaluated_models"] is False
        and contam["all_evaluated_model_cutoffs_recorded"] is False
        and cutoffs["all_evaluated_model_cutoffs_recorded"] is False
        and pending_match
        and contam["m3_112_full_claim_permitted"] is False
        and contam["closed_model_caveat_required"] is True
        and gate_status["status"] == "PARTIAL"
        and gate_status["full_contamination_validity"] is False
        and gate_status["m3_112_full_claim_permitted"] is False
        and gate_status["closed_model_caveat_required"] is True
        and gate_raised is True
        and final_audit.get("overall_passed") is True
        and m1_009_validation.get("passed") is True
    )
    report.check(
        "recent_test_and_m1_009_cutoff_gate_match_policy",
        recent_report_ok,
        {
            "csv_sha256": recent_sha,
            "accepted_papers": len(recent_rows),
            "cutoff": {
                "base_utc": contam["cutoff_base_utc"],
                "safety_margin_hours": contam["safety_margin_hours"],
                "timestamp_utc": contam["cutoff_timestamp_utc"],
                "date": contam["cutoff_date"],
            },
            "valid_for_all_evaluated_models": cutoffs["valid_for_all_evaluated_models"],
            "all_evaluated_model_cutoffs_recorded": cutoffs["all_evaluated_model_cutoffs_recorded"],
            "pending_match": pending_match,
            "gate": gate_status,
            "require_full_raised": gate_raised,
            "final_audit_passed": final_audit.get("overall_passed"),
            "m1_009_validator_passed": m1_009_validation.get("passed"),
        },
    )

    # ------------------------------------------------------------------
    # 3) LimitGen counts/hashes against split manifest and JSONL
    # ------------------------------------------------------------------
    split_rows = read_csv(LIMITGEN_SPLIT_CSV)
    items = [json.loads(line) for line in LIMITGEN_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    limitgen_summary = load_json(M1_007_DIR / "external_eval_summary.json")
    split_sha = sha256_file(LIMITGEN_SPLIT_CSV)
    jsonl_sha = sha256_file(LIMITGEN_JSONL)
    paper_counts = Counter((r["subset"], r["split"]) for r in split_rows)
    item_counts = Counter((x.get("subset"), x.get("split")) for x in items)
    mapped_counts = Counter(
        (x.get("subset"), x.get("split")) for x in items if x.get("mapped_label") is not None
    )
    null_counts = Counter(
        (x.get("subset"), x.get("split")) for x in items if x.get("mapped_label") is None
    )
    labels = {x.get("mapped_label") for x in items}
    revisions = {x.get("source_revision") for x in items}
    split_revisions = {r.get("source_revision") for r in split_rows}
    seeds = {r.get("seed") for r in split_rows}
    lg = targets["datasets"]["limitgen"]
    sd = lg["split_details"]
    computed_limitgen = {
        "split_paper_counts": {
            "human:dev": paper_counts[("human", "dev")],
            "human:test": paper_counts[("human", "test")],
            "syn:dev": paper_counts[("syn", "dev")],
            "syn:test": paper_counts[("syn", "test")],
        },
        "item_counts_by_subset_split": {
            "human:dev": item_counts[("human", "dev")],
            "human:test": item_counts[("human", "test")],
            "syn:dev": item_counts[("syn", "dev")],
            "syn:test": item_counts[("syn", "test")],
        },
        "mapped_counts": {
            "syn": {"dev": mapped_counts[("syn", "dev")], "test": mapped_counts[("syn", "test")]},
            "human": {"dev": mapped_counts[("human", "dev")], "test": mapped_counts[("human", "test")]},
        },
        "null_counts": {
            "syn": {"dev": null_counts[("syn", "dev")], "test": null_counts[("syn", "test")]},
            "human": {"dev": null_counts[("human", "dev")], "test": null_counts[("human", "test")]},
        },
        "mapped_total": sum(mapped_counts.values()),
        "null_total": sum(null_counts.values()),
        "labels": sorted(str(x) for x in labels),
    }
    report.check(
        "limitgen_splits_items_mapped_counts_and_hashes_match_targets",
        split_sha == EXPECTED_LIMITGEN_SPLIT_SHA == limitgen_summary["split_manifest_sha256"]
        and jsonl_sha == EXPECTED_LIMITGEN_JSONL_SHA == limitgen_summary["jsonl_sha256"]
        and len(split_rows) == 1442
        and paper_counts == Counter(
            {("syn", "dev"): 221, ("syn", "test"): 221, ("human", "dev"): 500, ("human", "test"): 500}
        )
        and seeds == {"42"}
        and split_revisions == {limitgen_summary["source_revision"]}
        and revisions == {limitgen_summary["source_revision"]}
        and len(items) == 7046
        and item_counts == Counter(
            {("syn", "dev"): 493, ("syn", "test"): 507, ("human", "dev"): 2992, ("human", "test"): 3054}
        )
        and computed_limitgen["mapped_counts"] == {"syn": {"dev": 374, "test": 376}, "human": {"dev": 1937, "test": 1975}}
        and computed_limitgen["null_counts"] == {"syn": {"dev": 119, "test": 131}, "human": {"dev": 1055, "test": 1079}}
        and computed_limitgen["mapped_total"] == 4662
        and computed_limitgen["null_total"] == 2384
        and labels == LABEL_SET
        and lg["sizes"] == {"train": 0, "val": 3485, "test": 3561}
        and lg["split_manifest"] == "m1/data/limitgen_split_manifest.csv"
        and targets["gap_eval"]["source_revision"] == limitgen_summary["source_revision"]
        and targets["gap_eval"]["split_items"] == {"dev_val": 3485, "test": 3561, "total": 7046}
        and targets["gap_eval"]["mapped_items"]["total"] == 4662
        and targets["gap_eval"]["mapped_items"]["null_items"] == 2384
        and "750/1000" in targets["gap_eval"]["mapped_items"]["note"]
        and "3912/6046" in targets["gap_eval"]["mapped_items"]["note"]
        and sd["source_val_label"] == "dev"
        and sd["paper_counts"] == {"dev": 721, "test": 721}
        and sd["paper_counts_by_subset"] == {"syn": {"dev": 221, "test": 221}, "human": {"dev": 500, "test": 500}}
        and sd["item_counts"] == {"dev": 3485, "test": 3561}
        and sd["item_counts_by_subset"] == {"syn": {"dev": 493, "test": 507}, "human": {"dev": 2992, "test": 3054}}
        and sd["mapped_item_counts_by_subset_split"] == computed_limitgen["mapped_counts"]
        and limitgen_summary["items_total"] == 7046
        and limitgen_summary["items_total"] == limitgen_summary["item_counts_by_subset_split"]["syn:dev"]
        + limitgen_summary["item_counts_by_subset_split"]["syn:test"]
        + limitgen_summary["item_counts_by_subset_split"]["human:dev"]
        + limitgen_summary["item_counts_by_subset_split"]["human:test"],
        {
            "split_sha256": split_sha,
            "jsonl_sha256": jsonl_sha,
            "items": len(items),
            "split_rows": len(split_rows),
            "computed": {
                "paper_counts": computed_limitgen["split_paper_counts"],
                "item_counts": computed_limitgen["item_counts_by_subset_split"],
                "mapped_counts": computed_limitgen["mapped_counts"],
                "null_counts": computed_limitgen["null_counts"],
                "mapped_total": computed_limitgen["mapped_total"],
                "null_total": computed_limitgen["null_total"],
                "labels": computed_limitgen["labels"],
            },
        },
    )

    # ------------------------------------------------------------------
    # 4) BAGELS ID-only manifest and fail-closed licence/size gate
    # ------------------------------------------------------------------
    bagels_rows = read_csv(BAGELS_CSV)
    bagels_summary = load_json(M1_007_DIR / "bagels_split_summary.json")
    bagels_sha = sha256_file(BAGELS_CSV)
    bagels_counts = Counter(r["split"] for r in bagels_rows)
    bagels_fields = list(bagels_rows[0].keys()) if bagels_rows else []
    bagels_target = targets["datasets"]["bagels"]
    bagels_data_files = sorted(p.name for p in (REPO_ROOT / "m1" / "data").glob("*bagels*"))
    report.check(
        "bagels_id_only_manifest_fail_closed_and_counts_match",
        bagels_sha == EXPECTED_BAGELS_SHA == bagels_summary["manifest_sha256"]
        and len(bagels_rows) == 13986
        and bagels_fields == ["item_id", "folder", "split", "seed", "source_revision"]
        and bagels_counts == Counter({"dev": 6993, "test": 6993})
        and len({r["item_id"] for r in bagels_rows}) == 13986
        and {r["seed"] for r in bagels_rows} == {"42"}
        and {r["source_revision"] for r in bagels_rows} == {bagels_summary["source_revision"]}
        and bagels_summary["content_downloaded"] is False
        and bagels_summary["split_counts"] == {"dev": 6993, "test": 6993}
        and bagels_target["use"] == "none"
        and bagels_target["licence_permits_use"] is False
        and bagels_target["status"] == "PENDING-EXTERNAL"
        and bagels_target["sizes"] == {"train": 0, "val": 0, "test": 0}
        and bagels_target["proposed_if_cleared"]["target_use"] == "gap-eval"
        and bagels_target["proposed_if_cleared"]["sizes"] == {"train": 0, "val": 6993, "test": 6993}
        and is_use_permitted("bagels", "evaluation") is False
        and bagels_data_files == ["bagels_split_manifest.csv"],
        {
            "manifest_sha256": bagels_sha,
            "fields": bagels_fields,
            "rows": len(bagels_rows),
            "splits": dict(bagels_counts),
            "content_downloaded": bagels_summary["content_downloaded"],
            "target_sizes": bagels_target["sizes"],
            "proposed_if_cleared": bagels_target["proposed_if_cleared"],
            "licence_permitted": is_use_permitted("bagels", "evaluation"),
            "bagels_files_in_m1_data": bagels_data_files,
        },
    )

    # ------------------------------------------------------------------
    # 5) CI width honesty + proposed compute cap arithmetic
    # ------------------------------------------------------------------
    ci = targets["ci_width"]
    expected_grid = [
        {"sigma": sigma, "half_width": round(1.96 * sigma / math.sqrt(500), 7)}
        for sigma in (0.05, 0.10, 0.20, 0.50)
    ]
    grid_actual = [
        {"sigma": float(row["sigma"]), "half_width": float(row["half_width"])}
        for row in ci["analytic_sensitivity"]
    ]
    grid_ok = len(grid_actual) == len(expected_grid) and all(
        math.isclose(a["sigma"], e["sigma"], abs_tol=1e-12)
        and math.isclose(a["half_width"], e["half_width"], abs_tol=5e-8)
        for a, e in zip(grid_actual, expected_grid)
    )
    report.check(
        "ci_width_has_no_pilot_and_recomputed_analytic_sensitivity",
        ci["pilot_run_exists"] is False
        and ci["status"] == "PENDING-EXTERNAL"
        and ci["empirical_half_width"] is None
        and ci["pilot_run"] is None
        and ci["n_for_planning"] == 500
        and grid_ok
        and "pilot_run_exists=false" in report_norm
        and "empirical_half_width=null" in report_norm
        and "0.0043827" in report_norm
        and "0.0438269" in report_norm
        and "0.1386" in report_norm
        and "0.2718" in report_norm
        and "not a pilot estimate" in report_norm.lower(),
        {"ci_width": {k: ci.get(k) for k in ("pilot_run_exists", "status", "empirical_half_width", "pilot_run", "n_for_planning")}, "grid": grid_actual, "expected": expected_grid},
    )

    budget = targets["compute_budget"]
    defaults = budget["training_defaults"]
    gpu = budget["gpu_hours"]
    expected_core_runs = len(defaults["core_models"]) * len(defaults["core_datasets_if_cleared"]) * len(defaults["training_seeds"])
    expected_long_runs = len(defaults["long_baseline_models"]) * len(defaults["core_datasets_if_cleared"]) * len(defaults["training_seeds"])
    expected_total_runs = expected_core_runs + expected_long_runs
    expected_cap = expected_total_runs * float(gpu["per_run_cap"]) + float(gpu["pilot_cap"])
    report.check(
        "compute_budget_proposed_cap_and_active_gpu_hours",
        budget["status"] == "PROPOSED_PENDING_EXTERNAL"
        and budget["question"] == "Q-10"
        and budget["gpu_available_locally"] is False
        and gpu["active_now"] == 0.0
        and gpu["core_runs_if_all_cleared"] == expected_core_runs == 36
        and gpu["long_baseline_runs_if_all_cleared"] == expected_long_runs == 24
        and gpu["total_training_runs_if_all_cleared"] == expected_total_runs == 60
        and math.isclose(float(gpu["total_gpu_hours_cap_if_all_cleared"]), expected_cap, abs_tol=1e-9)
        and math.isclose(expected_cap, 61.0, abs_tol=1e-9)
        and defaults["optimizer_steps_per_run"] == 2000
        and defaults["effective_batch_size"] == 16
        and targets["seeds"]["training_seeds"] == [42, 43, 44]
        and targets["seeds"]["n_training_seeds"] == 3
        and "61.0 GPU-h" in report_norm
        and "0.0 GPU-h" in report_norm
        and "PENDING-EXTERNAL" in report_norm
        and "Q-10" in report_norm,
        {
            "status": budget["status"],
            "question": budget["question"],
            "gpu_available_locally": budget["gpu_available_locally"],
            "active_now_gpu_hours": gpu["active_now"],
            "core_runs": expected_core_runs,
            "long_baseline_runs": expected_long_runs,
            "total_runs": expected_total_runs,
            "proposed_cap_gpu_hours": expected_cap,
            "optimizer_steps_per_run": defaults["optimizer_steps_per_run"],
            "effective_batch_size": defaults["effective_batch_size"],
            "training_seeds": targets["seeds"]["training_seeds"],
        },
    )

    # ------------------------------------------------------------------
    # 6) Evidence paths, report sections/values/hashes, M3-104 handoff
    # ------------------------------------------------------------------
    missing_evidence: list[str] = []
    for name, cfg in targets["datasets"].items():
        for item in cfg.get("evidence", []):
            if not (REPO_ROOT / item).exists():
                missing_evidence.append(f"{name}: {item}")
    for item in targets["contamination_control"]["evidence_files"]:
        if not (REPO_ROOT / item).exists():
            missing_evidence.append(f"contamination: {item}")
    for item in [targets["gap_eval"]["split_manifest"], targets["gap_eval"]["items_path"], targets["reproducibility_evidence"]["validation_script"]]:
        if not (REPO_ROOT / item).exists():
            missing_evidence.append(f"referenced: {item}")
    report.check(
        "all_referenced_evidence_paths_exist",
        not missing_evidence,
        {"missing": missing_evidence},
    )

    required_markers = [
        *REQUIRED_REPORT_SECTIONS,
        PROTOCOL_ID,
        "m1-v1",
        "protocol-v1",
        "M3-102",
        "M3-104",
        "M3-112",
        target_sha,
        EXPECTED_CORPUS_SHA,
        EXPECTED_RECENT_SHA,
        EXPECTED_LIMITGEN_SPLIT_SHA,
        EXPECTED_LIMITGEN_JSONL_SHA,
        EXPECTED_BAGELS_SHA,
        "arxiv",
        "pubmed",
        "scitldr",
        "multixscience",
        "bagels",
        "limitgen",
        "recent_test",
        "own_corpus",
        "5000 / 500 / 500",
        "6993",
        "train 0 / val 3485 / test 3561",
        "train 0 / val 0 / test 50",
        "train 0 / val 13 / test 13",
        "CC-BY-4.0",
        "UNKNOWN",
        "per-paper OK",
        "Q-09",
        "Q-10",
        "Q-06b",
        "Q-07",
        "PENDING-EXTERNAL",
        "seed 42",
        "42, 43, 44",
        "3 seeds",
        "1000 resamples",
        "95%",
        "paired bootstrap",
        "ROUGE-1",
        "ROUGE-2",
        "ROUGE-L",
        "BERTScore",
        "train_time_s",
        "params_total",
        "params_trainable",
        "macro_f1",
        "61.0 GPU-h",
        "0.0 GPU-h",
        "36 core",
        "24 long-baseline",
        "2000",
        "pilot_run_exists=false",
        "empirical_half_width=null",
        "0.1386",
        "0.2718",
        "2026-10-30T04:34:32Z",
        "2026-10-30",
        "2026-10-28T04:34:32Z",
        "48-hour",
        "valid_for_all_evaluated_models=false",
        "all_evaluated_model_cutoffs_recorded=false",
        "m3_112_full_claim_permitted=false",
        "PARTIAL",
        "ContaminationGateError",
        "closed-model",
        "closed-corpus",
        "8-gram",
        "37 reference PDFs",
        "H1",
        "H2",
        "H3",
        "H4",
        "H5",
        "PROPOSED_PENDING_APPROVAL",
        "NOT_RUN",
        "git tag -a protocol-m1-v1",
    ]
    missing_markers = [marker for marker in required_markers if marker not in report_norm]
    report.check(
        "protocol_report_present_with_required_sections_values_hashes_caveats",
        bool(report_text) and not missing_markers and report_sha is not None,
        {
            "report_path": rel(report_path),
            "report_sha256": report_sha,
            "targets_sha256_recorded_in_report": target_sha in report_norm,
            "markers_checked": len(required_markers),
            "missing_markers": missing_markers,
        },
    )

    # ------------------------------------------------------------------
    # 7) Dataset totals summary sanity (prevent accidental positive blocked)
    # ------------------------------------------------------------------
    sizes = dataset_sizes(targets)
    blocked_zero = all(
        sizes[name] == {"train": 0, "val": 0, "test": 0}
        for name in ("arxiv", "pubmed", "scitldr", "multixscience", "bagels")
    )
    report.check(
        "blocked_datasets_have_zero_active_sizes_and_only_declared_active_ones",
        blocked_zero
        and sizes["limitgen"] == {"train": 0, "val": 3485, "test": 3561}
        and sizes["recent_test"] == {"train": 0, "val": 0, "test": 50}
        and sizes["own_corpus"] == {"train": 0, "val": 13, "test": 13},
        {"datasets": sizes},
    )

    # ------------------------------------------------------------------
    # Result + console output
    # ------------------------------------------------------------------
    passed = not report.errors
    result = {
        "task": "M1-010",
        "generated_utc": generated_utc,
        "passed": passed,
        "errors": report.errors,
        "checks": report.checks,
        "summary": {
            "protocol_id": targets["protocol_id"],
            "protocol_version": targets["protocol_version"],
            "status": targets["status"],
            "frozen_on": targets["frozen_on"],
            "targets_path": rel(targets_path),
            "targets_sha256": target_sha,
            "report_path": rel(report_path),
            "report_sha256": report_sha,
            "approval_q09": {
                "approval_status": approval["approval_status"],
                "approved": approval["approved"],
            },
            "datasets": sizes,
            "hypotheses": [
                {"id": h["id"], "status": h["status"], "evidence_status": h["evidence_status"]}
                for h in hypotheses
            ],
            "ci_width": {
                "pilot_run_exists": ci["pilot_run_exists"],
                "status": ci["status"],
                "empirical_half_width": ci["empirical_half_width"],
                "analytic_n": ci["n_for_planning"],
            },
            "compute_budget": {
                "status": budget["status"],
                "question": budget["question"],
                "active_now_gpu_hours": gpu["active_now"],
                "proposed_cap_gpu_hours": gpu["total_gpu_hours_cap_if_all_cleared"],
                "total_runs_if_all_cleared": gpu["total_training_runs_if_all_cleared"],
            },
            "contamination_gate": {
                "status": gate_status["status"],
                "m3_112_full_claim_permitted": gate_status["m3_112_full_claim_permitted"],
                "closed_model_caveat_required": gate_status["closed_model_caveat_required"],
                "require_full_raised": gate_raised,
            },
        },
        "evidence_dir": rel(evidence_dir),
    }
    out_path = evidence_dir / "protocol_validation.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, ensure_ascii=False))
    print(f"checks={len(report.checks)} passed={passed}")
    if report.errors:
        for error in report.errors[:30]:
            print("ERROR:", error)
        return 1
    print(f"wrote {rel(out_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
