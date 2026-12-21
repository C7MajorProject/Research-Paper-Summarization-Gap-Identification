# Requirement-to-Evidence Traceability Matrix

**Captured:** 2026-12-20 (UTC); **remediation update:** 2026-12-21 (UTC)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`  
**Status vocabulary:** `PLANNED` → `IMPLEMENTED` → `TESTED` → `VALIDATED` → `ACCEPTED` (plus `BLOCKED`, `PENDING-EXTERNAL`, `PENDING-GPU-RUN`).

Every row names (a) the requirement/task, (b) the maturity status, (c) the concrete evidence file, and (d) any blocker.
A requirement is only `VALIDATED` when a test against real inputs passed **and** quality met acceptance; only
`ACCEPTED` when the owner/guide signed off (none are).

> **2026-12-21 remediation note:** Batch A–E fixes are recorded in
> [`M2_REMEDIATION_REPORT.md`](M2_REMEDIATION_REPORT.md). Earlier 2026-12-20 baseline evidence remains in
> `results/VALIDATION/phase2/`; live reruns on 2026-12-21 supersede stale numbers for PyMuPDF, GROBID and
> the new retrieval/papermage runs.

## A. M2 — official requirements

| Req | Description | Status | Evidence | Blocker |
|---|---|---|---|---|
| 2.1 | GROBID extracts sections + references from papers | **TESTED (live rerun 2026-12-21)**, not VALIDATED | `phase2/realpdf_grobid.json`, `phase2/grobid_pytest_live_rerun.txt`, `phase2/grobid_outputs/`, `results/M2-022/image_version_evidence.json`, `results/M2-022/version_evidence.md` | B-14 resolved as upstream packaging note (pinned `0.8.1` image ships `0.8.2-SNAPSHOT` jars); no human gold (B-03) |
| 2.2 | Papermage comparison (MANDATORY) | **IMPLEMENTED / PARTIAL TESTED** — VILA adapter run 4/4 ok on documented 4-reference-PDF subset (86 pages); stock CoreRecipe + full 30-PDF run remain blocked | `src/csmc07/parsing/papermage_parser.py`, `tests/unit/test_papermage_parser.py`, `phase2/papermage_vila_results.json`, `phase2/papermage_vila_probe.json`, `phase2/parser_comparison.{json,md}` | B-01 (narrowed): stock CoreRecipe dead PubLayNet URL + iopath Windows bug; heuristic `blocks` substitution documented; 4-PDF subset only |
| 2.3 | Semantic Scholar citations + references (related papers) | **IMPLEMENTED / TESTED (unit + live refs)**; live search/manual eval BLOCKED | `docs/M2_RETRIEVAL_REPORT.md`, `results/M2-040/…`–`results/M2-046/…`, `tests/unit/test_retrieval_*.py` | B-02 (narrowed): no `SEMANTIC_SCHOLAR_API_KEY`; `/paper/search` + some `/citations` HTTP 429 |
| Deliverable | Parsed papers with related-paper links | **IMPLEMENTED / PARTIAL** — `PaperLinks` produced for 9/10 papers, 333/435 refs matched (M2-046); SQLite persistence pending M2-050 | `results/M2-046/paper_links.json`, `results/M2-046/links_report.md` | B-02 (429), B-04 (M2-050 storage) |
| Metric | Section-split accuracy vs human gold | **PROVISIONAL ONLY / NOT VALIDATED** | `phase2/provisional_heading_gold.json` (`human_verified:false`), `phase2/heading_review_{sheet.csv,summary.csv,pack.json}`, `phase2/realpdf_pymupdf.json` | B-03: no human-approved gold; M2-011 test set/gold absent |
| Integration | Works with M1 outputs | **TESTED (partial)** | `phase2/m2_integration_and_absence.json` (26/26 ingest→parse) | B-04 (links/pipeline/storage/API) |

## B. M2 — tasks

| Task | Description | Status | Evidence | Blocker |
|---|---|---|---|---|
| M2-001 | scaffold/config/schemas/CI | TESTED | baseline pytest; `phase2/schema_validation.json` (25 schemas byte-identical + additive `PaperLinks.errors` re-export) | — |
| M2-002 | legacy snapshot + characterisation | TESTED | baseline pytest (6 characterisation tests) | — |
| M2-010 | PDF intake & validation | TESTED | `phase2/ingestion_robustness.json` (15/15 + 26/26 corpus) | — |
| M2-020 | heading normaliser | TESTED | baseline pytest + `tests/unit/test_headings.py` remediation cases | — |
| M2-021 | PyMuPDF parser | **TESTED (remediated; provisional only)** | `phase2/realpdf_pymupdf.json` (2026-12-21 rerun), `phase2/pytest_pymupdf_refs_fix.txt`, `M2_REMEDIATION_REPORT.md` | B-03 human gold (quality acceptance not human-validated) |
| M2-022 | GROBID client + TEI | TESTED | `phase2/grobid_pytest_live_rerun.txt`, `phase2/schema_validation.json`; version evidence `results/M2-022/` | B-14 resolved as packaging note |
| M2-023 | GrobidParser adapter | TESTED | `phase2/realpdf_grobid.json` (live 2026-12-21) | B-14 note only |
| M2-024 | TEI→ParsedPaper conversion | TESTED | `phase2/schema_validation.json`, `phase2/realpdf_grobid.json`; provider/citation contract fixed | — |
| M2-030 | parser eval harness + report | **PLANNED** | absent (`scripts/run_parser_eval.py`); validator-built comparison script exists (`results/VALIDATION/scripts/make_parser_comparison.py`) but is not the official harness | B-03 |
| M2-031 | papermage adapter + comparison | **IMPLEMENTED / PARTIAL (subset)** | `src/csmc07/parsing/papermage_parser.py`, `phase2/papermage_vila_results.json`, `phase2/parser_comparison.{json,md}` | B-01 |
| M2-040–046 | retrieval / graph / links | **IMPLEMENTED / TESTED (unit + live refs)**; M2-044 live partial | `src/csmc07/retrieval/`, `docs/M2_RETRIEVAL_REPORT.md`, `results/M2-040…M2-046`, `tests/unit/test_retrieval_*.py` | B-02 (API key/429, human P@10) |
| M2-047 | chunk store / embeddings | **PLANNED** | absent (`parsing/chunking.py`) | B-04 |
| M2-050 | storage | **PLANNED** | absent (`storage/`) | B-04 |
| M2-060/061 | optional gap-engine bridge | PLANNED (optional) | absent | — |
| M2-062 | batch pipeline | **PLANNED** | absent (`pipeline.py`) | B-04 |
| M2-063 | API | **PLANNED** | absent (`api/`) | B-04 |
| M2-070 | e2e integration test + report | **PLANNED** | absent (`tests/integration/test_m2_end_to_end.py`, `docs/M2_COMPLETION_REPORT.md`) | B-04 |
| M2-080/081 | optional OpenAlex / rerankers | PLANNED (optional) | absent | — |

## C. M3 — official requirements

| Req | Description | Status | Evidence | Blocker |
|---|---|---|---|---|
| 3.1 | equal-budget T5/BART/PEGASUS | **NOT IMPLEMENTED** | `phase3/m3_readiness.json` (0/26 paths) | B-07, B-08, B-09, B-10 |
| 3.2 | section-wise summarise-then-combine | **NOT IMPLEMENTED** | absent; M2 chunking also absent | B-04, B-10 |
| 3.3 | LED / LongT5 long-input | **NOT IMPLEMENTED** | absent | B-07, B-09, B-10 |
| 3.4 | local LLM (Ollama) baseline | **NOT IMPLEMENTED** | runtime + 2 models present; client/prompt/config absent | B-07, B-11 |
| Metrics | ROUGE, BERTScore, time, params | **NOT RUN** | `rouge-score`, `bert-score` installed; no harness | B-10 |
| Deliverable | comparison table / Review II | **NOT AVAILABLE** | `reports/MODEL_COMPARISON_REPORT.md` (empty by design) | B-07…B-12 |
| Integration | M1/M2 integration for M3 | **NOT IMPLEMENTED** | absent | B-10 |

## D. M3 — tasks

| Task | Description | Status | Evidence | Blocker |
|---|---|---|---|---|
| M3-101 | experiment infra / compute plan / smoke | NOT IMPLEMENTED | `phase3/m3_readiness.json` | B-07, B-10 |
| M3-102 | data loading / preprocessing | NOT IMPLEMENTED | absent | B-08, B-10 |
| M3-103 | non-fine-tuned / extractive baselines | NOT IMPLEMENTED | absent | B-10 |
| M3-104 | equal-budget pre-registered protocol | NOT IMPLEMENTED | `config/m3/protocol.yaml` absent | B-07 |
| M3-105 | fine-tune BART | NOT IMPLEMENTED | absent | B-07, B-08, B-09, B-10 |
| M3-106 | fine-tune T5 | NOT IMPLEMENTED | absent | B-07, B-08, B-09, B-10 |
| M3-107 | fine-tune PEGASUS | NOT IMPLEMENTED | absent | B-07, B-08, B-09, B-10 |
| M3-108 | section-wise summarisation | NOT IMPLEMENTED | absent | B-04, B-10 |
| M3-109 | LED + LongT5 | NOT IMPLEMENTED | absent | B-07, B-09, B-10 |
| M3-110 | Ollama LLM baseline | NOT IMPLEMENTED | absent | B-07, B-11 |
| M3-111 | evaluation harness | NOT IMPLEMENTED | absent | B-10, B-12 |
| M3-112 | recent-paper contamination-controlled eval | NOT IMPLEMENTED | contamination gate PARTIAL | B-11, B-10 |
| M3-113 | comparison table / selection | NOT IMPLEMENTED | absent | B-10 |
| M3-114 | integrate models into app | NOT IMPLEMENTED | absent | B-10 |
| M3-115 | reproducibility package | NOT IMPLEMENTED | absent | B-10 |

## E. Cross-cutting validation requirements

| Requirement | Status | Evidence |
|---|---|---|
| Identical input papers for parser comparison | **PARTIAL / SUPERSEDED** — PyMuPDF & GROBID on same 30 PDFs (SHA-256); Papermage VILA adapter on documented same 4 reference PDFs subset (all three parsers compared on the exact 4 subset files) | `phase2/parser_comparison.json` (`subset_comparison`), `phase2/papermage_vila_results.json` |
| Measure extraction success rate | DONE — PyMuPDF 30/30, GROBID 30/30 live, Papermage VILA subset (see report) | `phase2/realpdf_pymupdf.json`, `phase2/realpdf_grobid.json`, `phase2/papermage_vila_results.json` |
| Measure section accuracy vs labelled references | **PROVISIONAL ONLY** (PDF outline, `human_verified=false`; 21-paper human-review sheet ready, unsigned) | `phase2/provisional_heading_gold.json`, `phase2/heading_review_pack.json`, `M2_REMEDIATION_REPORT.md` |
| Measure processing time per paper | DONE (updated 2026-12-21) | `phase2/realpdf_pymupdf.json`, `phase2/realpdf_grobid.json`, `phase2/papermage_vila_results.json`, `reports/LATENCY_RESOURCE_REPORT.md` |
| Measure memory consumption | DONE (updated 2026-12-21) | `phase2/realpdf_*.json`, `phase2/papermage_vila_results.json` |
| Measure error rate / fallback frequency | DONE | `phase2/router_live_down.json`, `phase2/router_live_up.json` |
| Record exact blocker for live-service failures | DONE | `reports/BLOCKER_REGISTER.md`, `results/M2-040/live_smoke.json`, `results/M2-044/*` |
| Frozen protocol / approved splits untouched | DONE — only M2 remediation code/tests/docs changed; no M1/M3 frozen protocol edits | `git status`/diff; M1 tests unchanged |
| GPU runs not fabricated | DONE (`PENDING-GPU-RUN` / `NOT IMPLEMENTED`) | `phase3/m3_readiness.json` |
| Machine scores separated from human judgement | DONE | `phase4/review_pack.json`, `phase4/manual_review_sheet.csv`, `phase2/heading_review_*` |
| Human sign-off | **PENDING-EXTERNAL** | `phase4/README.md`, `phase2/heading_review_summary.csv` (all reviewer fields blank) |

## F. 2026-12-21 remediation batch traceability

| Batch | Change | Evidence | Status |
|---|---|---|---|
| A | PyMuPDF over-segmentation/headings/references/front-matter/citation contract/provider fixes (generic heuristics; no paper hardcoding) | `src/csmc07/parsing/{pymupdf_parser,headings,tei,router}.py`, regression tests, `phase2/realpdf_pymupdf.json`, `phase2/heading_review_*` | **TESTED** provisional; not human-VALIDATED |
| B | GROBID version investigation; digest pin + docs; live fixture + 30-PDF rerun | `docker/docker-compose.grobid.yml`, `docs/GROBID_SETUP.md`, `results/M2-022/image_version_evidence.json`, `results/M2-022/version_evidence.md`, `phase2/realpdf_grobid.json`, `phase2/grobid_pytest_live_rerun.txt` | **TESTED / evidence recorded**; upstream packaging note resolved |
| C | 21-paper heading human-review sheet/pack; `human_verified=false` until human approval | `results/VALIDATION/phase2/heading_review_{sheet.csv,summary.csv,pack.json}`, `results/VALIDATION/phase2/HEADING_REVIEW_README.md` | **PENDING-EXTERNAL** (human approval); provisional metrics separate |
| D | Papermage `smashed`/transformers conflict isolated-env investigation; VILA adapter + subset comparison with documented heuristic-blocks deviation | `src/csmc07/parsing/papermage_parser.py`, `tests/unit/test_papermage_parser.py`, `phase2/papermage_main_env_error.txt`, `phase2/papermage_pinned_import2.txt`, `phase2/papermage_vila_results.json`, `phase2/parser_comparison.{json,md}` | **TESTED on 4-PDF subset**; stock CoreRecipe/full run still blocked (B-01) |
| E | Semantic Scholar client/normaliser/dedup/PDF fetch/graph/links; schema additive `PaperLinks.errors`; no keys in source/logs | `src/csmc07/retrieval/`, `tests/unit/test_retrieval_*.py`, `results/M2-040…M2-046`, `docs/M2_RETRIEVAL_REPORT.md`, `src/csmc07/schemas.py`, `docs/schemas/PaperLinks.json` | **IMPLEMENTED / TESTED**; M2-044 live + manual P@10 blocked (B-02) |
