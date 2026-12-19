"""Independent validation of the M1-009 recent test set and its evidence.

Checks performed:
    * cutoff derivation/recomputation from ``results/M1-009/model_cutoffs.json``
      and source metadata, including the explicit 48-hour safety margin and
      the PENDING-EXTERNAL Ollama model cutoff blocker;
    * pinned candidate snapshot integrity (dedupe/version collapse, query
      status, 200-paper legacy refresh) and deterministic prefilter counts;
    * CSV schema/policy validation (>= 30 papers, allowed categories, strictly
      post-cutoff submission dates, per-paper OK licences, duplicates);
    * per-row traceability to the candidate snapshot, abs-page licence/metadata
      evidence, PDF checks and accepted screening entry;
    * local ignored PDF SHA-256/text-layer/English/title checks and exact
      absence of prohibited identity/8-gram overlap against available
      training/development references (recomputed from local reference PDFs);
    * summary/evidence hash and count consistency, reproducibility inputs, and
      the report/caveat checks for closed-model contamination.

Writes ``results/M1-009/validation_report.json`` and exits non-zero on any
failed check.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_recent_test_set as build_helpers  # noqa: E402

from csmc07.data.recent import (  # noqa: E402
    ALLOWED_CATEGORIES,
    MIN_RECENT_TEST_PAPERS,
    RECENT_TEST_FIELDS,
    RecentTestSetError,
    TARGET_RECENT_TEST_PAPERS,
    compute_cutoff,
    duplicate_report,
    eight_gram_overlap_sets,
    eight_grams,
    filter_ok_licensed,
    identity_conflicts,
    is_after_cutoff,
    load_recent_test_set,
    normalize_arxiv_id,
    normalize_doi,
    normalize_title,
    parse_utc_timestamp,
    substantive_eight_grams,
    summarize_recent_rows,
    validate_recent_rows,
)

DEFAULT_EVIDENCE_DIR = REPO_ROOT / "results" / "M1-009"
DEFAULT_CSV = REPO_ROOT / "m1" / "data" / "recent_test_set.csv"
DEFAULT_REPORT = REPO_ROOT / "m1" / "reports" / "CONTAMINATION_CONTROL.md"
DEFAULT_REFERENCE_CSVS = [
    REPO_ROOT / "m1" / "data" / "corpus_manifest.csv",
    REPO_ROOT / "m1" / "data" / "shortlist_final.csv",
]
DEFAULT_REFERENCE_PDF_DIRS = [
    REPO_ROOT / "data" / "corpus_pdfs",
    REPO_ROOT / "data" / "shortlist_pdfs",
]
DEFAULT_PDF_DIR = REPO_ROOT / "data" / "recent_pdfs"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Report:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.errors: list[str] = []

    def check(self, name: str, ok: bool, detail: Any = None) -> bool:
        item: dict[str, Any] = {"name": name, "passed": bool(ok)}
        if detail is not None:
            item["detail"] = detail
        self.checks.append(item)
        if not ok:
            self.errors.append(f"{name}: {detail!r}")
        return bool(ok)

    def fail(self, message: str) -> None:
        self.errors.append(message)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", default=str(DEFAULT_EVIDENCE_DIR))
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--pdf-dir", default=str(DEFAULT_PDF_DIR))
    parser.add_argument(
        "--skip-fulltext-recompute",
        action="store_true",
        help="skip local PyMuPDF reference/candidate recomputation (not for final verification)",
    )
    args = parser.parse_args()

    evidence_dir = Path(args.evidence_dir)
    csv_path = Path(args.csv)
    report_path = Path(args.report)
    pdf_dir = Path(args.pdf_dir)
    generated_utc = datetime.now(timezone.utc).isoformat()
    report = Report()

    required_files = [
        evidence_dir / "model_cutoffs.json",
        evidence_dir / "model_cutoffs_console.txt",
        evidence_dir / "arxiv_candidates.json",
        evidence_dir / "collection_console.txt",
        evidence_dir / "screening_log.json",
        evidence_dir / "licence_checks.json",
        evidence_dir / "pdf_checks.json",
        evidence_dir / "contamination_check.json",
        evidence_dir / "summary.json",
        evidence_dir / "build_console.txt",
        csv_path,
        report_path,
        REPO_ROOT / "m1" / "data" / "model_cutoff_sources.yaml",
        REPO_ROOT / "m1" / "scripts" / "fetch_model_cutoffs.py",
        REPO_ROOT / "m1" / "scripts" / "collect_recent_candidates.py",
        REPO_ROOT / "m1" / "scripts" / "build_recent_test_set.py",
        REPO_ROOT / "m1" / "scripts" / "validate_recent_test_set.py",
        REPO_ROOT / "m1" / "data" / "corpus_manifest.csv",
        REPO_ROOT / "m1" / "data" / "shortlist_final.csv",
    ]
    missing_files = [str(p.relative_to(REPO_ROOT)) for p in required_files if not p.exists()]
    report.check("required_files_exist", not missing_files, {"missing": missing_files})

    if missing_files:
        # Still attempt to load what exists for a useful report.
        pass

    try:
        cutoffs = load_json(evidence_dir / "model_cutoffs.json")
        candidates_payload = load_json(evidence_dir / "arxiv_candidates.json")
        screening_log = load_json(evidence_dir / "screening_log.json")
        licence_payload = load_json(evidence_dir / "licence_checks.json")
        pdf_payload = load_json(evidence_dir / "pdf_checks.json")
        contamination = load_json(evidence_dir / "contamination_check.json")
        summary = load_json(evidence_dir / "summary.json")
        rows = load_recent_test_set(csv_path)
    except Exception as exc:  # noqa: BLE001
        report.fail(f"evidence_load_failed: {type(exc).__name__}: {exc}")
        payload = {
            "task": "M1-009",
            "generated_utc": generated_utc,
            "passed": False,
            "errors": report.errors,
            "checks": report.checks,
        }
        out = evidence_dir / "validation_report.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(payload, indent=2))
        return 1

    with csv_path.open(encoding="utf-8", newline="") as fh:
        csv_reader = csv.DictReader(fh)
        csv_fields = list(csv_reader.fieldnames or [])

    # ------------------------------------------------------------------
    # 1) Cutoff derivation and model/dataset sources
    # ------------------------------------------------------------------
    base_cutoffs = max(
        [x for x in (cutoffs.get("max_documented_model_cutoff_utc"), cutoffs.get("max_training_dataset_published_utc")) if x],
        key=parse_utc_timestamp,
    )
    recomputed_cutoff = compute_cutoff(
        base_cutoffs, safety_margin_hours=int(cutoffs.get("safety_margin_hours", -1))
    )
    report.check(
        "cutoff_recomputed_from_base_plus_margin",
        cutoffs.get("cutoff_base_utc") == base_cutoffs
        and cutoffs.get("cutoff_timestamp_utc") == recomputed_cutoff["cutoff_timestamp_utc"]
        and cutoffs.get("cutoff_date") == recomputed_cutoff["cutoff_date"]
        and int(cutoffs.get("safety_margin_hours", 0)) == 48,
        {
            "base": cutoffs.get("cutoff_base_utc"),
            "cutoff_timestamp_utc": cutoffs.get("cutoff_timestamp_utc"),
            "cutoff_date": cutoffs.get("cutoff_date"),
            "safety_margin_hours": cutoffs.get("safety_margin_hours"),
        },
    )
    source_cfg_path = REPO_ROOT / "m1" / "data" / "model_cutoff_sources.yaml"
    report.check(
        "cutoff_source_config_hash_matches",
        cutoffs.get("source_config_sha256") == sha256_file(source_cfg_path),
        {"sha256": cutoffs.get("source_config_sha256")},
    )
    models = {m["id"]: m for m in cutoffs.get("models", [])}
    expected_model_ids = {"t5", "bart", "pegasus", "led", "longt5", "ollama_local_llm"}
    documented_models = [
        m for m in models.values() if m.get("cutoff_used_utc") is not None
    ]
    pending_models = [
        m for m in models.values() if m.get("cutoff_used_utc") is None
    ]
    report.check(
        "all_six_models_listed_and_cutoff_status_recorded",
        expected_model_ids <= set(models) and len(documented_models) == 5 and len(pending_models) == 1,
        {
            "models": sorted(models),
            "documented": [m["id"] for m in documented_models],
            "pending": [m["id"] for m in pending_models],
        },
    )
    source_urls_ok = all(
        str(m.get("cutoff_source_url", "")).startswith("https://arxiv.org/abs/")
        and m.get("source_paper_published_utc") == m.get("cutoff_used_utc")
        for m in documented_models
    )
    arxiv_req = cutoffs.get("arxiv_metadata_request", {})
    report.check(
        "documented_model_sources_live_arxiv_snapshot_ok",
        source_urls_ok
        and arxiv_req.get("http_status") == 200
        and arxiv_req.get("entries_returned") == 5
        and arxiv_req.get("missing_ids") == [],
        {"arxiv_request": arxiv_req},
    )
    hf_ok = True
    hf_details: list[dict[str, Any]] = []
    for model in documented_models:
        for card in model.get("checkpoint_metadata", []) or []:
            ok = (
                card.get("http_status") == 200
                and card.get("readme_http_status") == 200
                and card.get("error") is None
                and card.get("readme_error") is None
                and SHA256_RE.match(str(card.get("readme_sha256", ""))) is not None
            )
            hf_ok = hf_ok and ok
            hf_details.append(
                {
                    "model": model["id"],
                    "repo": card.get("repo_id"),
                    "ok": ok,
                    "explicit_cutoff_mentions": card.get("explicit_cutoff_mentions", []),
                }
            )
    report.check("model_card_metadata_fetched", hf_ok, {"cards": hf_details})
    for model in documented_models:
        report.check(
            f"model_{model['id']}_cutoff_is_proxy_not_stated_cutoff",
            model.get("cutoff_status") == "PROXY"
            and model.get("cutoff_basis") == "paper_first_submission_upper_bound"
            and "does not state" in str(model.get("note", "")),
            {"cutoff_status": model.get("cutoff_status"), "cutoff_used_utc": model.get("cutoff_used_utc")},
        )
    ollama = models.get("ollama_local_llm", {})
    report.check(
        "ollama_cutoff_pending_external_not_fabricated",
        ollama.get("cutoff_status") == "PENDING-EXTERNAL"
        and ollama.get("cutoff_used_utc") is None
        and bool(ollama.get("blocker"))
        and cutoffs.get("valid_for_all_evaluated_models") is False
        and cutoffs.get("all_evaluated_model_cutoffs_recorded") is False
        and summary.get("cutoff", {}).get("valid_for_all_evaluated_models") is False,
        {"ollama": ollama, "valid_for_all_evaluated_models": cutoffs.get("valid_for_all_evaluated_models")},
    )
    datasets = {d["id"]: d for d in cutoffs.get("training_datasets", [])}
    dataset_ok = bool(datasets) and all(
        SHA256_RE.match(str(d.get("sha256", ""))) and d.get("row_count", 0) > 0
        for d in datasets.values()
    )
    report.check(
        "training_dataset_latest_publication_recorded",
        dataset_ok
        and cutoffs.get("max_training_dataset_published_utc")
        == max(d["latest_published_utc"] for d in datasets.values()),
        {
            "datasets": {
                k: {
                    "latest_published_utc": v.get("latest_published_utc"),
                    "latest_record_arxiv_id": v.get("latest_record_arxiv_id"),
                    "row_count": v.get("row_count"),
                }
                for k, v in datasets.items()
            }
        },
    )
    report.check(
        "source_paper_cutoff_earliest_bound_dates_ordered",
        max(documented_models, key=lambda m: parse_utc_timestamp(m["cutoff_used_utc"]))["id"] == "longt5"
        and max(documented_models, key=lambda m: parse_utc_timestamp(m["cutoff_used_utc"]))["cutoff_used_utc"]
        == "2021-12-15T06:35:29Z",
        {
            "max_model_cutoff": cutoffs.get("max_documented_model_cutoff_utc"),
            "latest_dataset": cutoffs.get("max_training_dataset_published_utc"),
        },
    )

    # ------------------------------------------------------------------
    # 2) Candidate snapshot integrity and prefilter log
    # ------------------------------------------------------------------
    candidate_records = candidates_payload.get("records", [])
    candidate_ids = [normalize_arxiv_id(r.get("arxiv_id", "")) for r in candidate_records]
    queries = candidates_payload.get("queries", [])
    query_names = {q.get("name") for q in queries}
    legacy = candidates_payload.get("legacy_candidate_source", {}) or {}
    collapsed_expected = sum(int(r.get("collapsed_version_rows", 0)) for r in candidate_records)
    revised_expected = sum(
        1
        for r in candidate_records
        if r.get("published")
        and r.get("updated")
        and r.get("updated") != r.get("published")
    )
    report.check(
        "candidate_snapshot_dedup_and_queries",
        len(candidate_ids) == len(set(candidate_ids))
        and candidates_payload.get("unique_candidates") == len(candidate_records)
        and candidates_payload.get("combined_rows_before_dedupe")
        == candidates_payload.get("topic_entries_returned", 0)
        + candidates_payload.get("legacy_entries_returned", 0)
        and int(candidates_payload.get("combined_rows_before_dedupe", 0))
        - int(candidates_payload.get("collapsed_version_rows_total", 0))
        == len(candidate_records)
        and collapsed_expected == candidates_payload.get("collapsed_version_rows_total")
        and revised_expected == candidates_payload.get("revised_version_candidates")
        and candidates_payload.get("failed_queries") == []
        and query_names
        == {
            "summarization",
            "scientific_literature",
            "limitations_and_gaps",
            "retrieval_and_multi_document",
            "transformers_and_language_models",
            "evaluation_and_benchmarking",
        }
        and all(q.get("http_status") == 200 and not q.get("error") for q in queries),
        {
            "unique_candidates": len(candidate_records),
            "combined_rows_before_dedupe": candidates_payload.get("combined_rows_before_dedupe"),
            "collapsed_version_rows_total": candidates_payload.get("collapsed_version_rows_total"),
            "revised_version_candidates": candidates_payload.get("revised_version_candidates"),
            "query_names": sorted(x for x in query_names if x),
            "failed_queries": candidates_payload.get("failed_queries"),
        },
    )
    report.check(
        "candidate_legacy_refresh_complete",
        legacy.get("row_count") == 200
        and legacy.get("unique_base_ids") == 200
        and legacy.get("fresh_api_entries") == 200
        and legacy.get("legacy_snapshot_fallbacks") == [],
        {k: legacy.get(k) for k in ("row_count", "unique_base_ids", "fresh_api_entries", "legacy_snapshot_fallbacks")},
    )
    cand_dates = [r["published"] for r in candidate_records]
    report.check(
        "candidate_snapshot_all_dates_after_cutoff",
        bool(cand_dates)
        and all(
            is_after_cutoff(
                d,
                cutoff_timestamp_utc=cutoffs["cutoff_timestamp_utc"],
                cutoff_date=cutoffs["cutoff_date"],
            )
            for d in cand_dates
        )
        and min(cand_dates) == candidates_payload.get("candidate_published_min")
        and max(cand_dates) == candidates_payload.get("candidate_published_max"),
        {"min": min(cand_dates), "max": max(cand_dates)},
    )

    # Prefilter + screening log consistency
    pre = screening_log.get("prefilter", {})
    pre_counts = pre.get("counts", {})
    checked_entries = screening_log.get("checked_candidates", [])
    accepted_entries = [e for e in checked_entries if e.get("accepted")]
    rejected_entries = [e for e in checked_entries if not e.get("accepted")]
    rejected_counts_expected = Counter(e.get("rejection_reason") for e in rejected_entries)
    actual_rejected_counts = Counter(
        {k: v for k, v in screening_log.get("rejected_reason_counts", {}).items() if v}
    )
    pre_rejected_sum = sum(v for k, v in pre_counts.items() if k != "passed_prefilter")
    report.check(
        "prefilter_and_screening_counts_consistent",
        pre.get("records_total") == len(candidate_records)
        and pre.get("passed") == pre_counts.get("passed_prefilter")
        and pre.get("passed") == len(checked_entries)
        + int(screening_log.get("not_checked_due_to_target_reached", 0))
        and pre.get("records_total") == pre.get("passed", 0) + pre_rejected_sum
        and len(checked_entries) == len(screening_log.get("checked_candidates", []))
        and len(accepted_entries) == screening_log.get("accepted_count") == len(rows)
        and dict(actual_rejected_counts) == dict(rejected_counts_expected)
        and screening_log.get("rejected_reason_counts") == dict(actual_rejected_counts)
        and screening_log.get("accepted_count") == len(rows)
        and screening_log.get("minimum_required") == MIN_RECENT_TEST_PAPERS
        and screening_log.get("target") >= TARGET_RECENT_TEST_PAPERS,
        {
            "prefilter_counts": pre_counts,
            "checked_entries": len(checked_entries),
            "accepted_entries": len(accepted_entries),
            "rejected_counts": dict(actual_rejected_counts),
            "not_checked": screening_log.get("not_checked_due_to_target_reached"),
        },
    )
    checked_ids = [e["arxiv_id"] for e in checked_entries]
    report.check(
        "checked_candidates_unique_and_prefiltered",
        len(checked_ids) == len(set(checked_ids))
        and all(e.get("checked_order") == i + 1 for i, e in enumerate(checked_entries)),
        {"first_checked": checked_ids[:3], "last_checked": checked_ids[-3:]},
    )
    accepted_order = [e["arxiv_id"] for e in accepted_entries]
    report.check(
        "accepted_entry_selection_ranks_align_with_csv",
        accepted_order == [r["arxiv_id"] for r in rows]
        and all(e.get("selection_rank") == i + 1 for i, e in enumerate(accepted_entries)),
        {"accepted_ids_first_last": [accepted_order[:2], accepted_order[-2:]]},
    )

    # ------------------------------------------------------------------
    # 3) CSV schema, policy and duplicate/date/licence checks
    # ------------------------------------------------------------------
    report.check("csv_canonical_columns", csv_fields == RECENT_TEST_FIELDS, {"fields": csv_fields})
    report.check(
        "csv_minimum_and_target_met",
        len(rows) >= MIN_RECENT_TEST_PAPERS and len(rows) >= TARGET_RECENT_TEST_PAPERS,
        {"papers": len(rows), "minimum": MIN_RECENT_TEST_PAPERS, "target": TARGET_RECENT_TEST_PAPERS},
    )
    validation_error: str | None = None
    try:
        validate_recent_rows(
            rows,
            cutoff_timestamp_utc=cutoffs["cutoff_timestamp_utc"],
            cutoff_date=cutoffs["cutoff_date"],
            min_papers=MIN_RECENT_TEST_PAPERS,
            require_minimum=True,
        )
    except RecentTestSetError as exc:
        validation_error = str(exc)
    report.check("validate_recent_rows_policy_passes", validation_error is None, {"error": validation_error})
    duplicates = duplicate_report(rows)
    report.check(
        "no_duplicate_arxiv_id_title_or_doi_in_csv",
        not any(duplicates[k] for k in duplicates),
        {k: len(v) for k, v in duplicates.items()},
    )
    ok_licensed = filter_ok_licensed(rows)
    report.check(
        "all_rows_fail_closed_licence_ok_only",
        len(ok_licensed) == len(rows)
        and all(r["licence_status"] == "OK" for r in rows)
        and {r["licence_found"] for r in rows} <= {"CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0"},
        {"licence_found_counts": dict(sorted(Counter(r["licence_found"] for r in rows).items()))},
    )
    report.check(
        "all_rows_strictly_after_cutoff_timestamp_and_date",
        all(
            parse_utc_timestamp(r["submitted_date"]) > parse_utc_timestamp(cutoffs["cutoff_timestamp_utc"])
            and parse_utc_timestamp(r["submitted_date"]).date()
            > parse_utc_timestamp(f"{cutoffs['cutoff_date']}T00:00:00Z").date()
            for r in rows
        ),
        {
            "min_submitted_date": min(r["submitted_date"] for r in rows),
            "max_submitted_date": max(r["submitted_date"] for r in rows),
            "cutoff_timestamp_utc": cutoffs["cutoff_timestamp_utc"],
            "cutoff_date": cutoffs["cutoff_date"],
        },
    )
    report.check(
        "csv_categories_licence_urls_dois_and_split",
        all(r["category"] in ALLOWED_CATEGORIES for r in rows)
        and all(r["split"] == "test" for r in rows)
        and all(r["licence_evidence_url"] == f"https://arxiv.org/abs/{r['arxiv_id']}" for r in rows)
        and all(r["source_url"] == f"https://arxiv.org/abs/{r['versioned_id']}" for r in rows)
        and all(r["pdf_url"] == f"https://arxiv.org/pdf/{r['versioned_id']}" for r in rows)
        and all(
            normalize_arxiv_id(r["versioned_id"]) == r["arxiv_id"]
            and r["pdf_local_path"] == f"data/recent_pdfs/{r['arxiv_id']}.pdf"
            for r in rows
        )
        and all(int(r["selection_rank"]) == i + 1 for i, r in enumerate(rows)),
        {
            "categories": dict(sorted(Counter(r["category"] for r in rows).items())),
            "selection_ranks": [rows[0]["selection_rank"], rows[-1]["selection_rank"]],
        },
    )

    # ------------------------------------------------------------------
    # 4) Per-paper traceability and licence evidence
    # ------------------------------------------------------------------
    candidate_by_id = {
        normalize_arxiv_id(r["arxiv_id"]): r for r in candidate_records
    }
    licence_by_id = {r["arxiv_id"]: r for r in licence_payload.get("records", [])}
    pdf_by_id = {r["arxiv_id"]: r for r in pdf_payload.get("records", [])}
    contamination_by_id = {
        r["arxiv_id"]: r for r in contamination.get("candidate_checks", [])
    }
    check_by_id = {e["arxiv_id"]: e for e in screening_log.get("checked_candidates", [])}

    traceability_failures: list[dict[str, Any]] = []
    licence_failures: list[dict[str, Any]] = []
    for row in rows:
        aid = row["arxiv_id"]
        cand = candidate_by_id.get(aid)
        if cand is None:
            traceability_failures.append({"arxiv_id": aid, "issue": "missing_candidate"})
            continue
        if normalize_title(cand.get("title", "")) != normalize_title(row["title"]):
            traceability_failures.append({"arxiv_id": aid, "issue": "title_mismatch"})
        if str(cand.get("published", "")) != row["submitted_date"]:
            traceability_failures.append({"arxiv_id": aid, "issue": "submitted_date_mismatch"})
        if str(cand.get("primary_category", "")) != row["category"]:
            traceability_failures.append({"arxiv_id": aid, "issue": "category_mismatch"})
        if str(cand.get("versioned_id", "")) != row["versioned_id"]:
            traceability_failures.append({"arxiv_id": aid, "issue": "versioned_id_mismatch"})
        api_doi = normalize_doi(cand.get("doi", ""))
        if row["doi_source"] == "arxiv_api":
            if not api_doi or normalize_doi(row["doi"]) != api_doi:
                traceability_failures.append({"arxiv_id": aid, "issue": "api_doi_mismatch"})
        elif row["doi_source"] == "arxiv_issued":
            if api_doi != "" or normalize_doi(row["doi"]) != f"10.48550/arxiv.{aid}":
                traceability_failures.append({"arxiv_id": aid, "issue": "issued_doi_mismatch"})
        else:
            traceability_failures.append({"arxiv_id": aid, "issue": "doi_source_invalid"})

        entry = check_by_id.get(aid)
        if not entry or not entry.get("accepted") or entry.get("selection_rank") != int(row["selection_rank"]):
            traceability_failures.append({"arxiv_id": aid, "issue": "accepted_screening_entry"})

        lic = licence_by_id.get(aid)
        if lic is None:
            licence_failures.append({"arxiv_id": aid, "issue": "missing_licence_check"})
        else:
            if not (
                lic.get("licence_status") == "OK"
                and lic.get("licence_found") == row["licence_found"]
                and lic.get("versioned_id") == row["versioned_id"]
                and lic.get("title_matches_snapshot") is True
                and lic.get("abstract_matches_snapshot") is True
                and lic.get("evidence_url") == row["licence_evidence_url"]
                and lic.get("request_url") == row["source_url"]
                and lic.get("http_status") == 200
                and lic.get("error") is None
                and SHA256_RE.match(str(lic.get("response_sha256", "")))
            ):
                licence_failures.append({"arxiv_id": aid, "issue": "licence_evidence_mismatch"})
        pdf = pdf_by_id.get(aid)
        if pdf is None:
            licence_failures.append({"arxiv_id": aid, "issue": "missing_pdf_check"})
        else:
            if not (
                pdf.get("pdf_sha256") == row["pdf_sha256"]
                and str(pdf.get("n_pages")) == row["n_pages"]
                and str(pdf.get("text_chars")) == row["text_chars"]
                and pdf.get("english") is True
                and pdf.get("magic_ok") is True
            ):
                licence_failures.append({"arxiv_id": aid, "issue": "pdf_check_mismatch"})
        cont = contamination_by_id.get(aid)
        if cont is None or cont.get("identity_conflicts") != [] or cont.get("reference_8gram_overlap_count") != 0:
            traceability_failures.append({"arxiv_id": aid, "issue": "contamination_check_entry"})

    report.check(
        "every_csv_row_traceable_to_candidate_snapshot_and_screening",
        not traceability_failures,
        {"rows": len(rows), "failures": traceability_failures[:20]},
    )
    report.check(
        "every_csv_row_has_ok_licence_and_matching_pdf_evidence",
        not licence_failures,
        {"rows": len(rows), "failures": licence_failures[:20]},
    )
    # Across all abs checks, any downloaded PDF must have an OK licence check.
    bad_downloads = [
        r["arxiv_id"]
        for r in pdf_payload.get("records", [])
        if licence_by_id.get(r["arxiv_id"], {}).get("licence_status") != "OK"
    ]
    report.check(
        "no_pdf_downloaded_for_non_ok_licence_candidate",
        not bad_downloads,
        {"pdf_downloads": len(pdf_payload.get("records", [])), "bad_downloads": bad_downloads},
    )
    report.check(
        "licence_payload_counts_match_records",
        licence_payload.get("checked_count") == len(licence_payload.get("records", []))
        and licence_payload.get("status_counts")
        == dict(sorted(Counter(r["licence_status"] for r in licence_payload.get("records", [])).items()))
        and licence_payload.get("licence_found_counts")
        == dict(sorted(Counter(r["licence_found"] for r in licence_payload.get("records", [])).items())),
        {
            "checked_count": licence_payload.get("checked_count"),
            "status_counts": licence_payload.get("status_counts"),
            "licence_found_counts": licence_payload.get("licence_found_counts"),
        },
    )

    # Local PDF directory must contain exactly the recorded verified PDF files.
    pdf_dir_files = {
        f"data/recent_pdfs/{p.name}"
        for p in pdf_dir.glob("*.pdf")
    } if pdf_dir.exists() else set()
    recorded_pdf_files = {
        r["local_path"] for r in pdf_payload.get("records", []) if r.get("local_path")
    }
    report.check(
        "local_recent_pdf_set_matches_pdf_checks_exactly",
        pdf_dir_files == recorded_pdf_files and bool(pdf_dir_files),
        {
            "local_pdf_files": len(pdf_dir_files),
            "recorded_pdf_files": len(recorded_pdf_files),
            "extra_local": sorted(pdf_dir_files - recorded_pdf_files)[:10],
            "missing_local": sorted(recorded_pdf_files - pdf_dir_files)[:10],
        },
    )

    # ------------------------------------------------------------------
    # 5) Local PDF integrity and recomputed full-text checks
    # ------------------------------------------------------------------
    local_pdf_failures: list[dict[str, Any]] = []
    accepted_ngrams: dict[str, set[str]] = {}
    accepted_raw_ngrams: dict[str, set[str]] = {}
    reference_rebuild: dict[str, Any] | None = None
    recomputed_overlap_failures: list[dict[str, Any]] = []
    recomputed_pairwise: list[dict[str, Any]] = []
    if not args.skip_fulltext_recompute:
        try:
            reference_rebuild = build_helpers.build_reference_data(
                DEFAULT_REFERENCE_CSVS, DEFAULT_REFERENCE_PDF_DIRS
            )
        except Exception as exc:  # noqa: BLE001
            report.fail(f"reference_rebuild_failed: {type(exc).__name__}: {exc}")
        ref_pdf_records = {
            r["arxiv_id"]: r
            for r in contamination.get("reference_pdfs", {}).get("records", [])
        }
        if reference_rebuild is not None:
            report.check(
                "reference_pool_rebuilt_from_current_training_dev_files",
                reference_rebuild["reference_pdf_count"] == len(ref_pdf_records)
                and reference_rebuild["reference_ngram_union_size"]
                == contamination.get("reference_pdfs", {}).get("ngram_union_size")
                and reference_rebuild["reference_raw_ngram_union_size"]
                == contamination.get("reference_pdfs", {}).get("raw_ngram_union_size")
                and all(
                    reference_rebuild["reference_pdf_records"][i]["sha256"]
                    == ref_pdf_records.get(reference_rebuild["reference_pdf_records"][i]["arxiv_id"], {}).get("sha256")
                    for i in range(len(reference_rebuild["reference_pdf_records"]))
                ),
                {
                    "reference_pdfs": reference_rebuild["reference_pdf_count"],
                    "substantive_ngram_union": reference_rebuild["reference_ngram_union_size"],
                    "raw_ngram_union": reference_rebuild["reference_raw_ngram_union_size"],
                },
            )
        for row in rows:
            aid = row["arxiv_id"]
            path = REPO_ROOT / row["pdf_local_path"]
            if not path.exists():
                local_pdf_failures.append({"arxiv_id": aid, "issue": "pdf_missing"})
                continue
            info = build_helpers.extract_pdf_info(path)
            english = build_helpers.english_metrics(info["text"])
            title_recall = build_helpers.title_token_recall(row["title"], info["first_pages_text"])
            pdf_record = pdf_by_id.get(aid, {})
            checks = [
                info["magic_ok"],
                info["extract_error"] is None,
                info["sha256"] == row["pdf_sha256"] == pdf_record.get("pdf_sha256"),
                info["n_pages"] == int(row["n_pages"]) == int(pdf_record.get("n_pages", -1)),
                info["text_chars"] == int(row["text_chars"]) == int(pdf_record.get("text_chars", -1)),
                int(row["text_chars"]) > build_helpers.MIN_TEXT_CHARS,
                english["english"] is True,
                title_recall >= 0.5,
                int(row["abstract_chars"]) >= build_helpers.MIN_ABSTRACT_CHARS,
            ]
            if not all(checks):
                local_pdf_failures.append(
                    {
                        "arxiv_id": aid,
                        "issue": "local_pdf_or_text_check_failed",
                        "sha_match": info["sha256"] == row["pdf_sha256"],
                        "pages": [info["n_pages"], row["n_pages"]],
                        "text_chars": [info["text_chars"], row["text_chars"]],
                        "english": english["english"],
                        "title_recall": title_recall,
                        "extract_error": info["extract_error"],
                    }
                )
            if reference_rebuild is not None:
                sub_ng = substantive_eight_grams(info["text"])
                raw_ng = eight_grams(info["text"])
                accepted_ngrams[aid] = sub_ng
                accepted_raw_ngrams[aid] = raw_ng
                identity = identity_conflicts(row, reference_rebuild["identity_index"])
                overlap = build_helpers.reference_8gram_check(
                    aid, sub_ng, raw_ng, reference_rebuild
                )
                stored_cont = contamination_by_id.get(aid, {})
                if not (
                    identity == []
                    and overlap["reference_8gram_overlap_count"] == 0
                    and stored_cont.get("reference_8gram_overlap_count") == 0
                    and stored_cont.get("raw_reference_8gram_overlap_count")
                    == overlap["raw_reference_8gram_overlap_count"]
                ):
                    recomputed_overlap_failures.append(
                        {
                            "arxiv_id": aid,
                            "identity_conflicts": identity,
                            "recomputed_substantive_overlap": overlap["reference_8gram_overlap_count"],
                            "recomputed_raw_overlap": overlap["raw_reference_8gram_overlap_count"],
                            "stored": stored_cont.get("reference_8gram_overlap_count"),
                        }
                    )
        if reference_rebuild is not None:
            ids = [r["arxiv_id"] for r in rows]
            for i, left in enumerate(ids):
                for right in ids[i + 1 :]:
                    overlap = eight_gram_overlap_sets(accepted_ngrams[left], accepted_ngrams[right])
                    if overlap["overlap_count"] > 0:
                        recomputed_pairwise.append(
                            {
                                "arxiv_id_a": left,
                                "arxiv_id_b": right,
                                "overlap_count": overlap["overlap_count"],
                                "overlap_sha256": overlap["overlap_sha256"],
                            }
                        )
            recomputed_pairwise.sort(
                key=lambda item: (-item["overlap_count"], item["arxiv_id_a"], item["arxiv_id_b"])
            )
            stored_pairwise = [
                item
                for item in contamination.get("accepted_cross_check", {}).get(
                    "accepted_pairwise_8gram_overlap_pair_details", []
                )
            ]
            stored_pairs = {
                (x["arxiv_id_a"], x["arxiv_id_b"]): x["overlap_count"] for x in stored_pairwise
            }
            recomputed_pairs = {
                (x["arxiv_id_a"], x["arxiv_id_b"]): x["overlap_count"] for x in recomputed_pairwise
            }
            report.check(
                "recomputed_accepted_pairwise_8gram_overlap_matches_evidence",
                stored_pairs == recomputed_pairs
                and len(stored_pairwise) == summary.get("pairwise_8gram_overlap_pairs")
                and len(recomputed_pairwise)
                == contamination.get("accepted_cross_check", {}).get(
                    "accepted_pairwise_8gram_overlap_pairs"
                ),
                {
                    "pairs": len(recomputed_pairwise),
                    "max_overlap": max((x["overlap_count"] for x in recomputed_pairwise), default=0),
                },
            )
    report.check(
        "local_pdf_hashes_text_layer_english_title_check",
        not local_pdf_failures and (args.skip_fulltext_recompute or bool(accepted_ngrams)),
        {"checked": len(rows), "failures": local_pdf_failures[:20]},
    )
    report.check(
        "recomputed_zero_identity_and_substantive_8gram_overlap_with_references",
        not recomputed_overlap_failures,
        {
            "checked": len(accepted_ngrams),
            "failures": recomputed_overlap_failures[:20],
            "reference_pdfs": reference_rebuild["reference_pdf_count"] if reference_rebuild else None,
        },
    )

    # Evidence summary cross-checks
    acc = contamination.get("accepted_cross_check", {})
    report.check(
        "contamination_evidence_declares_zero_ref_overlap_and_duplicates",
        acc.get("accepted_count") == len(rows)
        and acc.get("accepted_vs_reference_identity_conflicts") == {}
        and acc.get("accepted_vs_reference_8gram_overlap_count") == 0
        and acc.get("accepted_duplicate_identity") == {}
        and summary.get("duplicate_identity") == {}
        and bool(contamination.get("caveat")),
        {
            "accepted_count": acc.get("accepted_count"),
            "reference_identity_conflicts": acc.get("accepted_vs_reference_identity_conflicts"),
            "reference_8gram_overlap_count": acc.get("accepted_vs_reference_8gram_overlap_count"),
            "pairwise_pairs": acc.get("accepted_pairwise_8gram_overlap_pairs"),
        },
    )

    # ------------------------------------------------------------------
    # 6) Summary/evidence hashes and counts
    # ------------------------------------------------------------------
    output_info = summary.get("outputs", {})
    report.check(
        "summary_csv_hash_and_bytes_match",
        output_info.get("csv_sha256") == sha256_file(csv_path)
        and output_info.get("csv_bytes") == csv_path.stat().st_size
        and output_info.get("csv_path") == "m1/data/recent_test_set.csv",
        output_info,
    )
    evidence_hashes_ok = True
    evidence_hash_details: dict[str, Any] = {}
    for name, meta in summary.get("evidence_files", {}).items():
        path = evidence_dir / name
        ok = (
            path.exists()
            and meta.get("sha256") == sha256_file(path)
            and meta.get("bytes") == path.stat().st_size
        )
        evidence_hashes_ok = evidence_hashes_ok and ok
        evidence_hash_details[name] = {"ok": ok, "sha256": meta.get("sha256")}
    report.check("summary_evidence_file_hashes_match", evidence_hashes_ok, evidence_hash_details)
    report.check(
        "summary_row_summary_matches_csv",
        summary.get("row_summary") == summarize_recent_rows(rows),
        {"computed": summarize_recent_rows(rows)},
    )
    report.check(
        "summary_cutoff_and_rejected_counts_match_evidence",
        summary.get("accepted_count") == len(rows)
        and summary.get("checked_candidates") == len(checked_entries)
        and summary.get("rejected_reason_counts") == dict(actual_rejected_counts)
        and summary.get("not_checked_due_to_target_reached")
        == screening_log.get("not_checked_due_to_target_reached")
        and summary.get("cutoff", {}).get("cutoff_timestamp_utc") == cutoffs["cutoff_timestamp_utc"]
        and summary.get("cutoff", {}).get("cutoff_date") == cutoffs["cutoff_date"]
        and summary.get("cutoff", {}).get("valid_for_all_evaluated_models") is False
        and summary.get("local_validation_error") is None
        and summary.get("minimum_met") is True
        and summary.get("target_met") is True,
        {
            "accepted_count": summary.get("accepted_count"),
            "checked_candidates": summary.get("checked_candidates"),
            "rejected_reason_counts": summary.get("rejected_reason_counts"),
            "minimum_met": summary.get("minimum_met"),
            "target_met": summary.get("target_met"),
        },
    )
    input_meta = screening_log.get("inputs", {})
    report.check(
        "screening_input_hashes_and_candidate_pool_match",
        input_meta.get("cutoffs_sha256") == sha256_file(evidence_dir / "model_cutoffs.json")
        and input_meta.get("candidates_sha256") == sha256_file(evidence_dir / "arxiv_candidates.json")
        and summary.get("candidate_pool", {}).get("unique_candidates")
        == candidates_payload.get("unique_candidates")
        and summary.get("candidate_pool", {}).get("combined_rows_before_dedupe")
        == candidates_payload.get("combined_rows_before_dedupe")
        and summary.get("candidate_pool", {}).get("collapsed_version_rows_total")
        == candidates_payload.get("collapsed_version_rows_total")
        and summary.get("candidate_pool", {}).get("revised_version_candidates")
        == candidates_payload.get("revised_version_candidates")
        and summary.get("candidate_pool", {}).get("failed_queries")
        == candidates_payload.get("failed_queries", []),
        {"inputs": input_meta, "candidate_pool": summary.get("candidate_pool")},
    )
    report.check(
        "reference_evidence_identity_sources_match_tracked_csvs",
        all(
            src.get("sha256") == sha256_file(REPO_ROOT / src["path"])
            for src in contamination.get("reference_identity", {}).get("sources", [])
        )
        and len(contamination.get("reference_identity", {}).get("sources", [])) == 2,
        {"sources": contamination.get("reference_identity", {}).get("sources")},
    )
    report.check(
        "evidence_declares_cutoff_proxy_pending_and_closed_model_caveats",
        bool(summary.get("caveats"))
        and any("closed-model" in c or "closed-model/closed-corpus" in c for c in summary.get("caveats", []))
        and any("PENDING-EXTERNAL" in c for c in summary.get("caveats", []))
        and "closed-corpus" in contamination.get("caveat", "")
        and bool(cutoffs.get("caveat")),
        {"summary_caveats": summary.get("caveats")},
    )

    # ------------------------------------------------------------------
    # 7) Report presence and required content markers
    # ------------------------------------------------------------------
    report_text = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
    required_markers = [
        cutoffs["cutoff_timestamp_utc"],
        cutoffs["cutoff_date"],
        "PENDING-EXTERNAL",
        "closed",
        "8-gram",
        "30",
        "50",
        "CC BY-SA 4.0",
        "CC0 1.0",
        "Q-07",
    ]
    missing_markers = [m for m in required_markers if m not in report_text]
    report.check(
        "contamination_report_present_with_required_claims",
        bool(report_text) and not missing_markers,
        {"path": str(report_path.relative_to(REPO_ROOT)), "missing_markers": missing_markers},
    )

    passed = not report.errors
    result = {
        "task": "M1-009",
        "generated_utc": generated_utc,
        "passed": passed,
        "errors": report.errors,
        "checks": report.checks,
        "summary": {
            "csv": str(csv_path.relative_to(REPO_ROOT)) if csv_path.is_relative_to(REPO_ROOT) else str(csv_path),
            "csv_sha256": sha256_file(csv_path),
            "accepted_papers": len(rows),
            "minimum_required": MIN_RECENT_TEST_PAPERS,
            "target": TARGET_RECENT_TEST_PAPERS,
            "cutoff_timestamp_utc": cutoffs["cutoff_timestamp_utc"],
            "cutoff_date": cutoffs["cutoff_date"],
            "valid_for_all_evaluated_models": cutoffs.get("valid_for_all_evaluated_models"),
            "pending_model_cutoffs": cutoffs.get("pending_model_cutoffs", []),
            "checked_candidates": len(checked_entries),
            "rejected_reason_counts": dict(actual_rejected_counts),
            "reference_pdf_count": contamination.get("reference_pdfs", {}).get("count"),
            "recomputed_reference_8gram_union_size": reference_rebuild["reference_ngram_union_size"]
            if reference_rebuild
            else None,
            "pairwise_8gram_overlap_pairs": summary.get("pairwise_8gram_overlap_pairs"),
            "local_pdf_count": len(pdf_dir_files),
        },
        "evidence_dir": str(evidence_dir.relative_to(REPO_ROOT))
        if evidence_dir.is_relative_to(REPO_ROOT)
        else str(evidence_dir),
    }
    out_path = evidence_dir / "validation_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, ensure_ascii=False))
    print(f"checks={len(report.checks)} passed={passed}")
    if report.errors:
        for err in report.errors[:30]:
            print("ERROR:", err, file=sys.stderr)
        return 1
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
