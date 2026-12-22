"""Tests for the frozen M1-010 protocol targets loader and invariants."""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import re
from pathlib import Path

import pytest

from csmc07.manifest import load_manifest, parse_bool, validate_manifest
from csmc07.targets import (
    DEFAULT_TARGETS_PATH,
    EXPECTED_DATASETS,
    EXPECTED_HYPOTHESES,
    TargetsError,
    dataset_sizes,
    load_targets,
    targets_sha256,
    validate_targets,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CORPUS_CSV = REPO_ROOT / "m1" / "data" / "corpus_manifest.csv"
RECENT_CSV = REPO_ROOT / "m1" / "data" / "recent_test_set.csv"
LIMITGEN_SPLIT_CSV = REPO_ROOT / "m1" / "data" / "limitgen_split_manifest.csv"
LIMITGEN_JSONL = REPO_ROOT / "m1" / "data" / "external_limitations_eval.jsonl"
BAGELS_CSV = REPO_ROOT / "m1" / "data" / "bagels_split_manifest.csv"
REPORT_PATH = REPO_ROOT / "m1" / "reports" / "PROTOCOL.md"
VALIDATION_PATH = REPO_ROOT / "results" / "M1-010" / "protocol_validation.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@pytest.fixture(scope="module")
def targets() -> dict:
    return load_targets()


def _mutated(targets: dict) -> dict:
    return copy.deepcopy(targets)


def test_frozen_metadata_tags_and_blank_q09_approval(targets):
    assert targets["schema_version"] == 1
    assert targets["protocol_id"] == "protocol-m1-v1"
    assert targets["protocol_version"] == "m1-v1"
    assert targets["status"] == "FROZEN"
    assert targets["frozen_on"] == "2026-12-20"
    tags = targets["protocol_tags"]
    assert tags["m1_freeze_tag"] == "protocol-m1-v1"
    assert tags["m3_equal_budget_freeze_tag_later"] == "protocol-v1"
    assert "M3-104" in tags["m3_note"]

    approval = targets["approval"]
    assert approval["question"] == "Q-09"
    assert approval["approval_status"] == "PENDING-EXTERNAL"
    assert approval["approved"] is False
    for field in (
        "team_approver",
        "team_signature",
        "team_date",
        "guide_approver",
        "guide_signature",
        "guide_date",
        "approval_record_path",
    ):
        assert approval[field] is None, f"approval.{field} must remain blank"
    assert "PROPOSED" in approval["statement"] or "proposed" in approval["statement"]


def test_dataset_sizes_fail_closed_and_active_roles(targets):
    sizes = dataset_sizes(targets)
    assert set(sizes) == set(EXPECTED_DATASETS) == set(targets["datasets"])
    for name in ("arxiv", "pubmed", "scitldr", "multixscience", "bagels"):
        cfg = targets["datasets"][name]
        assert cfg["use"] == "none"
        assert cfg["status"] == "PENDING-EXTERNAL"
        assert cfg["licence_permits_use"] is False
        assert sizes[name] == {"train": 0, "val": 0, "test": 0}
        assert cfg["blocker"].strip()
        proposal = cfg["proposed_if_cleared"]
        assert proposal["target_use"] in {"summarisation-eval", "gap-eval"}
        assert sum(proposal["sizes"].values()) > 0

    assert sizes["limitgen"] == {"train": 0, "val": 3485, "test": 3561}
    assert targets["datasets"]["limitgen"]["use"] == "gap-eval"
    assert targets["datasets"]["limitgen"]["licence_status"] == "CC-BY-4.0"
    assert sizes["recent_test"] == {"train": 0, "val": 0, "test": 50}
    assert sizes["own_corpus"] == {"train": 0, "val": 13, "test": 13}
    assert targets["datasets"]["bagels"]["proposed_if_cleared"] == {
        "target_use": "gap-eval",
        "sizes": {"train": 0, "val": 6993, "test": 6993},
        "selection_rule": targets["datasets"]["bagels"]["proposed_if_cleared"]["selection_rule"],
    }


def test_hypotheses_are_proposed_and_not_run(targets):
    nt = targets["numeric_targets"]
    assert nt["approval_status"] == "PENDING-EXTERNAL"
    assert nt["approval_question"] == "Q-09"
    hyps = nt["hypotheses"]
    assert [h["id"] for h in hyps] == list(EXPECTED_HYPOTHESES)
    for hyp in hyps:
        assert hyp["status"] == "PROPOSED_PENDING_APPROVAL"
        assert hyp["evidence_status"] == "NOT_RUN"
        assert set(hyp["applies_to"]) <= set(EXPECTED_DATASETS)
        assert "NOT_RUN" not in hyp["statement"]  # status is a field, not prose only


def test_ci_width_honest_no_pilot_and_analytic_grid(targets):
    ci = targets["ci_width"]
    assert ci["pilot_run_exists"] is False
    assert ci["status"] == "PENDING-EXTERNAL"
    assert ci["empirical_half_width"] is None
    assert ci["pilot_run"] is None
    assert ci["n_for_planning"] == 500
    rows = ci["analytic_sensitivity"]
    assert [float(r["sigma"]) for r in rows] == [0.05, 0.10, 0.20, 0.50]
    for row in rows:
        expected = round(1.96 * float(row["sigma"]) / 500**0.5, 7)
        assert float(row["half_width"]) == pytest.approx(expected, abs=5e-8)
    assert "pilot" in ci["required_pilot"].lower()


def test_compute_budget_proposed_cap_arithmetic(targets):
    budget = targets["compute_budget"]
    assert budget["status"] == "PROPOSED_PENDING_EXTERNAL"
    assert budget["question"] == "Q-10"
    assert budget["gpu_available_locally"] is False
    defaults = budget["training_defaults"]
    assert defaults["optimizer_steps_per_run"] == 2000
    assert defaults["effective_batch_size"] == 16
    assert defaults["training_seeds"] == targets["seeds"]["training_seeds"] == [42, 43, 44]
    gpu = budget["gpu_hours"]
    assert gpu["active_now"] == 0.0
    assert gpu["core_runs_if_all_cleared"] == 36
    assert gpu["long_baseline_runs_if_all_cleared"] == 24
    assert gpu["total_training_runs_if_all_cleared"] == 60
    assert gpu["total_gpu_hours_cap_if_all_cleared"] == pytest.approx(
        60 * gpu["per_run_cap"] + gpu["pilot_cap"]
    )
    assert gpu["total_gpu_hours_cap_if_all_cleared"] == pytest.approx(61.0)


def test_targets_hash_and_report_sync(targets):
    digest = targets_sha256()
    assert SHA256_RE.match(digest)
    assert digest == hashlib.sha256(DEFAULT_TARGETS_PATH.read_bytes()).hexdigest()
    assert digest == targets_sha256(DEFAULT_TARGETS_PATH)
    report = REPORT_PATH.read_text(encoding="utf-8")
    assert digest in report
    assert "protocol-m1-v1" in report and "protocol-v1" in report
    assert "Q-09" in report and "Q-07" in report and "Q-10" in report and "Q-06b" in report
    assert "valid_for_all_evaluated_models=false" in " ".join(report.split())


def test_validator_rejects_fabricated_approval(targets):
    bad = _mutated(targets)
    bad["approval"]["approved"] = True
    with pytest.raises(TargetsError, match="approval"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["approval"]["team_signature"] = "A. Person"
    with pytest.raises(TargetsError, match="team_signature"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["numeric_targets"]["hypotheses"][0]["status"] = "APPROVED"
    bad["numeric_targets"]["hypotheses"][0]["evidence_status"] = "PASSED"
    with pytest.raises(TargetsError, match="PROPOSED_PENDING_APPROVAL"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["numeric_targets"]["hypotheses"][0]["result"] = 0.5
    with pytest.raises(TargetsError, match="outcome-like"):
        validate_targets(bad)


def test_validator_rejects_blocked_dataset_activation(targets):
    bad = _mutated(targets)
    arxiv = bad["datasets"]["arxiv"]
    arxiv["use"] = "summarisation-eval"
    arxiv["status"] = "ACTIVE"
    arxiv["licence_permits_use"] = True
    arxiv["blocker"] = None
    arxiv["sizes"] = {"train": 5000, "val": 500, "test": 500}
    with pytest.raises(TargetsError, match="arxiv"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["datasets"]["bagels"]["use"] = "gap-eval"
    with pytest.raises(TargetsError, match="bagels"):
        validate_targets(bad)


def test_validator_rejects_zero_active_or_inconsistent_roles(targets):
    bad = _mutated(targets)
    bad["datasets"]["limitgen"]["sizes"] = {"train": 0, "val": 0, "test": 0}
    with pytest.raises(TargetsError, match="limitgen"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["datasets"]["recent_test"]["sizes"]["train"] = 1
    with pytest.raises(TargetsError, match="recent_test"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["datasets"]["limitgen"]["sizes"]["train"] = 100
    with pytest.raises(TargetsError, match="limitgen"):
        validate_targets(bad)


def test_validator_rejects_claimed_pilot_or_bad_ci_grid(targets):
    bad = _mutated(targets)
    bad["ci_width"]["pilot_run_exists"] = True
    bad["ci_width"]["empirical_half_width"] = 0.01
    with pytest.raises(TargetsError, match="pilot"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["ci_width"]["analytic_sensitivity"][0]["half_width"] = 0.02
    with pytest.raises(TargetsError, match="half_width"):
        validate_targets(bad)


def test_validator_rejects_bad_budget_or_missing_dataset(targets):
    bad = _mutated(targets)
    bad["compute_budget"]["gpu_hours"]["total_gpu_hours_cap_if_all_cleared"] = 50.0
    with pytest.raises(TargetsError, match="total_gpu_hours_cap"):
        validate_targets(bad)

    bad = _mutated(targets)
    bad["compute_budget"]["gpu_hours"]["active_now"] = 2.0
    with pytest.raises(TargetsError, match="active_now"):
        validate_targets(bad)

    bad = _mutated(targets)
    del bad["datasets"]["own_corpus"]
    with pytest.raises(TargetsError, match="datasets must be exactly"):
        validate_targets(bad)


def test_frozen_sizes_match_tracked_manifest_evidence(targets):
    corpus = load_manifest(CORPUS_CSV)
    validate_manifest(corpus)
    assert len(corpus) == 26
    assert all(r["licence_status"] == "OK" for r in corpus)
    assert sum(parse_bool(r["in_gap_dev"]) for r in corpus) == 13
    assert sum(parse_bool(r["in_gap_test"]) for r in corpus) == 13
    assert sum(parse_bool(r["in_parser_testset"]) for r in corpus) == 16
    assert sum(parse_bool(r["in_synthesis_set"]) for r in corpus) == 21

    with RECENT_CSV.open(encoding="utf-8", newline="") as fh:
        recent = list(csv.DictReader(fh))
    assert len(recent) == 50
    assert all(r["licence_status"] == "OK" for r in recent)
    assert hashlib.sha256(RECENT_CSV.read_bytes()).hexdigest() == (
        "f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5"
    )

    with LIMITGEN_SPLIT_CSV.open(encoding="utf-8", newline="") as fh:
        split_rows = list(csv.DictReader(fh))
    assert len(split_rows) == 1442
    items = [json.loads(line) for line in LIMITGEN_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(items) == 7046
    assert sum(1 for x in items if x["subset"] == "syn" and x["split"] == "dev") == 493
    assert sum(1 for x in items if x["subset"] == "syn" and x["split"] == "test") == 507
    assert sum(1 for x in items if x["subset"] == "human" and x["split"] == "dev") == 2992
    assert sum(1 for x in items if x["subset"] == "human" and x["split"] == "test") == 3054
    mapped = [x for x in items if x.get("mapped_label") is not None]
    assert len(mapped) == 4662
    assert len(items) - len(mapped) == 2384

    with BAGELS_CSV.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == ["item_id", "folder", "split", "seed", "source_revision"]
        bagels = list(reader)
    assert len(bagels) == 13986
    assert sum(r["split"] == "dev" for r in bagels) == 6993
    assert sum(r["split"] == "test" for r in bagels) == 6993


def test_protocol_validation_evidence_exists_and_passes():
    assert VALIDATION_PATH.exists()
    payload = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    assert payload["task"] == "M1-010"
    assert payload["passed"] is True
    assert payload["errors"] == []
    assert payload["summary"]["targets_sha256"] == targets_sha256()
    assert payload["summary"]["approval_q09"] == {
        "approval_status": "PENDING-EXTERNAL",
        "approved": False,
    }
    assert payload["summary"]["contamination_gate"]["m3_112_full_claim_permitted"] is False


def test_load_targets_rejects_missing_or_invalid_yaml(tmp_path):
    with pytest.raises(TargetsError, match="not found"):
        load_targets(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: [unclosed\n", encoding="utf-8")
    with pytest.raises(TargetsError, match="Invalid YAML"):
        load_targets(bad)
    not_map = tmp_path / "list.yaml"
    not_map.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(TargetsError, match="mapping"):
        load_targets(not_map)
