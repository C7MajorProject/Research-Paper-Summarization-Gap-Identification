"""M1-001 local audit helper: inventory + isolated rerun of local-only M1 scripts.

Copies are made in a temporary directory; nothing under ``Gnana Prasuna/`` is
modified. Results are written under ``results/M1-001/`` by default.

Usage (repo root):
    python m1/scripts/m1_audit_local.py --results results/M1-001
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = REPO_ROOT / "Gnana Prasuna"

# Scripts that only read/write files already present in Gnana Prasuna/ and can
# be re-executed in an isolated copy.
LOCAL_RERUN = {
    "test.py": "prints greeting; no inputs",
    "src/compare_m1_4_collections.py": "reads M1.4 candidate JSONs; writes overlap CSV",
    "src/screen_m1_4_relevance.py": "keyword screening of broad candidates JSON",
    "src/screen_m1_4_targeted_relevance.py": "keyword screening of targeted candidates JSON",
    "src/create_m1_4_manual_review_shortlist.py": "builds 30-row PENDING shortlist from targeted screening CSV",
    "src/create_m1_4_screening_report.py": "renders screening report from shortlist CSV",
    "src/validate_m1_4_candidates.py": "validates broad candidates JSON metadata",
    "src/classify_pubmed_licenses.py": "sets PubMed licence classification in batch_license_results.csv",
    "src/inspect_pubmed_license_results.py": "prints PubMed rows of batch_license_results.csv",
    "src/inspect_arxivraw_xml.py": "prints local arXiv OAI raw XML files",
    "src/create_license_registry.py": "writes 2-row licence_registry.csv (hard-coded examples)",
    "src/verify_license_registry.py": "prints licence_registry.csv rows",
    "src/verify_complete_license_audit.py": "summarises batch_license_results.csv",
    "src/create_pubmed_compatibility_review.py": "adds compatibility-review columns to batch CSV",
    "src/generate_m1_1_report.py": "renders M1.1 report from batch CSV + hard-coded text",
    "src/generate_pubmed_license_report.py": "renders PubMed licence report from batch CSV",
    "src/update_legacy_arxiv_review.py": "updates legacy arXiv rows in batch CSV",
    "src/update_pubmed_3770628_review.py": "updates PMC3770628 row in batch CSV",
    "src/update_remaining_pubmed_evidence.py": "updates remaining PubMed rows in batch CSV",
    "src/create_bagels_report.py": "renders BAGELS report from hard-coded text (no data inputs)",
    "src/create_limitgen_report.py": "renders LIMITGEN report from hard-coded text (no data inputs)",
    "src/create_m1_3_selection_matrix.py": "renders M1.3 selection matrix from hard-coded text",
}

NOT_RERUN = {
    "reference/scientific_papers.py": "library copy of HF datasets scientific_papers loader (Apache-2.0 header); not an executable audit script",
    "src/analyze_limitgen_annotation_counts.py": "requires huggingface_hub download of yale-nlp/LimitGen files (network/HF); data not stored locally",
    "src/audit_dataset_identifiers.py": "requires datasets streaming of armanc/scientific_papers (network/HF; large remote dataset)",
    "src/audit_m1_3_dataset_licenses.py": "requires Hugging Face Hub API access for BAGELS/LimitGen metadata (network/HF)",
    "src/batch_license_checker.py": "fetches arXiv/PMC OAI-PMH records over network (network)",
    "src/check_arxiv_license.py": "fetches arXiv OAI-PMH record over network and rewrites local XML (network)",
    "src/collect_m1_4_recent_papers.py": "queries arXiv API over network and overwrites candidate JSON/CSV/XML (network)",
    "src/collect_m1_4_targeted_papers.py": "queries arXiv API over network and overwrites candidate JSON/CSV/XML (network)",
    "src/extract_license_sample_ids.py": "requires reference/arxiv-dataset.zip and reference/pubmed-dataset.zip (archives not present in repo)",
    "src/inspect_arxiv.py": "requires datasets streaming of armanc/scientific_papers (network/HF)",
    "src/inspect_arxivraw_license.py": "fetches arXiv OAI-PMH records over network (network)",
    "src/inspect_bagels.py": "requires Hugging Face Hub API access for BAGELS dataset (network/HF)",
    "src/inspect_bagels_records.py": "requires huggingface_hub download of BAGELS files (network/HF)",
    "src/inspect_limitgen.py": "requires Hugging Face Hub API access for yale-nlp/LimitGen (network/HF)",
    "src/inspect_limitgen_ground_truth.py": "requires huggingface_hub download of LimitGen files (network/HF)",
    "src/inspect_limitgen_records.py": "requires huggingface_hub download of LimitGen files (network/HF)",
    "src/inspect_limitgen_single_human_paper.py": "requires huggingface_hub download of LimitGen files (network/HF)",
    "src/inspect_multi_xscience.py": "requires datasets streaming of allenai/multixscience_dense_max (network/HF)",
    "src/inspect_original_arxiv.py": "requires reference/arxiv-dataset.zip (absent) or downloads ~ hundreds of MB from S3 (network/large)",
    "src/inspect_original_pubmed.py": "requires reference/pubmed-dataset.zip (absent; ~880 MB) or S3 download (network/large)",
    "src/inspect_pubmed.py": "requires datasets streaming of armanc/scientific_papers (network/HF)",
    "src/inspect_scitldr.py": "requires datasets streaming of SciTLDR (network/HF)",
    "src/retry_arxiv_test.py": "requires datasets streaming of armanc/scientific_papers (network/HF)",
    "src/validate_bagels_limitations.py": "requires huggingface_hub download of BAGELS files (network/HF)",
    "src/verify_all_datasets.py": "requires datasets streaming of armanc/scientific_papers (network/HF)",
    "src/verify_limitgen_human_paper_mapping.py": "requires huggingface_hub download of LimitGen files (network/HF)",
    "src/verify_long_dataset.py": "requires datasets streaming of armanc/scientific_papers (network/HF)",
}

DATE_RE = re.compile(r"20\d\d-\d\d-\d\d(?:[ T]\d\d:\d\d(?::\d\d)?(?: UTC)?)?")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def snapshot(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): sha256_file(p)
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def build_inventory(out_csv: Path) -> list[dict]:
    rows = []
    for p in sorted(SOURCE_DIR.rglob("*")):
        if not p.is_file():
            continue
        st = p.stat()
        rows.append(
            {
                "path": p.relative_to(REPO_ROOT).as_posix(),
                "size_bytes": st.st_size,
                "sha256": sha256_file(p),
                "suffix": p.suffix.lower(),
            }
        )
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["path", "size_bytes", "sha256", "suffix"])
        writer.writeheader()
        writer.writerows(rows)
    return rows


def normalize_dates(text: str) -> str:
    return DATE_RE.sub("<DATE>", text)


def diff_summary(original: bytes | None, generated: bytes | None, rel: str) -> str:
    if original is None:
        return f"NEW FILE created: {rel} ({len(generated or b'')} bytes)"
    if generated is None:
        return f"FILE DELETED: {rel}"
    if original == generated:
        return f"IDENTICAL: {rel}"
    try:
        o = original.decode("utf-8-sig").splitlines()
        g = generated.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return f"CHANGED (binary): {rel} sha256 {sha256_bytes(original)} -> {sha256_bytes(generated)}"
    if normalize_dates("\n".join(o)) == normalize_dates("\n".join(g)):
        return f"IDENTICAL after normalising dates: {rel}"
    changed = []
    for i in range(max(len(o), len(g))):
        left = o[i] if i < len(o) else "<EOF>"
        right = g[i] if i < len(g) else "<EOF>"
        if left != right:
            changed.append(f"  line {i + 1}: - {left[:160]!r} / + {right[:160]!r}")
        if len(changed) >= 8:
            break
    return (
        f"CHANGED: {rel} (orig {len(o)} lines, rerun {len(g)} lines; "
        f"first differences:\n" + "\n".join(changed) + ")"
    )


def run_script(script_rel: str, log_path: Path, timeout: int = 120) -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m1_audit_") as tmp:
        work = Path(tmp) / "Gnana Prasuna"
        shutil.copytree(SOURCE_DIR, work)
        before = snapshot(work)
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        argv = [sys.executable, str(work / script_rel)]
        cwd = work if script_rel == "test.py" else work
        try:
            proc = subprocess.run(
                argv,
                cwd=str(cwd),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            exit_code = proc.returncode
            stdout, stderr = proc.stdout, proc.stderr
            timed_out = False
        except subprocess.TimeoutExpired as exc:
            exit_code = -9
            stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            stderr = f"TIMEOUT after {timeout}s"
            timed_out = True
        duration = time.perf_counter() - started
        after = snapshot(work)

        diffs: list[str] = []
        for rel in sorted(set(before) | set(after)):
            if before.get(rel) == after.get(rel):
                continue
            orig_path = SOURCE_DIR / rel
            generated_path = work / rel
            diffs.append(
                diff_summary(
                    orig_path.read_bytes() if orig_path.exists() else None,
                    generated_path.read_bytes() if generated_path.exists() else None,
                    rel,
                )
            )

    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_text = [
        f"script: {script_rel}",
        f"ran_at_utc: {datetime.now(timezone.utc).isoformat()}",
        f"argv: python {script_rel}",
        f"exit_code: {exit_code}",
        f"timed_out: {timed_out}",
        f"duration_s: {duration:.3f}",
        "--- stdout ---",
        stdout,
        "--- stderr ---",
        stderr,
        "--- file changes vs original (isolated copy) ---",
        *([d for d in diffs] or ["(no files changed)"]),
    ]
    log_path.write_text("\n".join(log_text) + "\n", encoding="utf-8")
    return {
        "script": script_rel,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_s": round(duration, 3),
        "stdout_first_lines": stdout.strip().splitlines()[:6],
        "stderr_first_lines": stderr.strip().splitlines()[:4],
        "file_diffs": diffs,
        "log": log_path.relative_to(REPO_ROOT).as_posix(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="results/M1-001")
    args = parser.parse_args()
    results = (REPO_ROOT / args.results).resolve()
    results.mkdir(parents=True, exist_ok=True)

    inventory = build_inventory(results / "inventory.csv")
    all_py = sorted(
        p.relative_to(SOURCE_DIR).as_posix() for p in SOURCE_DIR.rglob("*.py") if p.is_file()
    )
    missing_cat = [s for s in all_py if s not in LOCAL_RERUN and s not in NOT_RERUN]
    extra_cat = [s for s in list(LOCAL_RERUN) + list(NOT_RERUN) if s not in all_py]
    if missing_cat or extra_cat:
        print("CATEGORY ERROR", missing_cat, extra_cat)
        return 1

    summary = []
    for script_rel in all_py:
        if script_rel in LOCAL_RERUN:
            log_rel = results / "rerun" / (script_rel.replace("/", "__") + ".log")
            log_path = results / "rerun" / (script_rel.replace("/", "__") + ".log")
            entry = run_script(script_rel, log_path)
            entry["category"] = "RERUN-LOCAL"
            entry["purpose"] = LOCAL_RERUN[script_rel]
            entry["log"] = log_rel.relative_to(REPO_ROOT).as_posix()
            summary.append(entry)
            print(
                f"[RERUN] {script_rel}: exit={entry['exit_code']} "
                f"{entry['duration_s']}s diffs={len(entry['file_diffs'])}"
            )
        else:
            summary.append(
                {
                    "script": script_rel,
                    "category": "NOT-RERUN",
                    "reason": NOT_RERUN[script_rel],
                    "exit_code": None,
                    "duration_s": None,
                }
            )

    out = {
        "task": "M1-001",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_dir": SOURCE_DIR.relative_to(REPO_ROOT).as_posix(),
        "inventory_file_count": len(inventory),
        "script_count": len(all_py),
        "rerun_count": sum(1 for s in summary if s["category"] == "RERUN-LOCAL"),
        "not_rerun_count": sum(1 for s in summary if s["category"] == "NOT-RERUN"),
        "scripts": summary,
    }
    (results / "rerun_summary.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"inventory={len(inventory)} scripts={len(all_py)} "
        f"rerun={out['rerun_count']} not_rerun={out['not_rerun_count']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
