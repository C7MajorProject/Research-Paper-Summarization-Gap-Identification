"""Frozen M1-010 protocol targets loader and structural validator.

``config/m3/targets.yaml`` is the machine-readable pre-registration for M3
(protocol ``protocol-m1-v1``).  M3-102/M3-104 and downstream consumers must
read dataset sizes, seeds and proposed hypotheses from this file rather than
duplicating them in code.

The validator is deliberately fail-closed:
    * blocked/UNKNOWN-licence datasets must have ``use == "none"``,
      ``licence_permits_use == False`` and zero active sizes (conditional
      ``proposed_if_cleared`` sizes are kept separate and cannot activate
      themselves);
    * Q-09 approval fields must remain blank/null with
      ``approval_status == "PENDING-EXTERNAL"``;
    * every numeric target is a proposed hypothesis with status
      ``PROPOSED_PENDING_APPROVAL`` and ``evidence_status == "NOT_RUN"``;
    * no pilot run may be claimed to exist at freeze (the empirical CI width
      is null; only the analytic planning sensitivity grid is permitted);
    * the proposed GPU-hour cap arithmetic must match its listed components.

This module only validates the YAML structure and internal invariants.  The
independent cross-check against tracked manifests, registry, M1-007/M1-009
evidence and ``m1/reports/PROTOCOL.md`` lives in
``m1/scripts/validate_protocol.py``.
"""
from __future__ import annotations

import hashlib
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TARGETS_PATH = REPO_ROOT / "config" / "m3" / "targets.yaml"

EXPECTED_DATASETS: tuple[str, ...] = (
    "arxiv",
    "pubmed",
    "scitldr",
    "multixscience",
    "bagels",
    "limitgen",
    "recent_test",
    "own_corpus",
)
EXPECTED_HYPOTHESES = ("H1", "H2", "H3", "H4", "H5")
VALID_USES = frozenset({"none", "summarisation-eval", "gap-eval"})
PROTOCOL_ID = "protocol-m1-v1"
PROTOCOL_VERSION = "m1-v1"
M3_EQUAL_BUDGET_TAG = "protocol-v1"


class TargetsError(ValueError):
    """Raised when the frozen protocol targets file is missing or invalid."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sizes_valid(sizes: Any, *, require_positive_total: bool = False) -> tuple[bool, list[str]]:
    problems: list[str] = []
    if not isinstance(sizes, dict):
        return False, ["sizes must be a mapping with train/val/test"]
    if set(sizes) != {"train", "val", "test"}:
        problems.append(f"sizes must have exactly train/val/test keys, got {sorted(sizes)}")
    for split in ("train", "val", "test"):
        value = sizes.get(split)
        if not _is_int(value) or value < 0:
            problems.append(f"sizes.{split} must be a non-negative integer, got {value!r}")
    if not problems and require_positive_total and sum(sizes[s] for s in ("train", "val", "test")) <= 0:
        problems.append("active dataset sizes must have a positive total")
    return not problems, problems


def _parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def load_targets(path: str | Path | None = None, *, validate: bool = True) -> dict[str, Any]:
    """Load ``targets.yaml`` and (by default) validate it structurally.

    Raises :class:`TargetsError` for missing files, invalid YAML, a non-mapping
    root, or any structural/invariant violation.
    """
    resolved = Path(path) if path is not None else DEFAULT_TARGETS_PATH
    if not resolved.exists():
        raise TargetsError(f"Targets file not found: {resolved}")
    try:
        raw = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise TargetsError(f"Invalid YAML in {resolved}: {exc}") from exc
    if not isinstance(raw, dict):
        raise TargetsError(f"Targets root must be a mapping: {resolved}")
    if validate:
        validate_targets(raw)
    return raw


def targets_sha256(path: str | Path | None = None) -> str:
    """Return the SHA-256 hex digest of the frozen targets YAML file."""
    resolved = Path(path) if path is not None else DEFAULT_TARGETS_PATH
    return hashlib.sha256(resolved.read_bytes()).hexdigest()


def dataset_sizes(data: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Return a copy of active per-dataset ``{train, val, test}`` sizes.

    Returns only active sizes as declared in the frozen file.  Blocked
    datasets are present with zeros; this helper never reads conditional
    ``proposed_if_cleared`` sizes.
    """
    datasets = data.get("datasets") if isinstance(data, dict) else None
    if not isinstance(datasets, dict):
        raise TargetsError("targets data has no datasets mapping")
    out: dict[str, dict[str, int]] = {}
    for name, cfg in datasets.items():
        if not isinstance(cfg, dict) or not isinstance(cfg.get("sizes"), dict):
            raise TargetsError(f"dataset {name!r} has no sizes mapping")
        out[name] = {s: cfg["sizes"][s] for s in ("train", "val", "test")}
    return out


def validate_targets(data: dict[str, Any]) -> None:
    """Validate targets structure and pre-registration invariants.

    Raises :class:`TargetsError` with all detected problems.  Does not mutate
    ``data``.
    """
    if not isinstance(data, dict):
        raise TargetsError("targets root must be a mapping")
    errors: list[str] = []
    add = errors.append

    required_top = [
        "schema_version",
        "protocol_id",
        "protocol_version",
        "status",
        "frozen_on",
        "freeze_scope",
        "supersedes",
        "protocol_tags",
        "approval",
        "global",
        "datasets",
        "metrics",
        "statistics",
        "seeds",
        "numeric_targets",
        "ci_width",
        "compute_budget",
        "comparison",
        "reproducibility",
        "gap_eval",
        "contamination_control",
        "reproducibility_evidence",
    ]
    for key in required_top:
        if key not in data:
            add(f"missing top-level key {key!r}")
    if errors:
        raise TargetsError("Invalid targets config: " + "; ".join(errors))

    if data.get("schema_version") != 1 or isinstance(data.get("schema_version"), bool):
        add("schema_version must be integer 1")
    if data.get("protocol_id") != PROTOCOL_ID:
        add(f"protocol_id must be {PROTOCOL_ID!r}")
    if data.get("protocol_version") != PROTOCOL_VERSION:
        add(f"protocol_version must be {PROTOCOL_VERSION!r}")
    if data.get("status") != "FROZEN":
        add("status must be 'FROZEN' (pre-registration freeze, not human approval)")
    frozen_on = data.get("frozen_on")
    if not isinstance(frozen_on, str):
        add("frozen_on must be an ISO date string")
    else:
        try:
            date.fromisoformat(frozen_on)
        except ValueError:
            add(f"frozen_on is not an ISO date: {frozen_on!r}")
    if not _nonempty_str(data.get("freeze_scope")):
        add("freeze_scope must be a non-empty string")
    if data.get("supersedes") is not None and not _nonempty_str(data.get("supersedes")):
        add("supersedes must be null or a non-empty string")

    # Protocol tags: M1 freeze now, M3-104 equal-budget freeze later.
    tags = data.get("protocol_tags")
    if not isinstance(tags, dict):
        add("protocol_tags must be a mapping")
    else:
        if tags.get("m1_freeze_tag") != PROTOCOL_ID:
            add(f"protocol_tags.m1_freeze_tag must be {PROTOCOL_ID!r}")
        if tags.get("m3_equal_budget_freeze_tag_later") != M3_EQUAL_BUDGET_TAG:
            add(f"protocol_tags.m3_equal_budget_freeze_tag_later must be {M3_EQUAL_BUDGET_TAG!r}")
        if not _nonempty_str(tags.get("m3_note")) or M3_EQUAL_BUDGET_TAG not in str(tags.get("m3_note")):
            add("protocol_tags.m3_note must describe the later M3-104 protocol-v1 freeze")

    # Q-09 approval: blank/null fields are mandatory until a human signs.
    approval = data.get("approval")
    if not isinstance(approval, dict):
        add("approval must be a mapping")
    else:
        if approval.get("question") != "Q-09":
            add("approval.question must be 'Q-09'")
        if approval.get("approval_status") != "PENDING-EXTERNAL":
            add("approval.approval_status must be 'PENDING-EXTERNAL'")
        if approval.get("approved") is not False:
            add("approval.approved must be false at protocol-m1-v1 freeze")
        for field in ("team_approver", "team_signature", "team_date", "guide_approver", "guide_signature", "guide_date", "approval_record_path"):
            if approval.get(field) is not None:
                add(f"approval.{field} must be null/blank (no approval may be fabricated)")
        statement = approval.get("statement")
        if not _nonempty_str(statement):
            add("approval.statement must be non-empty")
        elif "PROPOSED" not in str(statement) and "proposed" not in str(statement):
            add("approval.statement must state that targets are proposed, not approved")

    # Global seeds.
    glob = data.get("global")
    if not isinstance(glob, dict):
        add("global must be a mapping")
    else:
        for field in ("master_seed", "split_seed", "data_subsample_seed", "bootstrap_seed"):
            if glob.get(field) != 42 or isinstance(glob.get(field), bool):
                add(f"global.{field} must be seed 42")
        if not _nonempty_str(glob.get("evidence_root")):
            add("global.evidence_root must be non-empty")
        if glob.get("targets_config") != "config/m3/targets.yaml":
            add("global.targets_config must be 'config/m3/targets.yaml'")

    # Datasets and fail-closed licence/size invariants.
    datasets = data.get("datasets")
    dataset_names: set[str] = set()
    if not isinstance(datasets, dict):
        add("datasets must be a mapping")
    else:
        dataset_names = set(datasets)
        if dataset_names != set(EXPECTED_DATASETS):
            add(f"datasets must be exactly {sorted(EXPECTED_DATASETS)}, got {sorted(dataset_names)}")
        for name, cfg in datasets.items():
            prefix = f"datasets.{name}"
            if not isinstance(cfg, dict):
                add(f"{prefix} must be a mapping")
                continue
            for field in (
                "display_name",
                "registry_ids",
                "use",
                "status",
                "licence_status",
                "licence_permits_use",
                "licence_evidence_url",
                "blocker",
                "sizes",
                "seed",
                "subset_definition",
                "selection_rule",
                "split_manifest",
                "evidence",
                "preprocessing",
                "notes",
            ):
                if field not in cfg:
                    add(f"{prefix} missing key {field!r}")
            use = cfg.get("use")
            if use not in VALID_USES:
                add(f"{prefix}.use must be one of {sorted(VALID_USES)}, got {use!r}")
            if not _nonempty_str(cfg.get("display_name")):
                add(f"{prefix}.display_name must be non-empty")
            if not _nonempty_str(cfg.get("licence_status")):
                add(f"{prefix}.licence_status must be non-empty")
            permit = cfg.get("licence_permits_use")
            if not isinstance(permit, bool):
                add(f"{prefix}.licence_permits_use must be boolean")
            registry_ids = cfg.get("registry_ids")
            if not isinstance(registry_ids, list) or not registry_ids or not all(_nonempty_str(x) for x in registry_ids):
                add(f"{prefix}.registry_ids must be a non-empty list of strings")
            if not _nonempty_str(cfg.get("subset_definition")):
                add(f"{prefix}.subset_definition must be non-empty")
            if not _nonempty_str(cfg.get("selection_rule")):
                add(f"{prefix}.selection_rule must be non-empty")
            if not _nonempty_str(cfg.get("preprocessing")):
                add(f"{prefix}.preprocessing must be non-empty")
            if not _nonempty_str(cfg.get("notes")):
                add(f"{prefix}.notes must be non-empty")
            if cfg.get("seed") != 42 or isinstance(cfg.get("seed"), bool):
                add(f"{prefix}.seed must be 42")
            evidence = cfg.get("evidence")
            if not isinstance(evidence, list) or not evidence or not all(_nonempty_str(x) for x in evidence):
                add(f"{prefix}.evidence must be a non-empty list of paths/references")
            split_manifest = cfg.get("split_manifest")
            if split_manifest is not None and not _nonempty_str(split_manifest):
                add(f"{prefix}.split_manifest must be null or a non-empty path")

            sizes_ok, size_problems = _sizes_valid(cfg.get("sizes"))
            for problem in size_problems:
                add(f"{prefix}.{problem}")
            licence_text = str(cfg.get("licence_status", "")).upper()
            if "UNKNOWN" in licence_text:
                if permit is not False:
                    add(f"{prefix}: UNKNOWN licence must have licence_permits_use=false")
                if use != "none":
                    add(f"{prefix}: UNKNOWN licence must keep use=none")
                if cfg.get("status") != "PENDING-EXTERNAL":
                    add(f"{prefix}: UNKNOWN licence must stay PENDING-EXTERNAL")
            if use == "none":
                if permit is not False:
                    add(f"{prefix}: blocked dataset must have licence_permits_use=false")
                if cfg.get("status") != "PENDING-EXTERNAL":
                    add(f"{prefix}: blocked dataset status must be PENDING-EXTERNAL")
                if sizes_ok and any(cfg["sizes"][s] != 0 for s in ("train", "val", "test")):
                    add(f"{prefix}: blocked dataset active sizes must be all zero")
                if not _nonempty_str(cfg.get("blocker")):
                    add(f"{prefix}: blocked dataset must document an exact blocker")
                proposal = cfg.get("proposed_if_cleared")
                if not isinstance(proposal, dict):
                    add(f"{prefix}: blocked dataset must keep conditional sizes separate in proposed_if_cleared")
                else:
                    if proposal.get("target_use") not in {"summarisation-eval", "gap-eval"}:
                        add(f"{prefix}.proposed_if_cleared.target_use must be a permitted non-none use")
                    prop_ok, prop_problems = _sizes_valid(proposal.get("sizes"), require_positive_total=True)
                    for problem in prop_problems:
                        add(f"{prefix}.proposed_if_cleared.{problem}")
                    if not _nonempty_str(proposal.get("selection_rule")):
                        add(f"{prefix}.proposed_if_cleared.selection_rule must be non-empty")
            else:
                if permit is not True:
                    add(f"{prefix}: active dataset must have licence_permits_use=true")
                if cfg.get("status") != "ACTIVE":
                    add(f"{prefix}: active dataset status must be ACTIVE")
                if cfg.get("blocker") is not None:
                    add(f"{prefix}: active dataset blocker must be null")
                if sizes_ok and sum(cfg["sizes"][s] for s in ("train", "val", "test")) <= 0:
                    add(f"{prefix}: active dataset sizes must be positive")

            # Extra invariants for specific split roles.
            if name == "recent_test" and sizes_ok:
                if cfg["sizes"]["train"] != 0 or cfg["sizes"]["val"] != 0 or cfg["sizes"]["test"] <= 0:
                    add("datasets.recent_test must be test-only (train=0, val=0, test>0)")
            if name == "limitgen" and sizes_ok and cfg["sizes"]["train"] != 0:
                add("datasets.limitgen is gap-eval only; train must be 0")
            if name == "bagels" and use != "none":
                add("datasets.bagels must remain use=none while licence is UNKNOWN/PENDING-EXTERNAL")

    # Metrics: official ROUGE/BERTScore/training-time/parameter counts required.
    metrics = data.get("metrics")
    all_metric_ids: set[str] = set()
    if not isinstance(metrics, dict):
        add("metrics must be a mapping")
    else:
        for section in ("summarisation", "gap_eval", "recent_test"):
            block = metrics.get(section)
            if not isinstance(block, dict):
                add(f"metrics.{section} must be a mapping")
                continue
            ids = block.get("required_metric_ids")
            if not isinstance(ids, list) or not ids or not all(_nonempty_str(x) for x in ids):
                add(f"metrics.{section}.required_metric_ids must be a non-empty string list")
                ids = []
            if len(ids) != len(set(ids)):
                add(f"metrics.{section}.required_metric_ids contains duplicates")
            all_metric_ids.update(ids)
            definitions = block.get("definitions")
            if not isinstance(definitions, dict):
                add(f"metrics.{section}.definitions must be a mapping")
            else:
                for metric_id in ids:
                    if metric_id not in definitions or not definitions.get(metric_id):
                        add(f"metrics.{section}: missing definition for {metric_id!r}")
                for metric_id, definition in definitions.items():
                    if not _nonempty_str(definition) and not (isinstance(definition, dict) and definition):
                        add(f"metrics.{section}.definitions.{metric_id} must be non-empty")
        summary_block = metrics.get("summarisation")
        if isinstance(summary_block, dict):
            ids = set(summary_block.get("required_metric_ids") or [])
            for required in (
                "rouge1",
                "rouge2",
                "rougeL",
                "bertscore_f1",
                "train_time_s",
                "params_total",
                "params_trainable",
            ):
                if required not in ids:
                    add(f"metrics.summarisation.required_metric_ids missing {required!r}")

    # Statistics/bootstrap protocol.
    stats = data.get("statistics")
    if not isinstance(stats, dict):
        add("statistics must be a mapping")
    else:
        boot = stats.get("bootstrap")
        if not isinstance(boot, dict):
            add("statistics.bootstrap must be a mapping")
        else:
            if boot.get("resamples") != 1000 or isinstance(boot.get("resamples"), bool):
                add("statistics.bootstrap.resamples must be 1000")
            if boot.get("seed") != 42 or isinstance(boot.get("seed"), bool):
                add("statistics.bootstrap.seed must be 42")
            if not _is_number(boot.get("ci_level")) or not math.isclose(float(boot["ci_level"]), 0.95):
                add("statistics.bootstrap.ci_level must be 0.95")
            if not _nonempty_str(boot.get("method")):
                add("statistics.bootstrap.method must be non-empty")
            if not _nonempty_str(boot.get("paired_method")):
                add("statistics.bootstrap.paired_method must be non-empty")
        for field in ("aggregation", "multiple_comparisons"):
            if not _nonempty_str(stats.get(field)):
                add(f"statistics.{field} must be non-empty")

    # Seeds and shortfall rule.
    seeds = data.get("seeds")
    if not isinstance(seeds, dict):
        add("seeds must be a mapping")
    else:
        for field in ("master", "split", "data_subsample", "bootstrap"):
            if seeds.get(field) != 42 or isinstance(seeds.get(field), bool):
                add(f"seeds.{field} must be 42")
        training_seeds = seeds.get("training_seeds")
        if training_seeds != [42, 43, 44]:
            add("seeds.training_seeds must be [42, 43, 44]")
        if seeds.get("n_training_seeds") != 3:
            add("seeds.n_training_seeds must be 3")
        minimum = seeds.get("minimum_acceptable_training_seeds")
        if not _is_int(minimum) or minimum < 1 or minimum > 3:
            add("seeds.minimum_acceptable_training_seeds must be between 1 and 3")
        if not _nonempty_str(seeds.get("shortfall_rule")):
            add("seeds.shortfall_rule must be non-empty")

    # Proposed hypotheses (Q-09): never approved or reported as outcomes.
    numeric = data.get("numeric_targets")
    if not isinstance(numeric, dict):
        add("numeric_targets must be a mapping")
    else:
        if numeric.get("approval_status") != "PENDING-EXTERNAL":
            add("numeric_targets.approval_status must be PENDING-EXTERNAL")
        if numeric.get("approval_question") != "Q-09":
            add("numeric_targets.approval_question must be Q-09")
        if not _nonempty_str(numeric.get("status_note")):
            add("numeric_targets.status_note must be non-empty")
        if not _nonempty_str(numeric.get("absolute_score_policy")):
            add("numeric_targets.absolute_score_policy must be non-empty")
        hypotheses = numeric.get("hypotheses")
        if not isinstance(hypotheses, list) or not hypotheses:
            add("numeric_targets.hypotheses must be a non-empty list")
        else:
            seen_h: set[str] = set()
            for index, hyp in enumerate(hypotheses):
                prefix = f"numeric_targets.hypotheses[{index}]"
                if not isinstance(hyp, dict):
                    add(f"{prefix} must be a mapping")
                    continue
                for field in ("id", "name", "status", "statement", "metric", "rule", "applies_to", "activation", "evidence_status"):
                    if field not in hyp:
                        add(f"{prefix} missing key {field!r}")
                hid = hyp.get("id")
                if not _nonempty_str(hid):
                    add(f"{prefix}.id must be non-empty")
                elif hid in seen_h:
                    add(f"{prefix}: duplicate hypothesis id {hid!r}")
                else:
                    seen_h.add(hid)
                if hyp.get("status") != "PROPOSED_PENDING_APPROVAL":
                    add(f"{prefix}.status must be PROPOSED_PENDING_APPROVAL")
                if hyp.get("evidence_status") != "NOT_RUN":
                    add(f"{prefix}.evidence_status must be NOT_RUN (no outcomes at freeze)")
                for field in ("name", "statement", "rule", "activation"):
                    if not _nonempty_str(hyp.get(field)):
                        add(f"{prefix}.{field} must be non-empty")
                metric_id = hyp.get("metric")
                if not _nonempty_str(metric_id) or metric_id not in all_metric_ids:
                    add(f"{prefix}.metric must be one of the declared metric ids")
                applies = hyp.get("applies_to")
                if not isinstance(applies, list) or not applies or not all(_nonempty_str(x) and x in dataset_names for x in applies):
                    add(f"{prefix}.applies_to must list existing dataset ids")
                # Reject accidental numeric "target values"/results in hypotheses.
                for forbidden in ("result", "achieved", "observed_value", "target_value", "value"):
                    if forbidden in hyp:
                        add(f"{prefix}: unexpected outcome-like field {forbidden!r}")
            if seen_h != set(EXPECTED_HYPOTHESES):
                add(f"numeric_targets.hypotheses ids must be {sorted(EXPECTED_HYPOTHESES)}, got {sorted(seen_h)}")

    # CI width: no pilot exists; only analytic planning sensitivity is allowed.
    ci = data.get("ci_width")
    if not isinstance(ci, dict):
        add("ci_width must be a mapping")
    else:
        if ci.get("pilot_run_exists") is not False:
            add("ci_width.pilot_run_exists must be false at M1-010 freeze (no pilot exists)")
        if ci.get("status") != "PENDING-EXTERNAL":
            add("ci_width.status must be PENDING-EXTERNAL")
        if ci.get("empirical_half_width") is not None:
            add("ci_width.empirical_half_width must be null (no pilot estimate may be assumed)")
        if ci.get("pilot_run") is not None:
            add("ci_width.pilot_run must be null")
        if ci.get("n_for_planning") != 500:
            add("ci_width.n_for_planning must be 500")
        if not _nonempty_str(ci.get("normal_approx_formula")):
            add("ci_width.normal_approx_formula must be non-empty")
        sensitivity = ci.get("analytic_sensitivity")
        if not isinstance(sensitivity, list) or not sensitivity:
            add("ci_width.analytic_sensitivity must be a non-empty list")
        else:
            seen_sigma: list[float] = []
            for index, row in enumerate(sensitivity):
                prefix = f"ci_width.analytic_sensitivity[{index}]"
                if not isinstance(row, dict):
                    add(f"{prefix} must be a mapping")
                    continue
                sigma = row.get("sigma")
                half_width = row.get("half_width")
                if not _is_number(sigma) or float(sigma) <= 0:
                    add(f"{prefix}.sigma must be a positive number")
                    continue
                seen_sigma.append(float(sigma))
                if not _is_number(half_width) or float(half_width) <= 0:
                    add(f"{prefix}.half_width must be a positive number")
                    continue
                expected = round(1.96 * float(sigma) / math.sqrt(500), 7)
                if not math.isclose(float(half_width), expected, abs_tol=5e-8):
                    add(f"{prefix}.half_width {half_width!r} != analytic 1.96*sigma/sqrt(500) = {expected}")
            expected_sigmas = [0.05, 0.10, 0.20, 0.50]
            if len(seen_sigma) != len(expected_sigmas) or any(
                not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12) for a, b in zip(seen_sigma, expected_sigmas)
            ):
                add(f"ci_width.analytic_sensitivity sigmas must be {expected_sigmas}, got {seen_sigma}")
        required_pilot = ci.get("required_pilot")
        if not _nonempty_str(required_pilot):
            add("ci_width.required_pilot must be non-empty")
        elif "pilot" not in str(required_pilot).lower():
            add("ci_width.required_pilot must describe the required pilot computation")
        if not _nonempty_str(ci.get("notes")):
            add("ci_width.notes must be non-empty")

    # Compute budget: proposed cap arithmetic and zero active GPU-hours.
    budget = data.get("compute_budget")
    if not isinstance(budget, dict):
        add("compute_budget must be a mapping")
    else:
        if budget.get("status") != "PROPOSED_PENDING_EXTERNAL":
            add("compute_budget.status must be PROPOSED_PENDING_EXTERNAL")
        if budget.get("question") != "Q-10":
            add("compute_budget.question must be Q-10")
        if budget.get("gpu_available_locally") is not False:
            add("compute_budget.gpu_available_locally must be false (16 GB CPU-only laptop)")
        if not _nonempty_str(budget.get("hardware_assumption")):
            add("compute_budget.hardware_assumption must be non-empty")
        defaults = budget.get("training_defaults")
        if not isinstance(defaults, dict):
            add("compute_budget.training_defaults must be a mapping")
        else:
            if defaults.get("optimizer_steps_per_run") != 2000:
                add("compute_budget.training_defaults.optimizer_steps_per_run must be 2000")
            if defaults.get("effective_batch_size") != 16:
                add("compute_budget.training_defaults.effective_batch_size must be 16")
            core_models = defaults.get("core_models")
            long_models = defaults.get("long_baseline_models")
            if not isinstance(core_models, list) or not core_models or not all(_nonempty_str(x) for x in core_models):
                add("compute_budget.training_defaults.core_models must be a non-empty list")
                core_models = []
            if not isinstance(long_models, list) or not long_models or not all(_nonempty_str(x) for x in long_models):
                add("compute_budget.training_defaults.long_baseline_models must be a non-empty list")
                long_models = []
            if len(core_models) != len(set(core_models)) or len(long_models) != len(set(long_models)):
                add("compute_budget.training_defaults model lists must not contain duplicates")
            conditional_datasets = defaults.get("core_datasets_if_cleared")
            if (
                not isinstance(conditional_datasets, list)
                or not conditional_datasets
                or not all(_nonempty_str(x) and x in dataset_names for x in conditional_datasets)
            ):
                add("compute_budget.training_defaults.core_datasets_if_cleared must list existing dataset ids")
                conditional_datasets = []
            if defaults.get("training_seeds") != [42, 43, 44]:
                add("compute_budget.training_defaults.training_seeds must be [42, 43, 44]")
            priority = defaults.get("priority_order")
            if not isinstance(priority, list) or not priority or not all(x in conditional_datasets for x in priority):
                add("compute_budget.training_defaults.priority_order must reference conditional datasets")
            if core_models and long_models and conditional_datasets:
                expected_core_runs = len(core_models) * len(conditional_datasets) * 3
                expected_long_runs = len(long_models) * len(conditional_datasets) * 3
                gpu = budget.get("gpu_hours")
                if not isinstance(gpu, dict):
                    add("compute_budget.gpu_hours must be a mapping")
                else:
                    if gpu.get("active_now") != 0.0 or isinstance(gpu.get("active_now"), bool):
                        add("compute_budget.gpu_hours.active_now must be 0.0 at freeze")
                    if gpu.get("core_runs_if_all_cleared") != expected_core_runs:
                        add(f"compute_budget.gpu_hours.core_runs_if_all_cleared must be {expected_core_runs} (models x datasets x seeds)")
                    if gpu.get("long_baseline_runs_if_all_cleared") != expected_long_runs:
                        add(f"compute_budget.gpu_hours.long_baseline_runs_if_all_cleared must be {expected_long_runs} (models x datasets x seeds)")
                    per_run = gpu.get("per_run_cap")
                    pilot = gpu.get("pilot_cap")
                    total_runs = gpu.get("total_training_runs_if_all_cleared")
                    total_cap = gpu.get("total_gpu_hours_cap_if_all_cleared")
                    if not _is_number(per_run) or float(per_run) <= 0:
                        add("compute_budget.gpu_hours.per_run_cap must be positive")
                    if not _is_number(pilot) or float(pilot) <= 0:
                        add("compute_budget.gpu_hours.pilot_cap must be positive")
                    if _is_int(gpu.get("core_runs_if_all_cleared")) and _is_int(gpu.get("long_baseline_runs_if_all_cleared")):
                        expected_total_runs = gpu["core_runs_if_all_cleared"] + gpu["long_baseline_runs_if_all_cleared"]
                        if total_runs != expected_total_runs:
                            add(f"compute_budget.gpu_hours.total_training_runs_if_all_cleared must be {expected_total_runs}")
                    if _is_number(per_run) and _is_number(pilot) and _is_number(total_cap) and _is_int(total_runs):
                        expected_cap = total_runs * float(per_run) + float(pilot)
                        if not math.isclose(float(total_cap), expected_cap, abs_tol=1e-9):
                            add(f"compute_budget.gpu_hours.total_gpu_hours_cap_if_all_cleared must equal runs*per_run_cap + pilot_cap = {expected_cap}")
                    if not _nonempty_str(gpu.get("computation")):
                        add("compute_budget.gpu_hours.computation must be non-empty")
        if not _nonempty_str(budget.get("exclusions")):
            add("compute_budget.exclusions must be non-empty")

    # Comparison and later M3-104 equal-budget freeze.
    comparison = data.get("comparison")
    if not isinstance(comparison, dict):
        add("comparison must be a mapping")
    else:
        if not _nonempty_str(comparison.get("official_scope")):
            add("comparison.official_scope must be non-empty")
        for field in ("core_fine_tuned_models", "long_input_models", "baselines"):
            value = comparison.get(field)
            if not isinstance(value, list) or not value or not all(_nonempty_str(x) for x in value):
                add(f"comparison.{field} must be a non-empty list")
        if not _nonempty_str(comparison.get("local_llm")) or "Q-07" not in str(comparison.get("local_llm")):
            add("comparison.local_llm must record the Q-07 pending status")
        equal = comparison.get("equal_budget")
        if not isinstance(equal, dict):
            add("comparison.equal_budget must be a mapping")
        else:
            if equal.get("required") is not True:
                add("comparison.equal_budget.required must be true")
            if equal.get("status") != "PENDING-M3-104":
                add("comparison.equal_budget.status must be PENDING-M3-104")
            if not _nonempty_str(equal.get("reference_task")) or "M3-104" not in str(equal.get("reference_task")):
                add("comparison.equal_budget.reference_task must reference M3-104")
            rules = equal.get("rules")
            if not isinstance(rules, list) or not rules or not all(_nonempty_str(x) for x in rules):
                add("comparison.equal_budget.rules must be a non-empty string list")
        decoding = comparison.get("decoding")
        if not isinstance(decoding, dict):
            add("comparison.decoding must be a mapping")
        else:
            if decoding.get("beam_size") != 4:
                add("comparison.decoding.beam_size must be 4")
            if decoding.get("no_repeat_ngram_size") != 3:
                add("comparison.decoding.no_repeat_ngram_size must be 3")
            if not _is_number(decoding.get("length_penalty")) or not math.isclose(float(decoding["length_penalty"]), 1.0):
                add("comparison.decoding.length_penalty must be 1.0")
            if decoding.get("max_new_tokens_short_models") != 256:
                add("comparison.decoding.max_new_tokens_short_models must be 256")
            if not _nonempty_str(decoding.get("t5_prefix")):
                add("comparison.decoding.t5_prefix must be non-empty")
        checkpoint_status = comparison.get("checkpoints_status")
        if not _nonempty_str(checkpoint_status) or "PENDING-EXTERNAL" not in str(checkpoint_status) or "Q-06b" not in str(checkpoint_status):
            add("comparison.checkpoints_status must record PENDING-EXTERNAL and Q-06b")
        checkpoints = comparison.get("proposed_checkpoint_candidates")
        if not isinstance(checkpoints, dict) or not checkpoints:
            add("comparison.proposed_checkpoint_candidates must be a non-empty mapping")
        else:
            expected_models = set()
            if isinstance(defaults, dict):
                expected_models.update(defaults.get("core_models") or [])
                expected_models.update(defaults.get("long_baseline_models") or [])
            if expected_models and set(checkpoints) != expected_models:
                add("comparison.proposed_checkpoint_candidates keys must cover core and long models")
            if any(not _nonempty_str(v) for v in checkpoints.values()):
                add("comparison.proposed_checkpoint_candidates values must be non-empty")
        if not _nonempty_str(comparison.get("run_summary_contract")):
            add("comparison.run_summary_contract must be non-empty")

    # Reproducibility requirements.
    repro = data.get("reproducibility")
    if not isinstance(repro, dict):
        add("reproducibility must be a mapping")
    else:
        artifacts = repro.get("required_artifacts")
        if not isinstance(artifacts, list) or not artifacts or not all(_nonempty_str(x) for x in artifacts):
            add("reproducibility.required_artifacts must be a non-empty string list")
        for flag in ("protocol_hash_required", "config_hash_required", "git_commit_required", "env_json_required"):
            if repro.get(flag) is not True:
                add(f"reproducibility.{flag} must be true")
        for field in ("lock_file", "val_test_policy", "no_result_without_run", "entrypoint_rule"):
            if not _nonempty_str(repro.get(field)):
                add(f"reproducibility.{field} must be non-empty")
        if "recent_test" not in str(repro.get("val_test_policy")):
            add("reproducibility.val_test_policy must state that recent_test is never used for train/val")

    # Gap-eval (LimitGen) split totals and mapped/null arithmetic.
    gap = data.get("gap_eval")
    if not isinstance(gap, dict):
        add("gap_eval must be a mapping")
    else:
        if gap.get("dataset") != "limitgen":
            add("gap_eval.dataset must be 'limitgen'")
        if gap.get("use") != "gap-eval":
            add("gap_eval.use must be 'gap-eval'")
        if gap.get("licence") != "CC-BY-4.0":
            add("gap_eval.licence must be 'CC-BY-4.0'")
        if not _nonempty_str(gap.get("source_revision")):
            add("gap_eval.source_revision must be non-empty")
        split_items = gap.get("split_items")
        if not isinstance(split_items, dict):
            add("gap_eval.split_items must be a mapping")
        else:
            dv, te, tot = split_items.get("dev_val"), split_items.get("test"), split_items.get("total")
            if not all(_is_int(x) for x in (dv, te, tot)) or dv + te != tot:
                add("gap_eval.split_items dev_val + test must equal total")
        mapped = gap.get("mapped_items")
        if not isinstance(mapped, dict):
            add("gap_eval.mapped_items must be a mapping")
        else:
            tot, nulls = mapped.get("total"), mapped.get("null_items")
            if not _is_int(tot) or not _is_int(nulls):
                add("gap_eval.mapped_items total/null_items must be integers")
            elif isinstance(split_items, dict) and _is_int(split_items.get("total")) and tot + nulls != split_items["total"]:
                add("gap_eval.mapped_items total + null_items must equal split_items.total")
            if not _nonempty_str(mapped.get("note")):
                add("gap_eval.mapped_items.note must be non-empty")
        if not _nonempty_str(gap.get("reporting")):
            add("gap_eval.reporting must be non-empty")

    # Recent-test contamination policy and M3-112 claim gate.
    contam = data.get("contamination_control")
    if not isinstance(contam, dict):
        add("contamination_control must be a mapping")
    else:
        if contam.get("dataset") != "recent_test":
            add("contamination_control.dataset must be 'recent_test'")
        if not _nonempty_str(contam.get("policy_report")):
            add("contamination_control.policy_report must be non-empty")
        evidence_files = contam.get("evidence_files")
        if not isinstance(evidence_files, list) or not evidence_files or not all(_nonempty_str(x) for x in evidence_files):
            add("contamination_control.evidence_files must be a non-empty string list")
        if not _nonempty_str(contam.get("inclusion_rule")):
            add("contamination_control.inclusion_rule must be non-empty")
        base = _parse_utc(contam.get("cutoff_base_utc"))
        cutoff = _parse_utc(contam.get("cutoff_timestamp_utc"))
        cutoff_date = contam.get("cutoff_date")
        margin = contam.get("safety_margin_hours")
        if base is None or cutoff is None:
            add("contamination_control cutoff timestamps must be UTC ISO-8601 strings")
        else:
            if cutoff - base != timedelta(hours=48):
                add("contamination_control cutoff must equal base + 48 hours")
            if not _is_int(margin) or margin != 48:
                add("contamination_control.safety_margin_hours must be 48")
            if not isinstance(cutoff_date, str):
                add("contamination_control.cutoff_date must be a string")
            else:
                try:
                    if date.fromisoformat(cutoff_date) != cutoff.date():
                        add("contamination_control.cutoff_date must match cutoff_timestamp_utc date")
                except ValueError:
                    add("contamination_control.cutoff_date must be an ISO date")
        accepted = contam.get("accepted_papers")
        minimum = contam.get("minimum_papers")
        target = contam.get("target_papers")
        if not all(_is_int(x) for x in (accepted, minimum, target)):
            add("contamination_control accepted/minimum/target paper counts must be integers")
        elif not (minimum <= accepted <= target) or accepted != target:
            add("contamination_control must have minimum <= accepted == target at freeze (50 accepted, 30 minimum, 50 target)")
        if contam.get("valid_for_all_evaluated_models") is not False:
            add("contamination_control.valid_for_all_evaluated_models must be false while Ollama Q-07 is pending")
        if contam.get("all_evaluated_model_cutoffs_recorded") is not False:
            add("contamination_control.all_evaluated_model_cutoffs_recorded must be false")
        pending = contam.get("pending_model_cutoffs")
        if not isinstance(pending, list) or not pending:
            add("contamination_control.pending_model_cutoffs must list the pending Ollama cutoff")
        else:
            for entry in pending:
                if not isinstance(entry, dict) or not _nonempty_str(entry.get("id")) or not _nonempty_str(entry.get("blocker")):
                    add("contamination_control.pending_model_cutoffs entries need id and blocker")
        if contam.get("m3_112_full_claim_permitted") is not False:
            add("contamination_control.m3_112_full_claim_permitted must be false at freeze")
        if contam.get("closed_model_caveat_required") is not True:
            add("contamination_control.closed_model_caveat_required must be true")
        gate = contam.get("gate")
        if not isinstance(gate, dict):
            add("contamination_control.gate must be a mapping")
        else:
            if gate.get("current_status") != "PARTIAL":
                add("contamination_control.gate.current_status must be PARTIAL")
            for field in ("status_function", "enforce_function", "error_type"):
                if not _nonempty_str(gate.get(field)):
                    add(f"contamination_control.gate.{field} must be non-empty")
        rules = contam.get("rules")
        if not isinstance(rules, list) or not rules or not all(_nonempty_str(x) for x in rules):
            add("contamination_control.rules must be a non-empty string list")
        else:
            joined = " ".join(str(x) for x in rules)
            if "closed-model" not in joined and "closed-corpus" not in joined:
                add("contamination_control.rules must keep the closed-model/closed-corpus caveat")
            if "8-gram" not in joined:
                add("contamination_control.rules must require substantive 8-gram overlap checks")

    # Reproducibility evidence outputs.
    repro_ev = data.get("reproducibility_evidence")
    if not isinstance(repro_ev, dict):
        add("reproducibility_evidence must be a mapping")
    else:
        if repro_ev.get("validation_script") != "m1/scripts/validate_protocol.py":
            add("reproducibility_evidence.validation_script must be 'm1/scripts/validate_protocol.py'")
        outputs = repro_ev.get("outputs")
        if not isinstance(outputs, list) or not outputs or not all(_nonempty_str(x) for x in outputs):
            add("reproducibility_evidence.outputs must be a non-empty string list")
        if not _nonempty_str(repro_ev.get("command")):
            add("reproducibility_evidence.command must be non-empty")
        tag_command = repro_ev.get("tag_command")
        if not _nonempty_str(tag_command) or PROTOCOL_ID not in str(tag_command):
            add("reproducibility_evidence.tag_command must contain the protocol-m1-v1 tag command")

    if errors:
        raise TargetsError("Invalid targets config: " + "; ".join(errors))


__all__ = [
    "DEFAULT_TARGETS_PATH",
    "EXPECTED_DATASETS",
    "EXPECTED_HYPOTHESES",
    "M3_EQUAL_BUDGET_TAG",
    "PROTOCOL_ID",
    "PROTOCOL_VERSION",
    "TargetsError",
    "dataset_sizes",
    "load_targets",
    "targets_sha256",
    "validate_targets",
]
