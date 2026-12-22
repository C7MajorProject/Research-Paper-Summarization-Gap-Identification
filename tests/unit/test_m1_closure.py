"""Tests for the M1-008 closure report and closure verifier."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORT_PATH = REPO_ROOT / "m1" / "reports" / "M1_CLOSURE.md"
SCRIPT_PATH = REPO_ROOT / "m1" / "scripts" / "check_m1_closure.py"
CLOSURE_JSON = REPO_ROOT / "results" / "M1-008" / "closure_validation.json"
VERIFICATION_CONSOLE = (
    REPO_ROOT / "results" / "M1-008" / "verification_console.txt"
)

REQUIRED_TOKENS = [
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
REQUIRED_OUTPUTS = [
    "results/M1-008/closure_validation.json",
    "results/M1-008/verification_console.txt",
    "results/M1-008/test_log.txt",
]
EXPECTED_CHECKS = [
    "required_artefacts_exist",
    "closure_report_has_requirements_and_artefact_index",
    "registry_matches_fail_closed_decisions",
    "decisions_check_m1_006_passes",
    "seed_corpus_manifest_consistent",
    "shortlist_licence_and_approval_pending_human",
    "limitgen_gap_eval_evidence_consistent",
    "bagels_id_only_blocked_consistent",
    "recent_test_validation_and_final_audit_pass",
    "recent_test_contamination_gate_blocks_full_claim",
    "protocol_targets_frozen_and_validation_passes",
    "protocol_no_approval_and_hypotheses_proposed",
    "data_cards_script_generated_and_hashes_match",
    "no_fabricated_approval_claim",
    "m1_001_claim_audit_recorded",
]
EXPECTED_REQUIREMENTS = ["M1-R1", "M1-R2", "M1-R3", "M1-R4", "M1-R5", "M1-R6"]
EXPECTED_BLOCKERS = [
    "Q-03",
    "Q-05",
    "Q-06b",
    "Q-07",
    "Q-09",
    "Q-10",
    "licences",
    "shortlist",
    "M1-006",
    "recent_test_handoff",
    "CI_width",
    "M2-022/023",
    "M2-031",
    "M2-semanticscholar",
]


def _load_module():
    spec = importlib.util.spec_from_file_location("check_m1_closure", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _payload() -> dict:
    return json.loads(CLOSURE_JSON.read_text(encoding="utf-8"))


def test_closure_report_traceability_tokens():
    text = REPORT_PATH.read_text(encoding="utf-8")
    for token in REQUIRED_TOKENS:
        assert token in text, f"missing report token: {token}"
    for output in REQUIRED_OUTPUTS:
        assert output in text, f"missing closure output path: {output}"
    assert "No team or guide approval is claimed." in text
    assert "no claim of approval" in text.lower()


def test_closure_report_separates_statuses_without_validation_claim():
    text = REPORT_PATH.read_text(encoding="utf-8")
    assert "### 3.1 Completed" in text
    assert "### 3.2 Tested" in text
    assert "### 3.3 Validated" in text
    assert "None claimed for M1" in text
    assert "VALIDATED not claimed" in text
    for requirement in EXPECTED_REQUIREMENTS:
        row = next(
            line for line in text.splitlines() if line.startswith(f"| **{requirement}**")
        )
        cells = [cell.strip() for cell in row.split("|")]
        status_cell = cells[4]
        assert "**VALIDATED**" not in status_cell
    # The two approval-gated requirements state their pending blockers.
    r5 = next(line for line in text.splitlines() if line.startswith("| **M1-R5**"))
    assert "FROZEN and TESTED" in r5 and "PENDING-EXTERNAL" in r5
    r4 = next(line for line in text.splitlines() if line.startswith("| **M1-R4**"))
    assert "**TESTED**" in r4 and "VALIDATED not claimed" in r4


def test_closure_report_lists_every_artefact_index_path():
    module = _load_module()
    text = REPORT_PATH.read_text(encoding="utf-8")
    for path, _role in module.ARTEFACT_INDEX:
        assert path in text, f"artefact index path missing from report: {path}"
        assert (REPO_ROOT / path).is_file(), f"artefact index path missing on disk: {path}"


def test_closure_validation_payload_passes():
    assert CLOSURE_JSON.is_file()
    raw = CLOSURE_JSON.read_text(encoding="utf-8")
    payload = json.loads(raw)
    assert payload["task"] == "M1-008"
    assert payload["closure_report"] == "m1/reports/M1_CLOSURE.md"
    assert payload["overall_passed"] is True
    assert payload["failed_checks"] == []
    assert [c["name"] for c in payload["checks"]] == EXPECTED_CHECKS
    assert len(payload["checks"]) == 15
    assert all(c["passed"] is True for c in payload["checks"])
    assert '"approved": true' not in raw


def test_closure_validation_requirements_and_artefact_entries():
    payload = _payload()
    requirements = payload["requirements"]
    assert list(requirements) == EXPECTED_REQUIREMENTS
    for key, entry in requirements.items():
        assert entry["official"]
        assert entry["recorded_state"]
        assert entry["pending"]
        assert entry["evidence"], f"{key} has no evidence links"
        for rel in entry["evidence"]:
            assert (REPO_ROOT / rel).is_file(), f"{key} evidence missing: {rel}"

    assert requirements["M1-R1"]["recorded_state"].startswith("PENDING-EXTERNAL")
    assert requirements["M1-R2"]["recorded_state"].startswith("PENDING-EXTERNAL")
    assert "TESTED" in requirements["M1-R3"]["recorded_state"]
    assert "PENDING-EXTERNAL" in requirements["M1-R3"]["recorded_state"]
    assert "TESTED" in requirements["M1-R4"]["recorded_state"]
    assert "PENDING-EXTERNAL" in requirements["M1-R4"]["recorded_state"]
    assert "VALIDATED" not in requirements["M1-R4"]["recorded_state"]
    assert "FROZEN" in requirements["M1-R5"]["recorded_state"]
    assert "PENDING-EXTERNAL" in requirements["M1-R5"]["recorded_state"]
    assert requirements["M1-R6"]["recorded_state"] == "TESTED"

    module = _load_module()
    assert [
        (entry["path"], entry["role"]) for entry in payload["artefact_index"]
    ] == module.ARTEFACT_INDEX
    for entry in payload["artefact_index"]:
        assert (REPO_ROOT / entry["path"]).is_file()

    assert set(payload["blockers"]) == set(EXPECTED_BLOCKERS)
    assert "Ollama" in payload["blockers"]["Q-07"]
    assert "valid_for_all_evaluated_models=false" in payload["blockers"]["Q-07"]
    assert "approval" in payload["blockers"]["Q-09"]
    assert "61.0 GPU-h" in payload["blockers"]["Q-10"]
    assert payload["blockers"]["Q-07"]
    assert payload["blockers"]["licences"]


def test_closure_script_rerun_passes_in_temp_dir(tmp_path):
    out_dir = tmp_path / "m1-008"
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--out-dir", str(out_dir)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "15 total, 15 passed, 0 failed" in result.stdout
    assert "M1-008 closure verification passed" in result.stdout
    fresh = json.loads((out_dir / "closure_validation.json").read_text(encoding="utf-8"))
    committed = _payload()
    assert fresh["overall_passed"] is True
    assert fresh["failed_checks"] == []
    assert [c["name"] for c in fresh["checks"]] == EXPECTED_CHECKS
    assert all(c["passed"] is True for c in fresh["checks"])
    # Non-deterministic generated_utc is expected; all governance content is stable.
    assert fresh["requirements"] == committed["requirements"]
    assert fresh["artefact_index"] == committed["artefact_index"]
    assert fresh["blockers"] == committed["blockers"]


def test_closure_script_fails_on_tampered_report(tmp_path, monkeypatch):
    module = _load_module()
    tampered = tmp_path / "tampered_closure.md"
    tampered.write_text(
        REPORT_PATH.read_text(encoding="utf-8").replace("M1-R6", "M1-RX"),
        encoding="utf-8",
    )
    monkeypatch.setattr(module, "CLOSURE_REPORT", str(tampered))
    out_dir = tmp_path / "out"
    rc = module.main(["--out-dir", str(out_dir)])
    assert rc == 1
    payload = json.loads(
        (out_dir / "closure_validation.json").read_text(encoding="utf-8")
    )
    assert payload["overall_passed"] is False
    assert "closure_report_has_requirements_and_artefact_index" in payload["failed_checks"]
    assert all(
        c["passed"] for c in payload["checks"] if c["name"] != "closure_report_has_requirements_and_artefact_index"
    )


def test_closure_outputs_exist_and_console_records_passing_run():
    assert CLOSURE_JSON.is_file()
    assert VERIFICATION_CONSOLE.is_file()
    console = VERIFICATION_CONSOLE.read_text(encoding="utf-8")
    assert "15 total, 15 passed, 0 failed" in console
    assert "M1-008 closure verification passed" in console
    for name in EXPECTED_CHECKS:
        assert f"PASS {name}" in console
