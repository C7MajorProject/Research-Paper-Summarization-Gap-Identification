# M1_EXECUTION_TASKS.md — Research & dataset investigation (closure)

**Evidence caveat:** M1 content is known only via handover §2.2/§3.2. File names below are those listed there; confirm paths in M1-001. M1 is mostly *verification and closure*, not new research.

Common DoD for every task: output file(s) exist at stated paths · commands/logs saved in `results/<ID>/` · `STATUS.md` updated · no edits to files in `Gnana Prasuna/` (copy to `m1/` working dir if modification needed).

Folder for M1 outputs: `m1/` (`m1/reports/`, `m1/data/`, `m1/scripts/`).

---
## M1-001 — Re-audit M1 artifacts and rerun inspection scripts
- **Objective:** Confirm each M1 report is backed by runnable scripts and reproducible outputs.
- **Why:** Handover is second-hand; M1 completion is asserted, not verified.
- **Inspect:** everything in `Gnana Prasuna/` (reports: `M1_1_DATASET_AND_LICENSING_REPORT.md`, `M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md`, `M1_3_DATASET_SELECTION_MATRIX.md`, `M1_3_LICENSE_REVIEW.md`, `M1_4_MANUAL_SCREENING_REPORT.md`, `BAGELS_INSPECTION_REPORT.md`, `LIMITGEN_INSPECTION_REPORT.md`, `PUBMED_LICENSE_AUDIT_REPORT.md`, `M1_1_Dataset_Card.md`, CSV/JSON/XML, scripts).
- **Create:** `m1/reports/M1_AUDIT.md`; `m1/scripts/rerun_all.sh` (copies/runs scripts writing to `results/M1-001/`).
- **Steps:**
  1. List all files with sizes/hashes (`results/M1-001/inventory.csv`).
  2. For each script: identify purpose, inputs (network? HF dataset downloads?), outputs, dependencies; run it in a venv; record success/failure + runtime.
  3. For each report claim containing a number (split sizes, record counts, collection totals), compare to rerun output; list mismatches.
  4. Classify each item using the labels in `docs/EXISTING_IMPLEMENTATION_AUDIT.md`; update that doc's section A with real evidence.
- **Errors:** scripts needing network/large downloads that fail → record, don't fake; mark `NOT-RERUN` with reason.
- **Testing:** n/a (audit); verify inventory covers 100% of files.
- **Deliverables:** `M1_AUDIT.md`, `results/M1-001/*`, updated audit doc.
- **Acceptance:** every report has a row {claim, source script, rerun result, match Y/N/NA}.
- **Depends:** none.

## M1-002 — Consolidate licence registry (machine-readable)
- **Objective:** One CSV/YAML of all datasets and any papers used, with licence, evidence URL, access date, permitted uses, restrictions.
- **Why:** M2-043 (PDF fetch guard) and BL-005 (dataset use) need programmatic licence answers.
- **Inspect:** `M1_3_LICENSE_REVIEW.md`, `PUBMED_LICENSE_AUDIT_REPORT.md`, `M1_1_Dataset_Card.md`, licence evidence files.
- **Create:** `m1/data/licence_registry.yaml`, `src/csmc07/licences.py` (`load_registry()`, `is_use_permitted(dataset, use)`), `tests/unit/test_licences.py`.
- **Schema:** `{id, name, licence_spdx|"UNKNOWN", evidence_url, accessed, commercial_ok, redistribution_ok, derivative_ok, notes}`; paper-level entries `{doi|arxiv_id, licence, pdf_redistribution_ok}`.
- **Steps:** extract from reports (not from memory); where evidence is missing mark `UNKNOWN`; never guess; add test that no dataset used in `config/settings.yaml` evaluation list is `UNKNOWN`.
- **Acceptance:** registry covers arXiv, PubMed, SciTLDR, Multi-XScience, BAGELS, LimitGen; each has an evidence URL or explicit `UNKNOWN` + reason.
- **Depends:** M1-001.

## M1-003 — Close M1.4 article-level licence verification
- **Objective:** For every shortlisted paper, verify licence/reuse status from the publisher/arXiv page.
- **Inspect:** `M1_4_MANUAL_SCREENING_REPORT.md`, shortlist CSV.
- **Create:** `m1/data/shortlist_licence_check.csv` (`arxiv_id|doi, title, licence_found, evidence_url, checked_by, checked_on, status{OK,RESTRICTED,UNKNOWN}`).
- **Steps:** open each arXiv abs page (licence shown on page) or publisher page; record; flag restricted items → they may be *parsed locally* but PDFs not committed/redistributed.
- **Note:** manual task; implementation agent may prepare the sheet and a script that pre-fills arXiv licence text via the arXiv API (`https://export.arxiv.org/api/query?id_list=`) but a human must confirm UNKNOWN items.
- **Acceptance:** zero rows with empty `status`; UNKNOWN rows explicitly listed in M1 closure report.
- **Depends:** M1-001.

## M1-004 — Full-text inspection of shortlist and approval record
- **Objective:** Complete the pending full-text inspection and obtain approval for the final shortlist.
- **Create:** `m1/data/shortlist_final.csv`, `m1/reports/M1_SHORTLIST_APPROVAL.md` (criteria, per-paper decision Y/N with reason, approver name/date placeholder).
- **Steps:** criteria = on-topic, English, has parseable PDF, has limitations/future-work text (check by searching text), licence OK; for each paper download via arXiv PDF URL (only if licence permits local use), run PyMuPDF text extraction to confirm text layer exists (`len(text)>3000`); record `has_limitations_section`, `has_future_work_text`.
- **Human step:** guide/team approval cannot be fabricated; leave `approved_by` blank until the user fills it.
- **Acceptance:** each shortlisted paper has all columns filled; approval section clearly marked PENDING-HUMAN if not yet signed.
- **Depends:** M1-003.

## M1-005 — Freeze seed corpus manifest
- **Objective:** A stable list of PDFs/IDs used for M2 tests and M3 experiments.
- **Create:** `m1/data/corpus_manifest.csv` (`corpus_id, arxiv_id, doi, title, year, topic_tag, licence_status, pdf_local_path?, in_parser_testset, in_gap_dev, in_gap_test, in_synthesis_set`), `m1/scripts/fetch_corpus_pdfs.py` (downloads only `licence_status=OK`, rate-limited 1 req/3 s per arXiv guidance, verifies `%PDF`, stores SHA-256).
- **Rules:** split assignment seeded (42) by `corpus_id` hash; ≥ 15 papers for parser test (M2-011), ≥ 20 for gap eval (BL-011), 3 topics × 5–8 for synthesis (BL-023); papers can serve multiple purposes but gap dev/test sets disjoint.
- **Acceptance:** manifest validates via `tests/unit/test_manifest.py` (no duplicates by arXiv/DOI, splits disjoint, all `OK` rows have SHA-256).
- **Depends:** M1-004.

## M1-006 — Dataset selection decision record for M3
- **Objective:** State which datasets are used for what in M3 and why.
- **Inspect:** `M1_3_DATASET_SELECTION_MATRIX.md`.
- **Create:** `m1/reports/DATASET_DECISIONS.md`: per dataset {use: summarisation-eval | gap-eval | none}, split used, sample size and seed, licence status, preprocessing (remove abstract from input when abstract is the target), known issues.
- **Constraint:** use only datasets with registry status permitting research use; document if SciTLDR/arXiv/PubMed licensing prevents some use.
- **Acceptance:** BL-005 can be implemented from this file alone; licence registry cross-referenced.
- **Depends:** M1-002.

## M1-007 — Gap/limitation evaluation set from BAGELS/LimitGen (conditional)
- **Objective:** Determine if BAGELS/LimitGen can supply labelled limitation/gap items for BL-011/012.
- **Steps:** read inspection reports; check licence; map their label schema to our taxonomy (`limitation`, `future_work`, 5 gap categories) — document mapping lossiness; produce `m1/data/external_limitations_eval.jsonl` of `{text, source_dataset, mapped_label|null}` **only** if licence permits.
- **Acceptance:** either the JSONL + mapping doc, or a written decision "not usable because …".
- **Depends:** M1-002, M1-006. **Type:** optional supplement (mandatory decision, optional data).

## M1-008 — M1 closure report
- **Create:** `m1/reports/M1_CLOSURE.md`: what was verified, mismatches found, open human items (approvals, UNKNOWN licences), artefact index.
- **Acceptance:** lists every M1-R1…R6 requirement (OFFICIAL_REQUIREMENTS §2) with status and evidence link; no claim of "approved" unless a human signature/date is recorded.
- **Depends:** M1-001…007.

---
# ADDENDUM (2026-12-18) — added after receiving the official module plan

Official M1 sub-modules: 1.1 arXiv/PubMed long-summarisation subset · 1.2 SciTLDR, Multi-XScience · 1.3 BAGELS, LimitGen splits · **1.4 recent-paper test set (contamination control)** · **1.5 numeric targets**. Deliverable: protocol and data cards (Review I). Mapping: M1-005/006 → 1.1–1.2 decisions, M1-007 → 1.3, M1-009 → 1.4, M1-010 → 1.5, M1-011 → data cards.

## M1-009 — Contamination-controlled recent-paper test set (official 1.4)
- **Obj:** A test set of papers published **after the pre-training cut-offs of every evaluated model** (T5, BART, PEGASUS, LED, LongT5, the local LLM), so scores are not inflated by memorisation.
- **Inspect:** existing arXiv collection scripts/CSVs and M1_4 shortlist in `Gnana Prasuna/` (reuse them).
- **Create:** `m1/data/recent_test_set.csv` (`arxiv_id, doi, title, submitted_date, category, licence_status, pdf_sha256, has_abstract, n_pages`), `m1/reports/CONTAMINATION_CONTROL.md`.
- **Steps:** (1) list each model's pre-training data cut-off from its model card/paper (⚠ record source URL; for the Ollama LLM use its card's stated cut-off); (2) set `cutoff_date = max(all cut-offs) + safety margin (state it)`; (3) select papers with arXiv submission date > cutoff (use the collected CSV; extend via arXiv API if short), English, cs.CL/cs.LG-type topics, with text layer and a clear abstract; (4) licence-check via M1-002/003; (5) n ≥ 30 (target 50; align with M3-112 needs); (6) record that the same papers must **never** appear in train/val of any fine-tuning set; add overlap test against M3 data (title/arXiv-id match + 8-gram).
- **Accept:** CSV + report; automated test asserts min(submitted_date) > cutoff_date and zero overlap with training IDs; explicit statement: contamination cannot be fully excluded for closed-corpus models.
- **Depends:** M1-005.

## M1-010 — Numeric targets and split design (official 1.5)
- **Obj:** Fix, **before experiments**, the sample sizes, splits and numeric targets (pre-registration).
- **Create:** `m1/reports/PROTOCOL.md` + `config/m3/targets.yaml`.
- **Content:** per dataset: subset definition, train/val/test sizes, seed, selection rule; justification (compute budget, CI width: for test n=500 give expected bootstrap CI half-width reasoning computed from a pilot run — do not assume); evaluation metrics list; "numeric targets" = **proposed** thresholds the team wants to demonstrate (e.g., "fine-tuned model beats pretrained and lead-k on ROUGE-L with 95% CI not overlapping zero difference"), framed as hypotheses, not outcomes; number of seeds; compute budget (GPU-hours).
- **Human step:** team/guide approval (Q-09). Leave approval fields blank.
- **Accept:** file frozen and tagged `protocol-m1-v1` before any M3 training; M3-102/104 read sizes from `targets.yaml`.
- **Depends:** M1-006.

## M1-011 — Data cards for all datasets used
- **Create:** `m1/data_cards/{arxiv_pubmed_subset,scitldr,multixscience,bagels,limitgen,recent_test}.md` following HF dataset-card sections (summary, structure, fields, splits actually used with counts, licence+evidence, collection/annotation notes, known biases, preprocessing we applied, version/hash).
- **Accept:** each card's numbers produced by a script (`m1/scripts/make_data_cards.py`) not typed by hand.
- **Depends:** M1-006, M1-009, M1-010.


---
# ADDENDUM 2 (2026-12-18) — future-module readiness
- **M1-007 is MANDATORY** (official 1.3 "BAGELS, LimitGen splits"; M5/M6/M8 depend on it). Deliver loaders `src/csmc07/data/{bagels,limitgen}.py` + split manifests + data cards even if only inspected in M1; if licence/data access blocks, deliver a documented `PENDING-EXTERNAL` with the exact blocker.
- **Splits and prep scripts must be releasable (M10):** store split **ids** and the deterministic build script; don't depend on local state; record dataset versions/hashes.
- **Data cards must be script-generated** (M1-011) so M10 can regenerate them.
- M0-002's operational gap definition and M1-007's label mapping are written to be reused by M5/M6/M8 (keep them in `m0/` and `m1/` as stable paths; do not rename later).
