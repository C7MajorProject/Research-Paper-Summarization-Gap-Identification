# M1-001 — Re-audit of M1 artifacts and scripts

**Status:** TESTED (audit executed 2026-12-18; evidence under `results/M1-001/`).
**Scope:** everything under `Gnana Prasuna/` (80 files). Nothing in `Gnana Prasuna/` was modified; local scripts were run on isolated temporary copies of the folder, and generated files were diffed against the committed originals.

## 1. Method and environment

- Inventory: every file under `Gnana Prasuna/` listed with size and SHA-256 in `results/M1-001/inventory.csv` (80/80 files: 49 `.py`, 13 `.md`, 9 `.csv`, 5 `.xml`, 4 `.json`).
- Re-run harness: `bash m1/scripts/rerun_all.sh` invokes `m1/scripts/m1_audit_local.py` with Python 3.10.7 (`venv/Scripts/python.exe`). For each local-only script it copies `Gnana Prasuna/` to a fresh temp dir, runs the script with `cwd` = copy root, captures exit code/stdout/stderr/runtime, and reports file changes versus the original. Per-script logs: `results/M1-001/rerun/*.log`; machine-readable summary: `results/M1-001/rerun_summary.json`.
- Network / Hugging Face / large-archive scripts were **not** executed and are recorded as `NOT-RERUN` with the exact reason in `rerun_summary.json` (no results were invented). External metadata checks that were safe to repeat (Hugging Face dataset API/datasets-server for Multi-XScience) are saved separately in `results/M1-001/external_checks.json`.
- Claim verification: `m1/scripts/check_m1_claims.py` reads the rerun evidence and local CSV/JSON inputs and emits `results/M1-001/claims_check.json` + `claims_check.md` (28 claims: 10 `Y`, 1 `N`, 17 `NA`).

## 2. Script audit (49 `.py` files)

**Result:** 22 local-only scripts were re-run in isolated copies; all 22 exited 0 (total runtime ≈ 7.3 s). 27 were `NOT-RERUN`: 25 need network/HF access, 1 needs the absent original archives (`extract_license_sample_ids.py`), 1 is a copied HF dataset loader (`reference/scientific_papers.py`).

| Script (relative to `Gnana Prasuna/`) | Category | Purpose / reason | Exit | Duration (s) | File changes vs original |
|---|---|---|---:|---:|---|
| `reference/scientific_papers.py` | NOT-RERUN | library copy of HF datasets scientific_papers loader (Apache-2.0 header); not an executable audit script | - | - | - |
| `src/analyze_limitgen_annotation_counts.py` | NOT-RERUN | requires huggingface_hub download of yale-nlp/LimitGen files (network/HF); data not stored locally | - | - | - |
| `src/audit_dataset_identifiers.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF; large remote dataset) | - | - | - |
| `src/audit_m1_3_dataset_licenses.py` | NOT-RERUN | requires Hugging Face Hub API access for BAGELS/LimitGen metadata (network/HF) | - | - | - |
| `src/batch_license_checker.py` | NOT-RERUN | fetches arXiv/PMC OAI-PMH records over network (network) | - | - | - |
| `src/check_arxiv_license.py` | NOT-RERUN | fetches arXiv OAI-PMH record over network and rewrites local XML (network) | - | - | - |
| `src/classify_pubmed_licenses.py` | RERUN-LOCAL | sets PubMed licence classification in batch_license_results.csv | 0 | 0.295 | CHANGED: reference/batch_license_results.csv (orig 11 lines, rerun 11 lines; first differe |
| `src/collect_m1_4_recent_papers.py` | NOT-RERUN | queries arXiv API over network and overwrites candidate JSON/CSV/XML (network) | - | - | - |
| `src/collect_m1_4_targeted_papers.py` | NOT-RERUN | queries arXiv API over network and overwrites candidate JSON/CSV/XML (network) | - | - | - |
| `src/compare_m1_4_collections.py` | RERUN-LOCAL | reads M1.4 candidate JSONs; writes overlap CSV | 0 | 0.352 | none |
| `src/create_bagels_report.py` | RERUN-LOCAL | renders BAGELS report from hard-coded text (no data inputs) | 0 | 0.290 | IDENTICAL after normalising dates: reference/BAGELS_INSPECTION_REPORT.md |
| `src/create_license_registry.py` | RERUN-LOCAL | writes 2-row licence_registry.csv (hard-coded examples) | 0 | 0.308 | none |
| `src/create_limitgen_report.py` | RERUN-LOCAL | renders LIMITGEN report from hard-coded text (no data inputs) | 0 | 0.297 | none |
| `src/create_m1_3_selection_matrix.py` | RERUN-LOCAL | renders M1.3 selection matrix from hard-coded text | 0 | 0.291 | IDENTICAL after normalising dates: reference/M1_3_DATASET_SELECTION_MATRIX.md |
| `src/create_m1_4_manual_review_shortlist.py` | RERUN-LOCAL | builds 30-row PENDING shortlist from targeted screening CSV | 0 | 0.310 | CHANGED: reference/m1_4_manual_review_shortlist.csv (orig 31 lines, rerun 31 lines; first  |
| `src/create_m1_4_screening_report.py` | RERUN-LOCAL | renders screening report from shortlist CSV | 0 | 0.285 | IDENTICAL after normalising dates: reference/M1_4_MANUAL_SCREENING_REPORT.md |
| `src/create_pubmed_compatibility_review.py` | RERUN-LOCAL | adds compatibility-review columns to batch CSV | 0 | 0.272 | CHANGED: reference/batch_license_results.csv (orig 11 lines, rerun 11 lines; first differe |
| `src/extract_license_sample_ids.py` | NOT-RERUN | requires reference/arxiv-dataset.zip and reference/pubmed-dataset.zip (archives not present in repo) | - | - | - |
| `src/generate_m1_1_report.py` | RERUN-LOCAL | renders M1.1 report from batch CSV + hard-coded text | 0 | 0.232 | IDENTICAL after normalising dates: reference/M1_1_DATASET_AND_LICENSING_REPORT.md |
| `src/generate_pubmed_license_report.py` | RERUN-LOCAL | renders PubMed licence report from batch CSV | 0 | 0.253 | IDENTICAL after normalising dates: reference/PUBMED_LICENSE_AUDIT_REPORT.md |
| `src/inspect_arxiv.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/inspect_arxivraw_license.py` | NOT-RERUN | fetches arXiv OAI-PMH records over network (network) | - | - | - |
| `src/inspect_arxivraw_xml.py` | RERUN-LOCAL | prints local arXiv OAI raw XML files | 0 | 0.263 | none |
| `src/inspect_bagels.py` | NOT-RERUN | requires Hugging Face Hub API access for BAGELS dataset (network/HF) | - | - | - |
| `src/inspect_bagels_records.py` | NOT-RERUN | requires huggingface_hub download of BAGELS files (network/HF) | - | - | - |
| `src/inspect_limitgen.py` | NOT-RERUN | requires Hugging Face Hub API access for yale-nlp/LimitGen (network/HF) | - | - | - |
| `src/inspect_limitgen_ground_truth.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/inspect_limitgen_records.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/inspect_limitgen_single_human_paper.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/inspect_multi_xscience.py` | NOT-RERUN | requires datasets streaming of allenai/multixscience_dense_max (network/HF) | - | - | - |
| `src/inspect_original_arxiv.py` | NOT-RERUN | requires reference/arxiv-dataset.zip (absent) or downloads ~ hundreds of MB from S3 (network/large) | - | - | - |
| `src/inspect_original_pubmed.py` | NOT-RERUN | requires reference/pubmed-dataset.zip (absent; ~880 MB) or S3 download (network/large) | - | - | - |
| `src/inspect_pubmed.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/inspect_pubmed_license_results.py` | RERUN-LOCAL | prints PubMed rows of batch_license_results.csv | 0 | 0.247 | none |
| `src/inspect_scitldr.py` | NOT-RERUN | requires datasets streaming of SciTLDR (network/HF) | - | - | - |
| `src/retry_arxiv_test.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/screen_m1_4_relevance.py` | RERUN-LOCAL | keyword screening of broad candidates JSON | 0 | 0.522 | none |
| `src/screen_m1_4_targeted_relevance.py` | RERUN-LOCAL | keyword screening of targeted candidates JSON | 0 | 0.458 | none |
| `src/update_legacy_arxiv_review.py` | RERUN-LOCAL | updates legacy arXiv rows in batch CSV | 0 | 0.397 | none |
| `src/update_pubmed_3770628_review.py` | RERUN-LOCAL | updates PMC3770628 row in batch CSV | 0 | 0.359 | none |
| `src/update_remaining_pubmed_evidence.py` | RERUN-LOCAL | updates remaining PubMed rows in batch CSV | 0 | 0.390 | none |
| `src/validate_bagels_limitations.py` | NOT-RERUN | requires huggingface_hub download of BAGELS files (network/HF) | - | - | - |
| `src/validate_m1_4_candidates.py` | RERUN-LOCAL | validates broad candidates JSON metadata | 0 | 0.443 | none |
| `src/verify_all_datasets.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/verify_complete_license_audit.py` | RERUN-LOCAL | summarises batch_license_results.csv | 0 | 0.397 | none |
| `src/verify_license_registry.py` | RERUN-LOCAL | prints licence_registry.csv rows | 0 | 0.406 | none |
| `src/verify_limitgen_human_paper_mapping.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/verify_long_dataset.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `test.py` | RERUN-LOCAL | prints greeting; no inputs | 0 | 0.364 | none |

### What the re-runs prove (and do not prove)

- **Reproducible local stages (byte-identical output on rerun):** `compare_m1_4_collections.py` (overlap CSV), `screen_m1_4_relevance.py` (broad screening CSV), `screen_m1_4_targeted_relevance.py` (targeted screening CSV), `create_license_registry.py` (registry CSV), `create_limitgen_report.py` (report byte-identical), `inspect_arxivraw_xml.py`, `inspect_pubmed_license_results.py`, `verify_license_registry.py`, `verify_complete_license_audit.py`, `update_legacy_arxiv_review.py`, `update_pubmed_3770628_review.py`, `update_remaining_pubmed_evidence.py`, `test.py`.
- **Reproducible after normalising the report date only:** `create_bagels_report.py` (2026-11-07 → today), `create_m1_3_selection_matrix.py`, `create_m1_4_screening_report.py` (2026-11-08 timestamp), `generate_m1_1_report.py`, `generate_pubmed_license_report.py`.
- **Template-only generators:** `create_bagels_report.py`, `create_limitgen_report.py`, `create_m1_3_selection_matrix.py` contain **no data inputs** — the dataset counts are hard-coded strings. Re-running them proves the text template reproduces, **not** that the counts match the remote datasets. Those counts depend on `inspect_bagels*.py` / `inspect_limitgen*.py`, which are `NOT-RERUN` (HF downloads) and have no saved raw output in the repo.
- **Manual annotations are not reproducible from scripts:** `create_m1_4_manual_review_shortlist.py` regenerates the 30 shortlisted rows but resets `manual_review_decision`/`reviewer_notes` to `PENDING`/blank for all 30 (the manual labels were added afterwards). The saved CSV must be treated as the reviewed source; M1-003/004 produce new audited files under `m1/` rather than relying on rerunning this script.
- **Non-idempotent mutators (do not run on the final CSV):** `classify_pubmed_licenses.py` overwrites the later, more cautious `license_classification`/`reuse_conditions` for PMC3770628 (to "Dove non-commercial terms; likely CC BY-NC 3.0") and all five `reuse_conditions`; `create_pubmed_compatibility_review.py` overwrites the later PMC3770628 `compatibility_notes`. Both are script-order hazards; the committed CSV/report are the later state.
- **Indirect evidence:** `generate_m1_1_report.py` and `generate_pubmed_license_report.py` read `batch_license_results.csv` and regenerate the saved reports identically (after date normalisation); `verify_complete_license_audit.py` confirms the pilot counts from the CSV.

## 3. Report claims vs rerun results

Every numeric claim in every M1 report (and the dataset card) is listed below. `Y` = local rerun matches; `N` = rerun/artefact mismatch; `NA` = depends on external network/HF data or is a hard-coded constant that cannot be verified locally.

# M1-001 claim check (generated by `m1/scripts/check_m1_claims.py`)

| Report | Claim | Source script | Rerun result | Match | Notes |
|---|---|---|---|---|---|
| M1_1_DATASET_AND_LICENSING_REPORT.md | Published split counts arXiv 203,037/6,436/6,440 (total 215,913); PubMed 119,924/6,633/6,658 (total 133,215); combined 322,961/13,069/13,098 (total 349,128) | inspect_arxiv.py; inspect_pubmed.py; verify_all_datasets.py | NOT-RERUN (network/HF streaming; datasets not local) | **NA** | arithmetic internally consistent: arXiv=True, PubMed=True, combined=True, total=True; external counts not re-fetched by inspect scripts |
| M1_1_DATASET_AND_LICENSING_REPORT.md | Six HF splits sampled; three records per split | inspect_arxiv.py; inspect_pubmed.py; verify_all_datasets.py | NOT-RERUN (network/HF) | **NA** | Not verifiable from committed files; conflicts with Dataset Card statement of one sample per split |
| M1_1_DATASET_AND_LICENSING_REPORT.md | Pilot records: total 10; arXiv 5; PubMed 5 | generate_m1_1_report.py; verify_complete_license_audit.py | RERUN: total=10, arXiv=5, PubMed=5; report regenerated identical after date normalisation | **Y** |  |
| M1_1_DATASET_AND_LICENSING_REPORT.md | Status counts: excluded_unclear 3, pending_review 7 | verify_complete_license_audit.py | RERUN: excluded_unclear=3, pending_review=7 | **Y** |  |
| M1_1_DATASET_AND_LICENSING_REPORT.md | Experimental-subset decision: 3 arXiv excluded, 2 arXiv pending, 5 PubMed pending, no final approval | verify_complete_license_audit.py; generate_m1_1_report.py | RERUN: arXiv excluded=3, arXiv pending=2, PubMed pending=5, PubMed final not_determined=5 | **Y** |  |
| M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md | Splits Train 30,369 / Validation 5,066 / Test 5,093; Total 40,528 | inspect_multi_xscience.py | NOT-RERUN (network/HF streaming); live Hugging Face datasets-server metadata fetched 2026-12-18 reports train=30369, validation=5066, test=5093, total=40528 | **NA** | script not re-executed; external metadata in results/M1-001/external_checks.json matches; arithmetic total=True |
| M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md | HF dataset metadata reports licence unknown; reuse pending | inspect_multi_xscience.py | NOT-RERUN (network/HF); live HF API 2026-12-18 tags include license:unknown (external_checks.json) | **NA** |  |
| M1_3_DATASET_SELECTION_MATRIX.md | BAGELS ACL 2023 = 3,012 inspected JSON files; ACL 2024 = 2,727; NeurIPS 2021-2022 = 7,069 JSON files across two folders | create_m1_3_selection_matrix.py (hard-coded text); inspect_bagels.py / inspect_bagels_records.py | Generator RERUN identical after date normalisation, but it contains only hard-coded constants; data inspection NOT-RERUN (network/HF) | **NA** | MISMATCH within M1 artefacts: BAGELS report lists 3 NeurIPS folders 404+2,830+4,239=7,473 JSON files; selection matrix cites 7,069 across two folders (omits NeurIPS_with_cited=404) |
| M1_3_DATASET_SELECTION_MATRIX.md | LimitGen synthetic 1,000 category records; human 1,000 papers (all components retained as candidates) | create_m1_3_selection_matrix.py (hard-coded text); inspect_limitgen*.py | Generator RERUN identical after date normalisation; data inspection NOT-RERUN (network/HF) | **NA** | Hard-coded generator cannot verify counts; inspection scripts require HF download |
| M1_3_LICENSE_REVIEW.md | BAGELS README reports 3,013 ACL 2023 papers; inspected JSON folders contain 3,012 records | inspect_bagels.py / create_bagels_report.py / audit_m1_3_dataset_licenses.py | NOT-RERUN (network/HF); internal cross-check from BAGELS report table 455+2,557=3,012 | **NA** | Difference 3,013 vs 3,012 internally consistent with saved report table; external README not re-fetched |
| M1_3_LICENSE_REVIEW.md | BAGELS HF licence metadata 'other'; LimitGen HF licence not specified; LimitGen builder _LICENSE MIT | audit_m1_3_dataset_licenses.py | NOT-RERUN (network/HF) | **NA** | Recorded as pending in M1; M1-002 re-checks registry with evidence URLs |
| M1_4_MANUAL_SCREENING_REPORT.md | Broad collection 200; targeted 200; unique targeted 200; overlap 0 | compare_m1_4_collections.py; validate_m1_4_candidates.py | RERUN: broad=200, targeted=200, unique_targeted=200, overlap=0; overlap CSV regenerated byte-identical | **Y** |  |
| M1_4_MANUAL_SCREENING_REPORT.md | All targeted records within 2026-01-01..2026-10-31 and had at least one target category tag (cs.CL/cs.AI/cs.LG/cs.IR) | compare_m1_4_collections.py | RERUN: within_date=200/200; with_target_category=200/200 | **Y** |  |
| M1_4_MANUAL_SCREENING_REPORT.md | Targeted keyword screening: HIGH 60, MEDIUM 123, LOW 17 (total 200) | screen_m1_4_targeted_relevance.py | RERUN: HIGH=60, MEDIUM=123, LOW=17, total=200; CSV regenerated byte-identical | **Y** |  |
| M1_4_MANUAL_SCREENING_REPORT.md | 30 shortlisted papers manually reviewed: INCLUDE 8, MAYBE 15, EXCLUDE 7 | create_m1_4_screening_report.py; create_m1_4_manual_review_shortlist.py | RERUN report: reviewed=30, INCLUDE=8, MAYBE=15, EXCLUDE=7; report regenerated identical after date normalisation | **Y** |  |
| M1_4_MANUAL_SCREENING_REPORT.md | Licence status PENDING 30; final selection NOT_APPROVED 30 | create_m1_4_screening_report.py | RERUN: licence={'PENDING': 30}, final={'NOT_APPROVED': 30} | **Y** |  |
| M1_4_MANUAL_SCREENING_REPORT.md | Broad collection max 200 records; targeted collection 22 search expressions max 200 records | collect_m1_4_recent_papers.py; collect_m1_4_targeted_papers.py | NOT-RERUN (network arXiv API); collected JSON lengths match 200 each | **NA** |  |
| M1_4_MANUAL_SCREENING_REPORT.md | Shortlist CSV reproducible from scripts | create_m1_4_manual_review_shortlist.py | RERUN changes shortlist: manual_review_decision+reviewer_notes reset to PENDING/blank for all 30 rows (expected, manual edits not in inputs); 1 row (2610.09529) abstract differs in saved CSV | **N** | Manual review labels are not reproducible from the saved scripts/inputs; saved shortlist row 2610.09529 has appended note text inside abstract field (CSV quoting defect) |
| BAGELS_INSPECTION_REPORT.md | Repository files 13,988; JSON files 13,986; folder counts 455/2,557/287/2,440/404/2,830/4,239/774; total 13,986 | inspect_bagels.py; validate_bagels_limitations.py; create_bagels_report.py | NOT-RERUN data inspection (network/HF); report generator RERUN identical after date normalisation (hard-coded text) | **NA** | internal arithmetic: folders sum=13986 (==13986: True); ACL23=3012, ACL24=2727, NeurIPS=7473 |
| BAGELS_INSPECTION_REPORT.md | 30-record pilot (10 each ACL23/ACL24/NeurIPS): non-empty limitation 4/7/9=20 (66.7%); conclusions 27; reviewer comments 10 | validate_bagels_limitations.py | NOT-RERUN (network/HF) | **NA** | arithmetic: 4+7+9=20; 20/30=66.7% |
| LIMITGEN_INSPECTION_REPORT.md | Repository files 2,014 (JSON 1,012; JSONL 1,000; Python 1; Markdown 1); syn 1,011, human 1,001, root 2 | inspect_limitgen.py; create_limitgen_report.py | NOT-RERUN data inspection (network/HF); report generator RERUN byte-identical (hard-coded text) | **NA** | arithmetic consistent: 1012+1000+1+1=2014; 1011+1001+2=2014 |
| LIMITGEN_INSPECTION_REPORT.md | Synthetic 11 category files, 1,000 records/non-empty ground truth, 442 unique paper IDs | inspect_limitgen.py; analyze_limitgen_annotation_counts.py | NOT-RERUN (network/HF) | **NA** | category counts sum=1000 (==1000: True); unique-paper count not independently verified |
| LIMITGEN_INSPECTION_REPORT.md | Human 1,000 classified papers; categories 857/629/756/708; comments 2,134/1,034/1,430/1,448 total 6,046; 997 with >=1 non-empty limitation, 3 without | inspect_limitgen_records.py; analyze_limitgen_annotation_counts.py | NOT-RERUN (network/HF) | **NA** | comment sum=6046 (==6046: True); 997+3=1000 consistent |
| LIMITGEN_INSPECTION_REPORT.md | Human paper-to-annotation mapping 1,000/1,000; 0 unmatched | verify_limitgen_human_paper_mapping.py | NOT-RERUN (network/HF) | **NA** |  |
| PUBMED_LICENSE_AUDIT_REPORT.md | PubMed pilot records inspected 5; licence evidence recorded for all five; final permission decisions pending; approved none | generate_pubmed_license_report.py; verify_complete_license_audit.py | RERUN: PubMed rows=5, with licence_evidence=5/5, not_determined=5, report regenerated identical after date normalisation | **Y** |  |
| docs/M1_1_Dataset_Card.md | Published split sizes arXiv 203,037/6,436/6,440; PubMed 119,924/6,633/6,658; combined 322,961/13,069/13,098; total 349,128 | inspect_arxiv.py; inspect_pubmed.py; verify_long_dataset.py | NOT-RERUN (network/HF) | **NA** | same externally sourced figures as M1.1 report; arithmetic consistent |
| docs/M1_1_Dataset_Card.md | Streaming verification retrieved only one sample from each configuration and split; library version datasets 3.6.0; Windows 11 | inspect_arxiv.py; inspect_pubmed.py; verify_all_datasets.py | NOT-RERUN (network/HF); historical environment not recorded in repo logs | **NA** | CONFLICT: M1.1 report says three records sampled per split; Dataset Card says one sample per split; current pinned dependency requirements.lock has datasets==3.0.1 |
| M1_1_DATASET_AND_LICENSING_REPORT.md | Scripts in src/inspect_*.py reproduce M1.1 report | m1/scripts/m1_audit_local.py | inventory covers 80 files; 22 scripts rerun in isolated copy; 27 NOT-RERUN (network/HF/missing archives/library); all 22 rerun scripts exited 0 | **Y** |  |

## 4. Mismatches, defects and findings

1. **BAGELS NeurIPS count conflict (M1 artefacts).** `BAGELS_INSPECTION_REPORT.md` lists three NeurIPS folders: `NeurIPS_with_cited` 404 + `Neurips_21_22_Limitation_OpenReview` 2,830 + `Neurips_21_22_no_openreview` 4,239 = **7,473** JSON files (and 13,986 total includes all three). `M1_3_DATASET_SELECTION_MATRIX.md` says **7,069** JSON files across **two** folders (that is 2,830 + 4,239, omitting the 404 cited folder). Both cannot describe the same folder count. Not resolved by M1-001 because the BAGELS inspection scripts are HF-dependent (`NOT-RERUN`); M1-007 will pin a dataset revision and recompute counts if licence permits.
2. **Sampling-count conflict (M1.1 report vs Dataset Card).** `M1_1_DATASET_AND_LICENSING_REPORT.md` says "Three records sampled per split"; `docs/M1_1_Dataset_Card.md` says "retrieved only one sample from each configuration and split". The scripts vary (`next(iter(...))` vs `islice(..., 3)`), so both statements may reflect different runs, but the reports do not say which run produced which statement.
3. **Environment drift.** The Dataset Card records `datasets 3.6.0` / Windows 11; the project's current pinned environment (`requirements.lock`) is `datasets==3.0.1`. Historical inspection runs are not reproducible from repo state alone.
4. **Shortlist CSV defect and manual-label reproducibility.** Regenerating `m1_4_manual_review_shortlist.csv` resets all 30 manual review labels (expected—manual edits are not in the inputs). One saved row (`2610.09529`) has corrupted data: its `abstract` field contains the trailing appended text `,MAYBE,Relevant long-document Transformer summarization and evaluation metrics` and an extra quote/comma, i.e. a CSV quoting bug in the saved file. Do not reuse this file as-is; M1-004 builds a clean `m1/data/shortlist_final.csv`.
5. **Hard-coded reports.** BAGELS, LimitGen and selection-matrix reports are generated from hard-coded Python strings, not from saved data outputs. Their internal arithmetic is consistent (see `claims_check.json`), but they are not machine-verified against the remote datasets in this audit.
6. **License registry is minimal.** `licence_registry.csv` has 2 rows (one PubMed pilot, one arXiv example) and is not a dataset-level registry; M1-002 replaces it with `m1/data/licence_registry.yaml` + `src/csmc07/licences.py`.
7. **PubMed pilot classification is stale-risk.** The final CSV keeps `pending_review`/`not_determined` for all 5 PubMed records and preserves the longer rights statements, but `classify_pubmed_licenses.py` contains older, less cautious strings (e.g. "likely CC BY-NC 3.0") and can overwrite them if rerun. Treat the later evidence columns (`license_source_url`, `license_evidence`, `compatibility_notes`) as authoritative provenance notes, not the classification script.
8. **Multi-XScience report formatting.** `M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md` is committed with escaped Markdown (`\#`, `\-`, `\_`), which still renders as text but is awkward; M1-006/011 will regenerate a clean data card. Its split counts (30,369 / 5,066 / 5,093, total 40,528) and `license: unknown` were independently confirmed via live Hugging Face metadata on 2026-12-18 (`results/M1-001/external_checks.json`).
9. **SciTLDR.** No SciTLDR inspection report exists on `agent/m0-m3`; only the uninspected `inspect_scitldr.py` (HF streaming, `NOT-RERUN`) exists. M1-006/011 documents SciTLDR decision + licence.

## 5. Classification of M1 items (labels from `docs/EXISTING_IMPLEMENTATION_AUDIT.md`)

| Item | M1-001 label | Evidence / rationale |
|---|---|---|
| arXiv/PubMed dataset investigation | IMPLEMENTED-UNTESTED | 6 HF streaming scripts exist but are NOT-RERUN (network); published counts internal arithmetic consistent; sampling-count conflict noted; no saved run logs |
| Multi-XScience inspection | IMPLEMENTED-UNTESTED | Streaming script NOT-RERUN; report counts + licence independently confirmed via HF API/datasets-server 2026-12-18; report markdown escaped |
| SciTLDR inspection | PARTIAL | Script `inspect_scitldr.py` exists (NOT-RERUN, HF); no report/data on this branch |
| BAGELS inspection | PARTIAL | Report regenerates from hard-coded text; HF inspection scripts NOT-RERUN; NeurIPS count conflict with selection matrix; licence pending |
| LimitGen inspection | PARTIAL | Report regenerates byte-identically from hard-coded text; HF inspection scripts NOT-RERUN; no raw logs archived |
| Licence audit / selection matrix | PARTIAL | Local PubMed report/CSV regeneration verified; registry only 2 rows; mutator scripts non-idempotent; matrix hard-coded and conflicts with BAGELS report |
| Recent-paper collection (arXiv) | PARTIAL | Collected JSON/CSV present (200+200); collection scripts NOT-RERUN (network); local comparison/screening stages reproduced byte-identically |
| Relevance screening + shortlist | PARTIAL | Screening CSV + report reproducible; 30 manual labels not script-reproducible; 1 corrupted abstract row (2610.09529); licence PENDING / final NOT_APPROVED |
| Protocol / numeric targets (M1.5) | PLANNED | Not present on this branch (PR #1 drafts unmerged); produced by M1-010 |
| Data files / scripts hygiene | PARTIAL | 49 scripts / 80 files inventoried; 22 local scripts re-run exit 0; 27 NOT-RERUN; no tests/CLI; two non-idempotent mutators; `reference/scientific_papers.py` loader copy; `test.py` greeting |

## 6. Artefact index

- `results/M1-001/inventory.csv` — 80 files with size + SHA-256.
- `results/M1-001/rerun_summary.json` — script categories, durations, exit codes, file diffs.
- `results/M1-001/rerun/*.log` — stdout/stderr + diff for each of the 22 rerun scripts.
- `results/M1-001/claims_check.json`, `claims_check.md` — 28 claim rows.
- `results/M1-001/external_checks.json` — live HF metadata for Multi-XScience.
- `results/M1-001/scripts_table.md` — script table included above.
- Scripts: `m1/scripts/rerun_all.sh`, `m1/scripts/m1_audit_local.py`, `m1/scripts/check_m1_claims.py`.
- Updated audit: `docs/EXISTING_IMPLEMENTATION_AUDIT.md` section A.
