# Phase 4 — Manual Review Pack (owner/guide)

Created: 2026-12-20T15:47:01.785951+00:00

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
