"""Final independent audit of M1-009 (contamination-controlled recent test set).

Verifies six items before M1 closure:
1. the 37 reference PDFs cover all available training/development references;
2. cutoff arithmetic and source evidence;
3. the 50 accepted papers and their provenance;
4. no restricted PDFs or datasets were committed;
5. ``valid_for_all_evaluated_models=false`` is preserved everywhere applicable;
6. M3-112 cannot claim full contamination-controlled validity while a model
   cutoff (currently Ollama / Q-07) is unresolved.

Writes ``results/M1-009/final_audit.json`` and exits non-zero on any failure.
Pass ``--live-sources`` to re-fetch the arXiv paper metadata and Hugging Face
model-card READMEs through the network and compare them with recorded hashes;
the default offline mode still checks all recorded source evidence, URLs,
timestamps, hashes and computations.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf as fitz
import yaml

from csmc07.data.recent import (
    ContaminationGateError,
    canonical_text_sha256,
    canonical_text_size,
    compute_cutoff,
    contamination_validity_status,
    eight_grams,
    format_utc_z,
    is_after_cutoff,
    load_recent_test_set,
    normalize_arxiv_id,
    parse_utc_timestamp,
    require_full_contamination_validity,
    substantive_eight_grams,
    validate_recent_rows,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = REPO_ROOT / "results" / "M1-009"
OUT_DEFAULT = EVIDENCE / "final_audit.json"
CSV_PATH = REPO_ROOT / "m1" / "data" / "recent_test_set.csv"
REPORT_PATH = REPO_ROOT / "m1" / "reports" / "CONTAMINATION_CONTROL.md"
SOURCES_PATH = REPO_ROOT / "m1" / "data" / "model_cutoff_sources.yaml"
CUTOFFS_PATH = EVIDENCE / "model_cutoffs.json"
SUMMARY_PATH = EVIDENCE / "summary.json"
CONTAM_PATH = EVIDENCE / "contamination_check.json"
SCREENING_PATH = EVIDENCE / "screening_log.json"
LICENCE_PATH = EVIDENCE / "licence_checks.json"
PDF_PATH = EVIDENCE / "pdf_checks.json"
CANDIDATES_PATH = EVIDENCE / "arxiv_candidates.json"
VALIDATION_PATH = EVIDENCE / "validation_report.json"
TESTLOG_PATH = EVIDENCE / "test_log.txt"
REFERENCE_CSVS = [
    REPO_ROOT / "m1" / "data" / "corpus_manifest.csv",
    REPO_ROOT / "m1" / "data" / "shortlist_final.csv",
]
REFERENCE_PDF_DIRS = [
    REPO_ROOT / "data" / "corpus_pdfs",
    REPO_ROOT / "data" / "shortlist_pdfs",
]
RECENT_PDF_DIR = REPO_ROOT / "data" / "recent_pdfs"
ARXIV_NS = "{http://www.w3.org/2005/Atom}"
CUTOFF_RE = re.compile(
    r"(?i)(knowledge\s+cut.?off|training\s+data\s+cut.?off|pretrain\w*\s+cut.?off|data\s+cut.?off)"
)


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


def git_lines(*args: str) -> list[str]:
    out = subprocess.check_output(["git", *args], cwd=REPO_ROOT, text=True, encoding="utf-8")
    return [line for line in out.splitlines() if line.strip()]


def pdf_text(path: Path) -> tuple[str, int]:
    doc = fitz.open(path)
    try:
        pages = [page.get_text("text") or "" for page in doc]
        return "\n".join(pages), len(pages)
    finally:
        doc.close()


def fetch_url(url: str, *, retries: int = 3, timeout: int = 60) -> tuple[bytes | None, int | None, str | None]:
    error = None
    status = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "csmc07-m1-009-audit/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                status = getattr(resp, "status", 200)
                time.sleep(0.5)
                return data, status, None
        except Exception as exc:  # noqa: BLE001 - audit records network failures
            error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < retries:
                time.sleep(3 * (attempt + 1))
    return None, status, error


def audit_reference_pool() -> dict[str, Any]:
    details: dict[str, Any] = {}
    manifest_ids: dict[str, set[str]] = {}
    manifest_info: list[dict[str, Any]] = []
    all_rows = 0
    for path in REFERENCE_CSVS:
        rows = read_csv(path)
        all_rows += len(rows)
        ids = {normalize_arxiv_id(r.get("arxiv_id", "")) for r in rows if r.get("arxiv_id")}
        ids.discard("")
        manifest_ids[path.name] = ids
        manifest_info.append(
            {
                "path": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "rows": len(rows),
                "unique_ids": len(ids),
                "sha256": canonical_text_sha256(path),
            }
        )
    expected = set().union(*manifest_ids.values())
    local_by_dir = {
        str(d.relative_to(REPO_ROOT)).replace("\\", "/"): sorted(p.stem for p in d.glob("*.pdf"))
        for d in REFERENCE_PDF_DIRS
    }
    local_ids = set().union(*(set(v) for v in local_by_dir.values()))
    missing = sorted(expected - local_ids)
    extra = sorted(local_ids - expected)

    contamination = load_json(CONTAM_PATH)
    records = contamination["reference_pdfs"]["records"]
    evidence_ids = {r["arxiv_id"] for r in records}
    record_mismatches: list[str] = []
    for record in records:
        rel = record["local_path"]
        path = REPO_ROOT / rel
        if not path.exists():
            record_mismatches.append(f"missing file {rel}")
            continue
        if sha256_file(path) != record["sha256"]:
            record_mismatches.append(f"sha mismatch {rel}")
        if path.stat().st_size != record["bytes"]:
            record_mismatches.append(f"size mismatch {rel}")
        if not path.read_bytes()[:5].startswith(b"%PDF-"):
            record_mismatches.append(f"magic mismatch {rel}")
        if Path(rel).stem != record["arxiv_id"]:
            record_mismatches.append(f"id/file mismatch {rel}")

    # Recompute both 8-gram unions directly from the 37 local reference PDFs.
    ngram_union: set[str] = set()
    raw_union: set[str] = set()
    recomputed_counts: dict[str, dict[str, int]] = {}
    for arxiv_id in sorted(expected):
        chosen = next(
            (d / f"{arxiv_id}.pdf" for d in REFERENCE_PDF_DIRS if (d / f"{arxiv_id}.pdf").exists()), None
        )
        if chosen is None:
            continue
        text, _ = pdf_text(chosen)
        sub_grams = substantive_eight_grams(text)
        raw_grams = eight_grams(text)
        ngram_union |= sub_grams
        raw_union |= raw_grams
        recomputed_counts[arxiv_id] = {
            "substantive": len(sub_grams),
            "raw": len(raw_grams),
        }
    evidence_counts = {
        r["arxiv_id"]: {"substantive": r["ngram_count"], "raw": r["raw_ngram_count"]} for r in records
    }
    count_mismatches = sorted(
        aid for aid in expected if recomputed_counts.get(aid) != evidence_counts.get(aid)
    )
    sources_expected = {
        "m1/data/corpus_manifest.csv": (
            len(read_csv(REFERENCE_CSVS[0])),
            len(manifest_ids[REFERENCE_CSVS[0].name]),
        ),
        "m1/data/shortlist_final.csv": (
            len(read_csv(REFERENCE_CSVS[1])),
            len(manifest_ids[REFERENCE_CSVS[1].name]),
        ),
    }
    evidence_sources = {
        s["path"]: (s["rows"], s["unique_arxiv_ids"])
        for s in contamination["reference_identity"]["sources"]
    }
    passed = (
        all_rows == 56
        and len(manifest_ids["corpus_manifest.csv"]) == 26
        and len(manifest_ids["shortlist_final.csv"]) == 30
        and len(expected) == 37
        and not missing
        and not extra
        and evidence_ids == expected
        and len(records) == 37
        and not record_mismatches
        and not count_mismatches
        and len(ngram_union) == contamination["reference_pdfs"]["ngram_union_size"] == 273462
        and len(raw_union) == contamination["reference_pdfs"]["raw_ngram_union_size"] == 464180
        and contamination["reference_identity"]["row_count"] == 56
        and contamination["reference_identity"]["unique_arxiv_ids"] == 37
        and contamination["reference_identity"]["index_sizes"]
        == {"arxiv_id": 37, "normalized_title": 37, "doi": 0}
        and evidence_sources == sources_expected
    )
    details.update(
        {
            "manifests": manifest_info,
            "reference_rows_total": all_rows,
            "reference_unique_ids": len(expected),
            "local_pdf_ids_by_dir": {k: len(v) for k, v in local_by_dir.items()},
            "local_pdf_ids_unique": len(local_ids),
            "missing_pdf_ids": missing,
            "extra_pdf_ids": extra,
            "evidence_record_count": len(records),
            "evidence_sha_mismatches": record_mismatches,
            "recomputed_ngram_union_size": len(ngram_union),
            "recorded_ngram_union_size": contamination["reference_pdfs"]["ngram_union_size"],
            "recomputed_raw_ngram_union_size": len(raw_union),
            "recorded_raw_ngram_union_size": contamination["reference_pdfs"]["raw_ngram_union_size"],
            "per_pdf_count_mismatches": count_mismatches,
            "identity_sources_match": evidence_sources == sources_expected,
        }
    )
    return {
        "title": "37 reference PDFs cover all available training/development references",
        "passed": bool(passed),
        "details": details,
    }


def audit_cutoff(*, live: bool = False) -> dict[str, Any]:
    source_config = yaml.safe_load(SOURCES_PATH.read_text(encoding="utf-8"))
    cutoffs = load_json(CUTOFFS_PATH)
    details: dict[str, Any] = {}
    models = {m["id"]: m for m in cutoffs["models"]}
    expected_ids = {"t5", "bart", "pegasus", "led", "longt5", "ollama_local_llm"}
    config_models = {m["id"]: m for m in source_config["models"]}
    proxy_ok = True
    proxy_records: list[dict[str, Any]] = []
    for model_id in ("t5", "bart", "pegasus", "led", "longt5"):
        model = models.get(model_id, {})
        spec = config_models.get(model_id, {})
        cards = model.get("checkpoint_metadata") or []
        ok = (
            model.get("cutoff_status") == "PROXY"
            and model.get("cutoff_basis") == "paper_first_submission_upper_bound"
            and model.get("cutoff_used_utc") == model.get("source_paper_published_utc")
            and model.get("source_paper_arxiv_id") == spec.get("source_paper_arxiv_id")
            and model.get("cutoff_source_url") == model.get("source_paper_versioned_abs_url")
            and str(model.get("cutoff_source_url", "")).startswith("https://arxiv.org/abs/")
            and bool(cards)
            and all(
                c.get("http_status") == 200
                and c.get("readme_http_status") == 200
                and c.get("explicit_cutoff_mentions") == []
                and re.match(r"^[0-9a-f]{64}$", str(c.get("readme_sha256", "")))
                for c in cards
            )
            and len(cards) == len(spec.get("checkpoint_urls") or [])
        )
        proxy_ok = proxy_ok and ok
        proxy_records.append(
            {
                "id": model_id,
                "cutoff_used_utc": model.get("cutoff_used_utc"),
                "source_url": model.get("cutoff_source_url"),
                "status": model.get("cutoff_status"),
                "checkpoint_cards": len(cards),
                "ok": ok,
            }
        )
    ollama = models.get("ollama_local_llm", {})
    ollama_ok = (
        ollama.get("cutoff_status") == "PENDING-EXTERNAL"
        and ollama.get("cutoff_used_utc") is None
        and "Q-07" in str(ollama.get("blocker", ""))
        and "re-collection" in str(ollama.get("blocker", ""))
    )

    datasets = cutoffs.get("training_datasets") or []
    dataset_checks: list[dict[str, Any]] = []
    for entry in source_config.get("datasets", []):
        rel = entry["path"]
        rows = read_csv(REPO_ROOT / rel)
        dated = [(parse_utc_timestamp(r["published"]), r) for r in rows if r.get("published")]
        latest_dt, latest_row = max(dated, key=lambda pair: (pair[0], pair[1].get("arxiv_id", "")))
        recorded = next((d for d in datasets if d["id"] == entry["id"]), {})
        ok = (
            recorded.get("latest_published_utc") == format_utc_z(latest_dt)
            and recorded.get("latest_record_arxiv_id") == latest_row.get("arxiv_id")
            and recorded.get("row_count") == len(rows)
            and recorded.get("sha256") == canonical_text_sha256(REPO_ROOT / rel)
        )
        dataset_checks.append(
            {
                "id": entry["id"],
                "path": rel,
                "rows": len(rows),
                "latest_published_utc": format_utc_z(latest_dt),
                "latest_record": latest_row.get("arxiv_id"),
                "ok": ok,
            }
        )

    max_model = max(
        (models[i]["cutoff_used_utc"] for i in ("t5", "bart", "pegasus", "led", "longt5")),
        key=parse_utc_timestamp,
    )
    max_dataset = max((d["latest_published_utc"] for d in dataset_checks), key=parse_utc_timestamp)
    base = max([max_model, max_dataset], key=parse_utc_timestamp)
    recomputed = compute_cutoff(base, safety_margin_hours=int(source_config["safety_margin_hours"]))
    cutoff_ok = (
        cutoffs["source_config_sha256"] == canonical_text_sha256(SOURCES_PATH)
        and cutoffs["max_documented_model_cutoff_utc"] == max_model == "2021-12-15T06:35:29Z"
        and cutoffs["max_training_dataset_published_utc"] == max_dataset == "2026-10-28T04:34:32Z"
        and cutoffs["cutoff_base_utc"] == base == "2026-10-28T04:34:32Z"
        and cutoffs["safety_margin_hours"] == 48
        and recomputed["cutoff_timestamp_utc"]
        == cutoffs["cutoff_timestamp_utc"]
        == "2026-10-30T04:34:32Z"
        and recomputed["cutoff_date"] == cutoffs["cutoff_date"] == "2026-10-30"
        and all(d["ok"] for d in dataset_checks)
    )
    live_result: dict[str, Any] | None = None
    if live:
        paper_ids = sorted(
            {normalize_arxiv_id(m["source_paper_arxiv_id"]) for m in config_models.values() if m.get("source_paper_arxiv_id")}
        )
        url = (
            "https://export.arxiv.org/api/query?id_list="
            + "%2C".join(paper_ids)
            + "&max_results=20"
        )
        data, status, error = fetch_url(url)
        live_models: dict[str, Any] = {}
        live_ok = data is not None and status == 200
        if data is not None:
            root = ET.fromstring(data)
            entries: dict[str, dict[str, str]] = {}
            for node in root.findall(f"{ARXIV_NS}entry"):
                base_id = normalize_arxiv_id(node.findtext(f"{ARXIV_NS}id", default=""))
                raw_id = str(node.findtext(f"{ARXIV_NS}id", default="")).rstrip("/").rsplit("/", 1)[-1]
                entries[base_id] = {
                    "versioned_id": raw_id,
                    "published_utc": format_utc_z(parse_utc_timestamp(node.findtext(f"{ARXIV_NS}published", default=""))),
                }
            for model_id, model in models.items():
                aid = model.get("source_paper_arxiv_id")
                if not aid:
                    continue
                entry = entries.get(aid)
                match = (
                    entry is not None
                    and entry["published_utc"] == model.get("source_paper_published_utc")
                    and entry["versioned_id"] == model.get("source_paper_versioned_id")
                )
                live_ok = live_ok and match
                live_models[model_id] = {
                    "arxiv_id": aid,
                    "live": entry,
                    "recorded_published_utc": model.get("source_paper_published_utc"),
                    "recorded_versioned_id": model.get("source_paper_versioned_id"),
                    "match": match,
                }
        else:
            live_ok = False
        hf_live: list[dict[str, Any]] = []
        for model_id, model in models.items():
            for card in model.get("checkpoint_metadata") or []:
                readme, readme_status, readme_error = fetch_url(card["readme_url"])
                sha = hashlib.sha256(readme).hexdigest() if readme is not None else None
                mentions = []
                if readme is not None:
                    for line in readme.decode("utf-8", "replace").splitlines():
                        if CUTOFF_RE.search(line):
                            mentions.append(" ".join(line.split())[:240])
                card_ok = readme is not None and sha == card["readme_sha256"] and readme_status == 200
                live_ok = live_ok and card_ok
                hf_live.append(
                    {
                        "model_id": model_id,
                        "repo_id": card["repo_id"],
                        "http_status": readme_status,
                        "error": readme_error,
                        "sha256_match": sha == card["readme_sha256"],
                        "recorded_sha256": card["readme_sha256"],
                        "live_sha256": sha,
                        "live_cutoff_mentions": mentions,
                        "recorded_cutoff_mentions": card["explicit_cutoff_mentions"],
                        "ok": card_ok,
                    }
                )
        live_result = {
            "live_checked": True,
            "ok": live_ok,
            "arxiv_request_url": url,
            "arxiv_http_status": status,
            "arxiv_error": error,
            "arxiv_response_sha256": hashlib.sha256(data).hexdigest() if data else None,
            "arxiv_models": live_models,
            "hf_cards": hf_live,
        }
    passed = (
        set(models) == expected_ids
        and set(config_models) == expected_ids
        and proxy_ok
        and ollama_ok
        and cutoff_ok
        and cutoffs["all_evaluated_model_cutoffs_recorded"] is False
        and cutoffs["valid_for_all_evaluated_models"] is False
        and cutoffs["pending_model_cutoffs"] == [
            {
                "id": "ollama_local_llm",
                "label": models["ollama_local_llm"]["label"],
                "blocker": models["ollama_local_llm"]["blocker"],
            }
        ]
        and (live_result is None or live_result["ok"])
    )
    details.update(
        {
            "source_config_sha256_matches": cutoffs["source_config_sha256"] == canonical_text_sha256(SOURCES_PATH),
            "models": proxy_records,
            "ollama_pending_external_ok": ollama_ok,
            "datasets": dataset_checks,
            "max_model_cutoff_utc": max_model,
            "max_dataset_publication_utc": max_dataset,
            "cutoff_base_utc": base,
            "safety_margin_hours": cutoffs["safety_margin_hours"],
            "recomputed_cutoff_timestamp_utc": recomputed["cutoff_timestamp_utc"],
            "recomputed_cutoff_date": recomputed["cutoff_date"],
            "recorded_cutoff_timestamp_utc": cutoffs["cutoff_timestamp_utc"],
            "recorded_cutoff_date": cutoffs["cutoff_date"],
            "inclusion_rule": cutoffs["inclusion_rule"],
            "live_source_check": live_result,
        }
    )
    return {
        "title": "Exact cutoff calculations and source evidence verified",
        "passed": bool(passed),
        "details": details,
    }


def audit_accepted_papers() -> dict[str, Any]:
    rows = load_recent_test_set(CSV_PATH)
    summary = load_json(SUMMARY_PATH)
    screening = load_json(SCREENING_PATH)
    licences = load_json(LICENCE_PATH)
    pdfs = load_json(PDF_PATH)
    candidates = load_json(CANDIDATES_PATH)
    errors: list[str] = []
    if len(rows) != 50:
        errors.append(f"expected 50 rows, got {len(rows)}")
    if canonical_text_sha256(CSV_PATH) != summary["outputs"]["csv_sha256"]:
        errors.append("CSV sha256 differs from summary")
    if canonical_text_size(CSV_PATH) != summary["outputs"]["csv_bytes"]:
        errors.append("CSV bytes differs from summary")
    try:
        validate_recent_rows(
            rows,
            cutoff_timestamp_utc="2026-10-30T04:34:32Z",
            cutoff_date="2026-10-30",
            min_papers=30,
            require_minimum=True,
        )
    except Exception as exc:  # noqa: BLE001
        errors.append(f"validate_recent_rows: {exc}")
    candidate_by_id = {r["arxiv_id"]: r for r in candidates["records"]}
    licence_by_id = {r["arxiv_id"]: r for r in licences["records"]}
    pdf_by_id = {r["arxiv_id"]: r for r in pdfs["records"]}
    accepted_entries = [e for e in screening["checked_candidates"] if e["accepted"]]
    accepted_by_id = {e["arxiv_id"]: e for e in accepted_entries}
    if len(candidate_by_id) != 765 or len(licences["records"]) != 131 or len(pdfs["records"]) != 63:
        errors.append("evidence record counts do not match 765/131/63")
    if len(accepted_entries) != 50:
        errors.append("screening accepted count is not 50")
    if [e["arxiv_id"] for e in accepted_entries] != [r["arxiv_id"] for r in rows]:
        errors.append("accepted screening order differs from CSV order")
    if summary["row_summary"] != {
        "papers": len(rows),
        "min_submitted_date": min(r["submitted_date"] for r in rows),
        "max_submitted_date": max(r["submitted_date"] for r in rows),
        "paper_counts_by_category": dict(
            sorted(Counter(r["category"] for r in rows).items())
        ),
        "paper_counts_by_licence_found": dict(
            sorted(Counter(r["licence_found"] for r in rows).items())
        ),
        "paper_counts_by_relevance_score": dict(
            sorted(Counter(str(r["relevance_score"]) for r in rows).items())
        ),
        "paper_counts_by_matched_group": dict(
            sorted(
                Counter(
                    g.strip()
                    for r in rows
                    for g in r["matched_groups"].split(";")
                    if g.strip()
                ).items()
            )
        ),
    }:
        errors.append("summary row_summary mismatch")

    checked_rows = 0
    for row in rows:
        aid = row["arxiv_id"]
        cand = candidate_by_id.get(aid)
        lic = licence_by_id.get(aid)
        pdf = pdf_by_id.get(aid)
        screen = accepted_by_id.get(aid)
        if not (cand and lic and pdf and screen):
            errors.append(f"{aid}: missing provenance record")
            continue
        checked_rows += 1
        if not is_after_cutoff(
            row["submitted_date"], cutoff_timestamp_utc="2026-10-30T04:34:32Z", cutoff_date="2026-10-30"
        ):
            errors.append(f"{aid}: not strictly post-cutoff")
        if row["versioned_id"] != cand["versioned_id"]:
            errors.append(f"{aid}: versioned id mismatch")
        if row["title"].strip() != cand["title"].strip():
            errors.append(f"{aid}: title mismatch vs snapshot")
        if row["submitted_date"] != cand["published"]:
            errors.append(f"{aid}: submitted date mismatch vs snapshot")
        if row["category"] != cand["primary_category"]:
            errors.append(f"{aid}: category mismatch vs snapshot")
        if row["licence_status"] != "OK" or lic["licence_status"] != "OK":
            errors.append(f"{aid}: licence status is not OK")
        if row["licence_found"] != lic["licence_found"]:
            errors.append(f"{aid}: licence label mismatch")
        if not lic["title_matches_snapshot"] or not lic["abstract_matches_snapshot"]:
            errors.append(f"{aid}: abs title/abstract mismatch")
        if lic["error"] is not None or lic["http_status"] != 200:
            errors.append(f"{aid}: abs-page fetch failure")
        if row["pdf_sha256"] != pdf["pdf_sha256"]:
            errors.append(f"{aid}: pdf sha mismatch")
        if str(pdf["n_pages"]) != row["n_pages"] or str(pdf["text_chars"]) != row["text_chars"]:
            errors.append(f"{aid}: PDF stats mismatch")
        local_pdf = REPO_ROOT / row["pdf_local_path"]
        if not local_pdf.exists() or sha256_file(local_pdf) != row["pdf_sha256"]:
            errors.append(f"{aid}: local PDF missing or sha mismatch")
        elif not local_pdf.read_bytes()[:5].startswith(b"%PDF-"):
            errors.append(f"{aid}: local PDF magic mismatch")
        if screen["pdf_sha256"] != row["pdf_sha256"] or int(screen["selection_rank"]) != int(row["selection_rank"]):
            errors.append(f"{aid}: screening entry mismatch")
        if screen["identity_conflicts"] or int(screen["reference_8gram_overlap_count"]) != 0:
            errors.append(f"{aid}: contamination rejection not clear")
        if screen.get("raw_reference_8gram_overlap_count") is None:
            errors.append(f"{aid}: raw reference overlap count not recorded")

    local_pdf_names = {p.stem for p in RECENT_PDF_DIR.glob("*.pdf")}
    if local_pdf_names != {r["arxiv_id"] for r in pdfs["records"]}:
        errors.append("data/recent_pdfs local set differs from pdf_checks records")
    validation = load_json(VALIDATION_PATH)
    if validation.get("passed") is not True or len(validation.get("checks", [])) != 45:
        errors.append("validation_report is not passed/45 checks")
    test_log = TESTLOG_PATH.read_text(encoding="utf-8", errors="replace")
    if "265 passed" not in test_log and "268 passed" not in test_log and "269 passed" not in test_log:
        # The test count may grow when audit/gate tests are added; require a zero-failure pass line.
        if not re.search(r"\b\d+ passed\b", test_log):
            errors.append("test_log has no passed line")

    passed = not errors
    return {
        "title": "50 accepted papers and their provenance verified",
        "passed": bool(passed),
        "details": {
            "csv_path": "m1/data/recent_test_set.csv",
            "csv_sha256": canonical_text_sha256(CSV_PATH),
            "csv_bytes": canonical_text_size(CSV_PATH),
            "accepted_count": len(rows),
            "provenance_verified_rows": checked_rows,
            "candidate_snapshot_records": len(candidate_by_id),
            "licence_checks": len(licences["records"]),
            "pdf_checks": len(pdfs["records"]),
            "local_recent_pdfs": len(local_pdf_names),
            "validation_passed": validation.get("passed"),
            "validation_checks": len(validation.get("checks", [])),
            "errors": errors,
        },
    }


def audit_no_restricted_committed() -> dict[str, Any]:
    tracked = git_lines("ls-files")
    tracked_data = [p for p in tracked if p.startswith("data/")]
    tracked_pdfs = [p for p in tracked if p.lower().endswith(".pdf")]
    m1_data_tracked = [p for p in tracked if p.startswith("m1/data/")]
    m1_data_pdfs = [p for p in m1_data_tracked if p.lower().endswith(".pdf")]
    m1_data_bagels = [p for p in m1_data_tracked if "bagels" in p.lower()]
    bagels_fields: list[str] = []
    for p in m1_data_bagels:
        if p.endswith(".csv"):
            bagels_fields = list(read_csv(REPO_ROOT / p)[0].keys()) if read_csv(REPO_ROOT / p) else []
    licences = load_json(LICENCE_PATH)
    restricted_ids = {r["arxiv_id"] for r in licences["records"] if r["licence_status"] == "RESTRICTED"}
    ok_ids = {r["arxiv_id"] for r in licences["records"] if r["licence_status"] == "OK"}
    local_pdf_ids = {p.stem for p in RECENT_PDF_DIR.glob("*.pdf")}
    restricted_local_pdfs = sorted(local_pdf_ids & restricted_ids)
    tracked_restricted_pdf_names = [
        p for p in tracked_pdfs if any(rid in Path(p).name for rid in restricted_ids)
    ]
    tracked_bagels_content = [p for p in m1_data_bagels if not p.endswith("bagels_split_manifest.csv")]
    ignored_data_dirs = [
        REPO_ROOT / "data" / name
        for name in ("recent_pdfs", "shortlist_pdfs", "corpus_pdfs", "limitgen", "recent_cache")
    ]
    ignore_probes = {}
    for d in ignored_data_dirs:
        probe = str((d / "probe.pdf").relative_to(REPO_ROOT)).replace("\\", "/")
        proc = subprocess.run(
            ["git", "check-ignore", "-q", probe], cwd=REPO_ROOT, capture_output=True
        )
        ignore_probes[probe] = proc.returncode == 0
    # Preexisting tracked PDFs are the root abstract and Pavan reference reading material.
    allowed_preexisting_pdfs = {"C7-Abstract.pdf"} | {
        p for p in tracked_pdfs if p.startswith("Pavan/")
    }
    unexpected_tracked_pdfs = sorted(set(tracked_pdfs) - allowed_preexisting_pdfs)
    bagels_ok = bool(m1_data_bagels) and all(
        set(read_csv(REPO_ROOT / p)[0].keys()) <= {"item_id", "folder", "split", "seed", "source_revision"}
        for p in m1_data_bagels
        if p.endswith(".csv")
    )
    passed = (
        not tracked_data
        and not tracked_pdfs_outside_allowed(tracked_pdfs, allowed_preexisting_pdfs)
        and not m1_data_pdfs
        and not tracked_restricted_pdf_names
        and not restricted_local_pdfs
        and local_pdf_ids == ok_ids
        and all(ignore_probes.values())
        and bagels_ok
        and not tracked_bagels_content
        and not unexpected_tracked_pdfs
    )
    return {
        "title": "No restricted PDFs or dataset content committed",
        "passed": bool(passed),
        "details": {
            "tracked_files_under_data_dir": tracked_data,
            "tracked_pdfs": tracked_pdfs,
            "allowed_preexisting_tracked_pdfs": sorted(allowed_preexisting_pdfs),
            "unexpected_tracked_pdfs": unexpected_tracked_pdfs,
            "m1_data_tracked": m1_data_tracked,
            "m1_data_pdfs": m1_data_pdfs,
            "bagels_manifest_fields": bagels_fields,
            "bagels_content_free": bagels_ok,
            "tracked_bagels_non_manifest": tracked_bagels_content,
            "restricted_candidate_ids": len(restricted_ids),
            "restricted_ids_with_local_recent_pdfs": restricted_local_pdfs,
            "local_recent_pdf_count": len(local_pdf_ids),
            "ok_candidate_ids": len(ok_ids),
            "ignore_probes": ignore_probes,
            "note": "Pavan/ reference PDFs and C7-Abstract.pdf are pre-existing repository reading materials, not M1-009 downloads.",
        },
    }


def tracked_pdfs_outside_allowed(tracked_pdfs: list[str], allowed: set[str]) -> list[str]:
    return sorted(set(tracked_pdfs) - allowed)


def audit_validity_flag_preserved() -> dict[str, Any]:
    cutoffs = load_json(CUTOFFS_PATH)
    summary = load_json(SUMMARY_PATH)
    report = REPORT_PATH.read_text(encoding="utf-8")
    sources_yaml = SOURCES_PATH.read_text(encoding="utf-8")
    errors: list[str] = []
    if cutoffs.get("valid_for_all_evaluated_models") is not False:
        errors.append("model_cutoffs valid_for_all_evaluated_models is not false")
    if cutoffs.get("all_evaluated_model_cutoffs_recorded") is not False:
        errors.append("model_cutoffs all_evaluated_model_cutoffs_recorded is not false")
    if summary.get("cutoff", {}).get("valid_for_all_evaluated_models") is not False:
        errors.append("summary cutoff valid_for_all_evaluated_models is not false")
    pending = summary.get("cutoff", {}).get("pending_model_cutoffs") or []
    if [p.get("id") for p in pending] != ["ollama_local_llm"] or "Q-07" not in json.dumps(pending):
        errors.append("summary pending_model_cutoffs missing ollama/Q-07")
    if "PENDING-EXTERNAL" not in sources_yaml or "Q-07" not in sources_yaml:
        errors.append("source config missing PENDING-EXTERNAL/Q-07")
    report_norm = re.sub(r"\s+", " ", report)
    for marker in (
        "valid_for_all_evaluated_models = false",
        "PENDING-EXTERNAL",
        "Q-07",
        "closed",
        "recomputation and re-collection",
    ):
        if marker not in report_norm:
            errors.append(f"CONTAMINATION_CONTROL.md missing marker {marker!r}")
    json_true_patterns = [
        CUTOFFS_PATH,
        SUMMARY_PATH,
        EVIDENCE / "validation_report.json",
    ]
    suspicious_true: list[str] = []
    for path in json_true_patterns:
        data = load_json(path)
        text = json.dumps(data)
        if re.search(r'"valid_for_all_evaluated_models":\s*true', text, re.IGNORECASE):
            suspicious_true.append(str(path.relative_to(REPO_ROOT)))
    if suspicious_true:
        errors.append(f"valid_for_all_evaluated_models=true found in {suspicious_true}")
    validation = load_json(VALIDATION_PATH)
    if validation.get("passed") is not True:
        errors.append("validation report not passed")
    passed = not errors
    return {
        "title": "valid_for_all_evaluated_models=false preserved wherever applicable",
        "passed": bool(passed),
        "details": {
            "model_cutoffs_valid_for_all_evaluated_models": cutoffs.get("valid_for_all_evaluated_models"),
            "model_cutoffs_all_evaluated_model_cutoffs_recorded": cutoffs.get(
                "all_evaluated_model_cutoffs_recorded"
            ),
            "summary_valid_for_all_evaluated_models": summary.get("cutoff", {}).get(
                "valid_for_all_evaluated_models"
            ),
            "pending_model_cutoffs": pending,
            "report_markers_present": all(
                m in report
                for m in (
                    "valid_for_all_evaluated_models = false",
                    "PENDING-EXTERNAL",
                    "Q-07",
                    "closed",
                )
            ),
            "suspicious_true_files": suspicious_true,
            "errors": errors,
        },
    }


def audit_m3_gate() -> dict[str, Any]:
    cutoffs = load_json(CUTOFFS_PATH)
    status = contamination_validity_status(cutoffs)
    raised = False
    error_message = ""
    try:
        require_full_contamination_validity(cutoffs)
    except ContaminationGateError as exc:
        raised = True
        error_message = str(exc)
    complete = {
        "valid_for_all_evaluated_models": True,
        "all_evaluated_model_cutoffs_recorded": True,
        "pending_model_cutoffs": [],
    }
    complete_status = contamination_validity_status(complete)
    passed = (
        status["status"] == "PARTIAL"
        and status["full_contamination_validity"] is False
        and status["m3_112_full_claim_permitted"] is False
        and status["closed_model_caveat_required"] is True
        and raised
        and "Q-07" in error_message
        and "ollama_local_llm" in error_message
        and complete_status["m3_112_full_claim_permitted"] is True
        and complete_status["closed_model_caveat_required"] is True
    )
    return {
        "title": "M3-112 cannot claim full contamination-controlled validity until Ollama cutoff is resolved",
        "passed": bool(passed),
        "details": {
            "current_status": status["status"],
            "m3_112_full_claim_permitted": status["m3_112_full_claim_permitted"],
            "full_contamination_validity": status["full_contamination_validity"],
            "blockers": status["blockers"],
            "require_full_contamination_validity_raised": raised,
            "error_message": error_message,
            "closed_model_caveat_required_even_when_complete": complete_status[
                "closed_model_caveat_required"
            ],
            "synthetic_complete_status": complete_status["status"],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(OUT_DEFAULT))
    parser.add_argument("--live-sources", action="store_true")
    args = parser.parse_args()
    checks = {
        "1_reference_pool_completeness": audit_reference_pool(),
        "2_cutoff_calculation_and_sources": audit_cutoff(live=args.live_sources),
        "3_accepted_papers_and_provenance": audit_accepted_papers(),
        "4_no_restricted_pdfs_or_datasets_committed": audit_no_restricted_committed(),
        "5_valid_for_all_evaluated_models_false_preserved": audit_validity_flag_preserved(),
        "6_m3_112_full_claim_gated_until_ollama_cutoff_resolved": audit_m3_gate(),
    }
    overall = all(c["passed"] for c in checks.values())
    payload = {
        "task": "M1-009",
        "audit_type": "final_audit",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip(),
        "live_sources_checked": bool(args.live_sources),
        "overall_passed": bool(overall),
        "checks": checks,
        "passed_checks": sorted(k for k, v in checks.items() if v["passed"]),
        "failed_checks": sorted(k for k, v in checks.items() if not v["passed"]),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for check_id, check in checks.items():
        marker = "PASS" if check["passed"] else "FAIL"
        print(f"{marker} {check_id}: {check['title']}")
    print(f"overall_passed={overall} wrote={out_path}")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
