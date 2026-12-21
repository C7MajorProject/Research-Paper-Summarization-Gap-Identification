# Failed-Test Report

**Captured:** 2026-12-20 (UTC)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`

This report lists every test/measurement that **failed**, plus every mandatory test that could **not be run**.
Skips and blockers are not passes. The distinction between "failed" and "not run" is kept strict.

> **2026-12-21 remediation update:** the 2026-12-20 baseline findings below are retained for history. Current status:
> - **F-01..F-06 (PyMuPDF quality/contract): RESOLVED** by Batch A. Final 30-PDF rerun (`phase2/realpdf_pymupdf.json`,
>   captured 2026-12-21T04:17:26Z): 30/30 ok, schema valid, median 6,456.4 ms, median 23.5 sections, median 41 refs,
>   0/30 papers <10 refs, 0 missing title/abstract/authors, coords coverage 1.0, 1,340/1,340 citation markers `b<id>`,
>   0/30 reference leaks, `metadata.provider="parsed"`. Provisional heading P 0.6808 / R 0.9285 / F1 0.7697
>   (`human_verified=false`; not human-VALIDATED). 29 parser tests pass (`phase2/pytest_pymupdf_refs_fix.txt`).
> - **F-07 (GROBID residual): PARTIALLY RESOLVED** by Batch B. Live rerun (`phase2/realpdf_grobid.json`, 2026-12-21):
>   30/30 ok, schema valid, median 9,050.42 ms, median 20.0 sections / 41.0 refs, 0 missing metadata,
>   1,800/1,800 markers `b<id>`, `metadata.provider="parsed"`, provisional P 0.5956 / R 0.7391 / F1 0.6686.
>   Residual: 1/30 reference leak (`2604.22861.pdf`, 2 fragments) and paragraph coords coverage 0.0 (page numbers only);
>   image version note resolved as upstream packaging (`0.8.2-SNAPSHOT` jars in official `0.8.1` image).
> - **N-01 (M2-031 papermage): PARTIALLY ADDRESSED / STILL BLOCKED** — VILA adapter implemented (`papermage_parser.py`,
>   8 unit tests) and run on the documented 4-reference-PDF subset with same metrics/PDFs; stock `CoreRecipe` remains
>   unusable (dead PubLayNet URL + Windows iopath bug), heuristic `blocks` deviation documented, full 30-PDF run not done.
> - **N-02 (Semantic Scholar/links): PARTIALLY ADDRESSED / LIVE SEARCH STILL BLOCKED** — `src/csmc07/retrieval/`
>   implemented with 80 unit tests; dedup P=R=1.0 (50 pairs), PDF fetch 10/10, links 9/10 papers OK (333/435 refs matched);
>   live `/paper/search` and one `/citations` call HTTP 429 without `SEMANTIC_SCHOLAR_API_KEY`; manual P@10 blank.
> - **N-03 (human gold): STILL BLOCKED** — 21-paper review pack rebuilt (`phase2/heading_review_*`), `human_verified=false`,
>   validated metrics null; requires signed human review.
> - **N-04..N-07: unchanged** (M2-030 harness, M2-047/050/062/063/070, M3 tasks, BERTScore/ROUGE not run).
> Full details: [`M2_REMEDIATION_REPORT.md`](M2_REMEDIATION_REPORT.md).

## 1. Tests that ran and FAILED (quality/acceptance failures)

| ID | Test / measurement | Result | Threshold / expectation | Evidence |
|---|---|---|---|---|
| F-01 | PyMuPDF section/heading quality on 30 real PDFs | **FAIL** | Heading precision mean **0.1036**; median **132.5** sections/paper (max PEGASUS **1358**); 28/30 papers >50 sections | `phase2/realpdf_pymupdf.json` |
| F-02 | PyMuPDF reference extraction | **FAIL** | 25/30 papers <10 references; median **2**; SciBERT **1**, PEGASUS **1** | `phase2/realpdf_pymupdf.json` |
| F-03 | PyMuPDF metadata completeness | **FAIL** | 9/30 missing abstract; 4/30 missing authors | `phase2/realpdf_pymupdf.json` |
| F-04 | Citation marker contract (`b<id>`) | **FAIL** | 1545/1545 PyMuPDF markers are non-`b<id>` (`"[13]"`, `(Author, year)`) | `phase2/realpdf_pymupdf.json`, `phase2/schema_validation.json` |
| F-05 | `metadata.provider` contract | **FAIL** | Always `"upload"`; contract comment says `"parsed"` | `phase2/schema_validation.json` |
| F-06 | Provisional section-split accuracy on worst papers | **FAIL** | `2609.22248.pdf` accuracy **0.0** (1 gold heading vs 227 predicted); `2608.10047.pdf` 0.1481 | `phase2/realpdf_pymupdf.json` |
| F-07 | GROBID residual structural quality (live) | **PARTIAL / FAIL** | Provisional heading F1 mean **0.6604** (precision 0.5877, recall 0.7306); 1/30 reference leak (`2604.22861.pdf`, 2 fragments); 10/1,805 markers non-`b<id>`; coords coverage 0.0; `metadata.provider="upload"`; `2609.22248` acc 0.0 under-segmentation | `phase2/realpdf_grobid.json`, `phase2/parser_comparison.json` |

> F-01…F-06 are **operational passes but quality failures**. The parser returned `status="ok"` on 30/30, yet the
> structure is not acceptable. These are why M2-021 is `TESTED` with defects, not `VALIDATED`.

## 2. Tests that could NOT be run (BLOCKED) — not counted as pass or fail

| ID | Test | Why blocked | Evidence |
|---|---|---|---|
| N-01 | M2-031 mandatory papermage structure comparison | No adapter; `CoreRecipe` import fails (`smashed`); predictors extra conflicts with env | `phase2/papermage_blocker.json`, `phase2/m2_integration_and_absence.json` |
| N-02 | Semantic Scholar retrieval / related-paper links | No retrieval code; no API key; live search HTTP 429 | `phase2/m2_integration_and_absence.json` |
| N-03 | Section accuracy vs human-verified gold (M2-011) | No human gold/test set; only provisional PDF-outline gold | `phase2/provisional_heading_gold.json` |
| N-04 | M2-030 parser eval harness | Harness absent | `phase2/m2_integration_and_absence.json` |
| N-05 | M2-047/050/062/063/070 pipeline/storage/API/e2e | Modules absent | `phase2/m2_integration_and_absence.json` |
| N-06 | All M3 tests (M3-101…M3-115) | 0/26 paths exist; protocol/approvals/data/GPU missing | `phase3/m3_readiness.json` |
| N-07 | BERTScore / ROUGE evaluation | No M3 code/outputs; `bert-score` installed but unused | `phase3/bert_score_install.txt` |

## 3. Tests that PASSED (for contrast — real execution)

| ID | Test | Result | Evidence |
|---|---|---|---|
| P-01 | Baseline pytest suite | 313 passed, 5 skipped (live GROBID, service down at baseline) | `phase1/test_baseline.txt` |
| P-02 | M2 unit subset | 166 passed | `phase1/m2_unit_tests.txt` |
| P-03 | Ingestion robustness | 15/15 cases; corpus 26/26 | `phase2/ingestion_robustness.json` |
| P-04 | PyMuPDF operational parse | 30/30 `status=ok`, schema valid 30/30 | `phase2/realpdf_pymupdf.json` |
| P-05 | Router fallback/cache (GROBID down) | 26/26 fallback, cache 10.5× speedup | `phase2/router_live_down.json` |
| P-06 | Schema export/round-trip/TEI fixture | 25 byte-identical, TEI 3/3 linkage | `phase2/schema_validation.json` |
| P-07 | M1→M2 ingest→parse | 26/26 ingest, 26/26 parse, paper_id consistent | `phase2/m2_integration_and_absence.json` |
| P-08 | Live GROBID integration tests | **5 passed** in 177.92s | `phase2/grobid_pytest_live.txt` |
| P-09 | Live GROBID 30-PDF batch | 30/30 ok, schema valid 30/30; median 20 sections / 41 refs; provisional heading F1 0.6604 (residual quality issues F-07 below) | `phase2/realpdf_grobid.json` |
| P-10 | Live router with GROBID up | 30/30 ok via GROBID, 0 fallback; cached second pass median 18.32 ms | `phase2/router_live_up.json` |

## 4. Fixed-format block

**DONE:** Classified every executed failure (F-01…F-06) and every un-runnable mandatory test (N-01…N-07); listed passing tests for contrast.  
**EVIDENCE:** `phase2/realpdf_pymupdf.json`, `phase2/router_live_down.json`, `phase2/schema_validation.json`, `phase2/m2_integration_and_absence.json`, `phase2/grobid_pytest_live.txt`, `phase3/m3_readiness.json`.  
**TESTS EXECUTED:** baseline + M2 unit pytest; ingestion; PyMuPDF batch; router down; schema; M1→M2; live GROBID pytest + batch; router up.  
**TESTS PASSED:** P-01…P-10 (operational).  
**TESTS FAILED:** F-01…F-07 (PyMuPDF structural quality + contract; GROBID residual structural quality).  
**TESTS NOT RUN:** N-01…N-07 (blocked).  
**MATURITY:** no M2/M3 requirement reaches `VALIDATED`; several are `BLOCKED`.  
**BLOCKED:** see `reports/BLOCKER_REGISTER.md`.  
**NEXT:** fix parser quality/contract (B-05/B-06), add mandatory M2 modules (B-01/B-02/B-04), implement M3 (B-10) after approvals.  
**QUESTIONS:** see `M2_TEST_REPORT.md` §5 and `M3_READINESS_REPORT.md` §5.
