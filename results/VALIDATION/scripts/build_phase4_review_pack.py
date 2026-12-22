"""Build the Phase 4 manual review pack for a small representative real-paper collection.

Strict separation:
  * machine_metrics   - numbers produced by validator scripts (PyMuPDF, GROBID if available)
  * extraction_excerpts - raw extracted content to inspect against the PDF
  * human_review      - ALL blank; owner/guide/reviewer must fill in writing. Not signed by the agent.

No M3 summaries or M3 gap analyses exist (M3 is unimplemented), so those human-review
fields are marked NOT_AVAILABLE and must not be scored.

Outputs under results/VALIDATION/phase4/:
  manual_review_sheet.csv
  review_pack.json
  README.md
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P2 = ROOT / "results" / "VALIDATION" / "phase2"
P4 = ROOT / "results" / "VALIDATION" / "phase4"

# 4 reference PDFs + 6 representative corpus PDFs spanning lengths / top accuracy and failure cases
SELECTED = [
    ("reference", "Attention Is All You Need (Transformers).pdf"),
    ("reference", "BART Denoising Sequence-to-Sequence Pre-training.pdf"),
    ("reference", "PEGASUS Pre-training with Extracted Gap-sentences for Abstractive Summarization.pdf"),
    ("reference", "SciBERT A Pretrained Language Model for Scientific Text.pdf"),
    ("corpus", "2601.04377.pdf"),
    ("corpus", "2602.08709.pdf"),
    ("corpus", "2603.23849.pdf"),
    ("corpus", "2604.03583.pdf"),
    ("corpus", "2608.10047.pdf"),
    ("corpus", "2609.22248.pdf"),
]

HUMAN_COLS = [
    "reviewer_name", "reviewer_role", "review_date",
    "text_extraction_matches_pdf", "title_correct", "authors_correct", "abstract_correct",
    "section_boundaries_correct", "section_headings_correct", "references_correct",
    "citation_links_correct", "summary_faithful", "summary_findings_correct",
    "gap_statements_supported_by_evidence", "review_notes", "reviewer_signature",
]


def _load(name: str):
    p = P2 / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> int:
    P4.mkdir(parents=True, exist_ok=True)
    pym = _load("realpdf_pymupdf.json") or {}
    gro = _load("realpdf_grobid.json") or {}
    pym_by = {r["file"]: r for r in pym.get("per_paper", [])}
    gro_by = {r["file"]: r for r in gro.get("per_paper", []) if isinstance(r, dict)}
    pmr = _load("papermage_raw_pdfplumber.json") or {}
    pmr_by = {r["file"]: r for r in pmr.get("per_paper", [])} if pmr else {}

    pack = {
        "schema": "phase4-manual-review-pack-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "Owner/guide manual review of a small representative real-paper collection (M2 extraction + M3 readiness).",
        "rules": [
            "Machine metrics and human judgements are kept in separate fields.",
            "All human_review fields are intentionally blank; the agent has not reviewed, approved or signed anything.",
            "M3 summaries, model comparison, gap identification, and M3 evaluation were NOT implemented/run; fields for them are N/A.",
            "Do not redistribube PDFs whose licence forbids redistribution; review locally.",
        ],
        "ground_truth_caveat": (
            "M2-011 human-verified parser gold does not exist. Provisional PDF-outline headings are "
            "validator-built (human_verified=false) and are not a substitute for human review."
        ),
        "m3_status": "NOT IMPLEMENTED / PENDING - no summaries, gaps, or M3 scores generated",
        "papers": [],
    }
    csv_rows = []
    for group, name in SELECTED:
        pdf_path = (ROOT / "Pavan" / name) if group == "reference" else (ROOT / "data" / "corpus_pdfs" / name)
        p = pym_by.get(name, {})
        g = gro_by.get(name, {})
        pm = pmr_by.get(name, {})
        sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest() if pdf_path.exists() else None
        machine = {
            "pdf_exists": pdf_path.exists(),
            "pdf_path": str(pdf_path.relative_to(ROOT)).replace("\\", "/") if pdf_path.exists() else None,
            "pdf_sha256": sha,
            "pages": p.get("page_count"),
            "pymupdf": {
                "status": p.get("status"), "duration_ms": p.get("duration_ms"),
                "title": p.get("title"), "n_authors": p.get("n_authors"),
                "abstract_chars": p.get("abstract_chars"),
                "n_sections": p.get("n_sections"), "n_paragraphs": p.get("n_paragraphs"),
                "n_references": p.get("n_references"),
                "n_citation_markers": p.get("n_citation_markers"),
                "n_citation_markers_non_b_id": p.get("n_citation_markers_non_b_id"),
                "coords_coverage": p.get("coords_coverage"),
                "heading_precision_provisional": ((p.get("section_metrics_provisional") or {}).get("levels_1_2") or {}).get("heading_precision"),
                "heading_recall_provisional": ((p.get("section_metrics_provisional") or {}).get("levels_1_2") or {}).get("heading_recall"),
                "section_split_accuracy_provisional": ((p.get("section_metrics_provisional") or {}).get("levels_1_2") or {}).get("section_split_accuracy"),
            },
            "grobid": None,
            "papermage": {
                "status": "NOT RUN - no adapter; CoreRecipe import blocked",
                "raw_probe_status": pm.get("status") if pm else "not_probed",
            } if True else None,
        }
        if g:
            machine["grobid"] = {
                "status": g.get("status"), "duration_ms": g.get("duration_ms"),
                "title": g.get("title"), "n_authors": g.get("n_authors"),
                "abstract_chars": g.get("abstract_chars"),
                "n_sections": g.get("n_sections"), "n_paragraphs": g.get("n_paragraphs"),
                "n_references": g.get("n_references"),
                "n_citation_markers": g.get("n_citation_markers"),
                "n_citation_markers_non_b_id": g.get("n_citation_markers_non_b_id"),
                "coords_coverage": g.get("coords_coverage"),
                "citation_context_resolution_rate": g.get("citation_context_resolution_rate"),
                "heading_precision_provisional": ((g.get("section_metrics_provisional") or {}).get("levels_1_2") or {}).get("heading_precision"),
                "heading_recall_provisional": ((g.get("section_metrics_provisional") or {}).get("levels_1_2") or {}).get("heading_recall"),
                "section_split_accuracy_provisional": ((g.get("section_metrics_provisional") or {}).get("levels_1_2") or {}).get("section_split_accuracy"),
            }
        excerpts = {
            "pymupdf_headings_first_25": (p.get("headings") or [])[:25],
            "pymupdf_toc_provisional_gold": ((_load("provisional_heading_gold.json") or {}).get("papers", {}).get(name, {}) or {}).get("toc_levels_1_2"),
            "grobid_headings_first_25": (g.get("headings") or [])[:25] if g else None,
            "note": "Full parser outputs: phase2/realpdf_pymupdf.json and phase2/grobid_outputs/parsed/*.json. "
                    "Open the PDF beside this sheet to compare text, headings, references and citation links manually.",
        }
        human = {c: "" for c in HUMAN_COLS}
        human["summary_faithful"] = "N/A - no summary produced (M3 not implemented)"
        human["summary_findings_correct"] = "N/A - no summary produced (M3 not implemented)"
        human["gap_statements_supported_by_evidence"] = "N/A - no M3 gap analysis produced"
        pack["papers"].append({
            "paper_key": name, "group": group,
            "machine_metrics": machine,
            "extraction_excerpts_for_manual_check": excerpts,
            "human_review": human,
        })
        row = {"paper_key": name, "group": group, "pdf_path": machine["pdf_path"],
               "pages": machine["pages"], "pdf_sha256": sha}
        for k, v in machine["pymupdf"].items():
            row[f"machine_pymupdf_{k}"] = v
        if machine["grobid"]:
            for k, v in machine["grobid"].items():
                row[f"machine_grobid_{k}"] = v
        for c in HUMAN_COLS:
            row[c] = human[c]
        csv_rows.append(row)

    (P4 / "review_pack.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    fieldnames = list(csv_rows[0].keys())
    with (P4 / "manual_review_sheet.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(csv_rows)

    readme = f"""# Phase 4 — Manual Review Pack (owner/guide)

Created: {pack['created_at_utc']}

This pack lets the owner/guide manually inspect a small representative collection of **10 real papers**
(4 reference PDFs + 6 corpus PDFs) against the machine extractions.

## Files
- `manual_review_sheet.csv` — one row per paper; `machine_*` columns are pre-filled by validator scripts;
  all `human_review` columns are **blank** for the reviewer.
- `review_pack.json` — machine metrics + extraction excerpts + blank human fields for each paper.

## What the reviewer should do
1. Open the PDF listed in `pdf_path` and compare it to the extraction excerpts / full parser outputs
   (`phase2/realpdf_pymupdf.json`, `phase2/grobid_outputs/parsed/*.json` when present).
2. Fill every `human_review` column in writing. Suggested values: `Yes` / `No` / `Partial`, plus notes.
3. Sign and date the sheet (name, role, date, signature). The agent cannot sign on your behalf.
4. Do **not** treat `provisional PDF-outline` metrics as human gold: M2-011 human-verified gold is absent.

## What is NOT available
- **M3 summaries / model comparison / gap identification / M3 metrics:** M3 is not implemented.
  `summary_faithful`, `summary_findings_correct`, and `gap_statements_supported_by_evidence` are
  marked `N/A` and must not be scored as pass/fail.
- **Papermage comparison (M2-031):** not runnable (no adapter; `CoreRecipe` import fails due to missing
  `smashed`/conflicting predictors extra).
- **Semantic Scholar links:** retrieval module absent; live search HTTP 429 without API key.

## Sign-off (blank — completed only by human)
- Reviewer name: ______________________  Role: ______________________
- Date: ______________________  Signature: ______________________
- Overall decision (Accept / Revise / Reject): ______________________
- Comments: ________________________________________________________
"""
    (P4 / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps({"papers": len(pack["papers"]), "csv_rows": len(csv_rows),
                      "human_fields_blank_except_na": all(
                          v == "" or str(v).startswith("N/A")
                          for p in pack["papers"] for v in p["human_review"].values())}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
