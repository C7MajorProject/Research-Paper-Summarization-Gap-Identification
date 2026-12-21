# M2 Validation Audit — Requirement Reconciliation & Pre-commit Review

**Audit date:** 2026-12-21 (UTC)
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`
**Authority:** `project-plan/docs/OFFICIAL_MODULE_PLAN.md` (requirements) and
`project-plan/docs/MODULE_BREAKDOWN.md` (mandatory/optional classification).
**Nature:** read-only audit. No file was staged, committed, pushed, merged or deployed.
**Rule:** a requirement is `VALIDATED` only when a test against real inputs passed **and** the
acceptance quality bar was met. Human approval is required before any `ACCEPTED` claim.
Nothing below claims human validation or owner acceptance.

---

## 1. Requirement-to-evidence matrix

### 1.1 Official M2 requirements

| Req | Official expectation | Class | Current status | Evidence | Remaining gap |
|---|---|---|---|---|---|
| 2.1 | GROBID extracts sections + references | MAND | TESTED (live), not VALIDATED | `results/VALIDATION/phase2/realpdf_grobid.json` (30/30 ok), `phase2/grobid_pytest_live_rerun.txt` (5 passed), `results/M2-022/*` | Human gold for section accuracy; paragraph coords coverage 0.0; 1/30 ref leak |
| 2.1 | ≥10-paper gold set | MAND | ABSENT | `tests/parser_testset/` absent; only provisional PDF-outline gold `phase2/provisional_heading_gold.json` (`human_verified=false`) | Human-labelled test set |
| 2.1 | Section-split accuracy VALIDATED | MAND | NOT VALIDATED | provisional P/R/F1 only (`realpdf_pymupdf.json`, `realpdf_grobid.json`) | Signed human gold + metric recomputation |
| 2.2 | Papermage comparison on same gold/metrics | MAND | PARTIAL (4-PDF subset, VILA heuristic) | `src/csmc07/parsing/papermage_parser.py`, `phase2/papermage_vila_results.json`, `phase2/parser_comparison.{json,md}` | Stock CoreRecipe blocked; full 30-PDF run absent; not on official gold |
| 2.3 | Semantic Scholar client, mocked tests + live smoke | MAND | IMPLEMENTED / TESTED unit; live partial | `src/csmc07/retrieval/`, `tests/unit/test_retrieval_*.py`, `results/M2-040..M2-046` | No API key → HTTP 429 on `/paper/search` and some `/citations`; manual P@10 blank |
| Deliverable | PaperLinks for test set + match rate vs GROBID refs | MAND | PARTIAL | `results/M2-046/paper_links.json`, `links_report.md` (9/10 OK, 333/435 matched) | Report used PyMuPDF refs, not GROBID refs; no official test-set links artifact |
| Integration | INT-041 manifest PDFs flow parse→links without manual steps | MAND | PARTIAL | `src/csmc07/pipeline.py` (`run_links` → `repo.save_links`), `tests/integration/test_m2_end_to_end.py` | `results/INT-041` evidence dir absent; links not exercised in the committed e2e evidence |

### 1.2 Official M2 tasks

| Task | Description | Class | Status | Evidence | Note |
|---|---|---|---|---|---|
| M2-001 | scaffold/config/schemas/CI | MAND | TESTED | `tests/unit/*`, `scripts/export_schemas.py` | `phase2/schema_validation.json` is stale (see §6) |
| M2-002 | legacy snapshot + characterisation | MAND | TESTED | `tests/characterization/test_legacy_gap_engine.py` (6) | — |
| M2-010 | PDF intake & validation | MAND | TESTED | `tests/unit/test_ingestion.py` (14), `phase2/ingestion_robustness.json` | Windows concurrent `store_pdf` lock fix + regression test |
| M2-011 | parser test set + human gold | MAND | BLOCKED | `tests/parser_testset/` absent; 21-paper review pack unsigned | Requires human review |
| M2-020 | heading normaliser | MAND | TESTED | `tests/unit/test_headings.py` | — |
| M2-021 | PyMuPDF parser | MAND | TESTED (provisional) | `tests/unit/test_pymupdf_parser.py` (408 added lines), `phase2/realpdf_pymupdf.json` | Quality acceptance awaits human gold |
| M2-022 | GROBID client + TEI | MAND | TESTED | `phase2/grobid_pytest_live_rerun.txt`, `results/M2-022/*` | Runtime `0.8.2-SNAPSHOT` is upstream packaging in pinned `0.8.1` image |
| M2-023 | GrobidParser adapter | MAND | TESTED | `phase2/realpdf_grobid.json` (30/30) | — |
| M2-024 | TEI→ParsedPaper | MAND | TESTED | `tests/unit/test_tei.py`, `phase2/realpdf_grobid.json` | Canonical provider/marker contract applied |
| M2-030 | parser eval harness + comparison report | MAND | **ABSENT** | `src/csmc07/evaluation/`, `scripts/run_parser_eval.py`, `tests/parser_testset/`, `results/M2-030/`, `docs/M2_PARSER_COMPARISON_REPORT.md` all absent | See §2 playbook |
| M2-031 | papermage adapter + comparison | MAND | PARTIAL | `src/csmc07/parsing/papermage_parser.py`, `tests/unit/test_papermage_parser.py`, `phase2/papermage_vila_results.json` | See §4 |
| M2-040–046 | retrieval / graph / links | MAND | IMPLEMENTED / TESTED (unit + live refs); M2-044 live partial | `src/csmc07/retrieval/`, 63 retrieval unit tests, `results/M2-040..M2-046` | 429 without key |
| M2-047 | chunk store / embeddings | MAND | IMPLEMENTED / TESTED | `src/csmc07/parsing/chunking.py`, `tests/unit/test_chunking.py` (10) | `USE_TF=0` for MiniLM |
| M2-050 | storage | MAND | IMPLEMENTED / TESTED | `src/csmc07/storage/`, `tests/unit/test_storage.py` (12), `scripts/init_db.py` | PostgreSQL smoke test optional |
| M2-060/061 | gap-engine bridge | BRIDGE (OPT) | NOT IMPLEMENTED | absent (`src/csmc07/analysis/gap_engine.py`, `taxonomy.py`, `legacy_adapter.py`) | Structured 501s |
| M2-062 | batch pipeline | MAND | IMPLEMENTED / TESTED | `src/csmc07/pipeline.py`, `tests/unit/test_pipeline.py` (11), `scripts/demo_m2.py` | — |
| M2-063 | API | MAND | IMPLEMENTED / TESTED | `src/csmc07/api/`, API tests 20 passed, `results/M2-063/api_examples.json` | 501s per §5 |
| M2-070 | e2e integration + completion report | MAND | IMPLEMENTED / TESTED | `tests/integration/test_m2_end_to_end.py`, `docs/M2_COMPLETION_REPORT.md`, `results/M2-070/full_test_log.txt` | — |
| M2-080/081 | OpenAlex / rerankers | OPT | NOT IMPLEMENTED | absent | Out of scope |

### 1.3 Test evidence (independent)

| Check | Result |
|---|---|
| Reported suite log `results/M2-070/full_test_log.txt` | 498 collected, 498 unique `PASSED`, 0 failed/skipped, `498 passed in 259.62 s` |
| Independent rerun `%TEMP%/opencode/m2_audit_full_rerun.txt` | `498 passed in 244.51s`, process exit code 0 |
| API tests | 20 passed |
| Ingestion tests | 14 passed |
| Retrieval unit tests | 63 test functions across 7 files |

Command used: `python -m pytest tests/unit tests/api tests/integration tests/characterization -v -o addopts=""`
(live GROBID up; real MiniLM with `USE_TF=0`).

---

## 2. M2-030 human parser-evaluation playbook (harness absent)

M2-030 is **not implemented**. The following is the required procedure; it must not be
reported as executed until the artifacts exist.

**Step 1 — assemble the official test set (M2-011)**

```powershell
# Create the 10-paper set and gold scaffold (do not fabricate labels)
New-Item -ItemType Directory -Force tests/parser_testset/pdfs
New-Item -ItemType Directory -Force tests/parser_testset/gold
```

Requirements: ≥10 PDFs from the M1 manifest, licence-cleared, each with a `gold/<paper_id>.json`
containing human-approved section headings (levels 1–2), `human_verified: true`, reviewer name/date.

**Step 2 — implement the harness**

```text
src/csmc07/evaluation/parser_eval.py   # compare PyMuPDF / GROBID / Papermage on identical PDFs
scripts/run_parser_eval.py             # CLI: --testset tests/parser_testset --out results/M2-030
```

The harness must compute precision/recall/F1 and section-split accuracy against gold, record
per-paper timing and memory, and write `results/M2-030/eval.json`.

**Step 3 — run**

```powershell
$env:USE_TF="0"
python scripts/run_parser_eval.py --testset tests/parser_testset --out results/M2-030
python -m pytest tests/unit/test_parser_eval.py -v -o addopts=""
```

**Step 4 — report**

Produce `docs/M2_PARSER_COMPARISON_REPORT.md` with machine metrics separated from human
judgement and an explicit `human_verified` flag.

**Do not** cite `results/VALIDATION/phase2/parser_comparison.{json,md}` as the official M2-030
deliverable: it was built by a validator script over provisional PDF-outline gold.

---

## 3. 21-paper heading review pack (preserved, unsigned)

Files: `results/VALIDATION/phase2/heading_review_sheet.csv`,
`heading_review_summary.csv`, `heading_review_pack.json`, `HEADING_REVIEW_README.md`.

Preservation verified:

| Artifact | Shape | Human fields |
|---|---|---|
| `heading_review_sheet.csv` | 647 data rows (648 with header) | `reviewer_decision`, `reviewer_corrected_heading`, `reviewer_notes`, `human_verified` all blank |
| `heading_review_summary.csv` | 21 data rows (22 with header) | `reviewer_approved`, `reviewer_name`, `review_date`, `reviewer_signature`, `review_notes` all blank |
| `heading_review_pack.json` | 21 papers | `human_verified=false`, `gold_status=provisional_needs_human_review`, `validated_means=null` |

Reviewer workflow (unchanged fields):

1. Open the PDF at `pdf_path` to the cited page.
2. For each row set `reviewer_decision` to `accept` / `correct` / `reject`; fill
   `reviewer_corrected_heading` only when correcting; add `reviewer_notes`.
3. Set `human_verified=true` only after review.
4. Update the summary row (`reviewer_approved`, name, date, signature) per paper.
5. Re-run the metric script only after approval; until then validated metrics stay `null`.

The pack must be carried into any commit with its blank reviewer fields intact.

---

## 4. M2-031 Papermage/CoreRecipe deviation and alternatives

**Deviation actually shipped.** `src/csmc07/parsing/papermage_parser.py` runs Papermage in an
isolated pinned environment on a 4-reference-PDF subset (86 pages) and replaces the dead
PubLayNet block predictor with a deterministic heuristic row-grouping `blocks` layer. This is
**not stock `CoreRecipe`**. Stock `CoreRecipe` fails because:

1. The PubLayNet block-predictor URL is dead upstream.
2. `iopath` cache path handling fails on Windows for the `?dl=1` URL.
3. `papermage[predictors]` pins `smashed==0.1.10`, `transformers==4.31.0`, `tokenizers==0.13.3`,
   conflicting with the approved main env (`transformers 4.46.3`, `tokenizers 0.20.3`).

**Options for the owner (decision required):**

| Option | Effect | Cost |
|---|---|---|
| A. Accept documented deviation | M2-031 closes as "Papermage adapter + heuristic blocks, 4-PDF subset" | Weakens the mandatory three-parser claim |
| B. Run stock CoreRecipe in a Linux container | Removes Windows `iopath` bug; dead URL still needs a mirror | Container + mirror effort |
| C. Vendor a local PubLayNet checkpoint | Restores stock predictor offline | Model download/storage |
| D. Full 30-PDF VILA run | Expands subset coverage (~110 min CPU) | Time only; still heuristic blocks |

Recommended for a mandatory requirement: **B + D** if a mirror is available; otherwise A must be
recorded as an explicit owner-approved scope reduction.

---

## 5. Semantic Scholar live-retrieval procedure

Current blocker: no `SEMANTIC_SCHOLAR_API_KEY`; unauthenticated `/paper/search` and some
`/citations` calls return HTTP 429 (one paper in `results/M2-046/links_report.md`).

Procedure to close M2-044/046 live evidence:

```powershell
# 1. Provide the key out-of-band (never commit it)
$env:SEMANTIC_SCHOLAR_API_KEY="<owner-supplied>"

# 2. Live retrieval metrics
python scripts/run_retrieval_eval.py --out results/M2-044

# 3. Related-paper links against the same papers
python scripts/run_links_report.py --out results/M2-046

# 4. Fill manual relevance sheet (human)
#    results/M2-044/manual_relevance_template.csv -> P@10
```

Acceptance evidence required: `results/M2-044/numbers.json` with non-null P@10, zero 429 rows,
and a `links_report.md` regenerated against **GROBID** references for the official test set.
Until then M2-044 stays `PENDING-EXTERNAL` and P@10 stays blank.

---

## 6. API 501 endpoints mapped to official requirements

| Endpoint | Trigger | Code | Maps to | Official class |
|---|---|---|---|---|
| `POST /api/v1/papers/{id}/analyze` | `body.summarizers` non-empty | 501 `SUMMARIZERS_NOT_IMPLEMENTED` | M3 summarizers | M3 (not M2) |
| `POST /api/v1/papers/{id}/analyze` | `settings.run_gap_engine=true` | 501 `GAP_ENGINE_NOT_IMPLEMENTED` | M2-060/061 | BRIDGE (OPT) |
| `POST /api/v1/papers/{id}/analyze` | default | 200 + `GAP_ANALYSIS_UNAVAILABLE` error string | parse/status only | Correct for optional bridge |
| `POST /api/v1/batch` | `options.run_gap_engine=true` | 501 `GAP_ENGINE_NOT_IMPLEMENTED` | M2-060/061 | BRIDGE (OPT) |
| `POST /api/v1/batch` | `options.summarizers` non-empty | 501 `SUMMARIZERS_NOT_IMPLEMENTED` | M3 summarizers | M3 |
| `POST /api/v0/analyze` (legacy) | valid upload | 501 `LEGACY_ANALYZER_UNAVAILABLE` | M2-060/061 legacy adapter | BRIDGE (OPT) |
| `GET /api/v1/papers/{id}/links` | links not computed | 404 `LINKS_NOT_FOUND` | M2-046 | Mandatory path works |

Contract conflict to flag: `project-plan/docs/DATA_AND_API_CONTRACTS.md` says the legacy
`/api/v0/analyze` **MUST** return legacy JSON, while `MODULE_BREAKDOWN.md` classifies the bridge
as optional. The implementation deliberately returns a structured 501 rather than fabricating an
analysis. Owner must confirm which document wins.

---

## 7. PostgreSQL smoke-test assessment

- Default runtime uses SQLite; `DATABASE_URL`/SQLAlchemy override exists in `src/csmc07/config.py`.
- `psycopg2` is installed; **no PostgreSQL server** is available in this environment.
- M2-050 acceptance and INT-042 both mark the PostgreSQL smoke test **optional**.
- Assessment: not run, not required for M2 closure, and must not be reported as passed.
- If desired later: start a container, set `DATABASE_URL=postgresql+psycopg2://...`, run
  `python scripts/init_db.py` then `python -m pytest tests/unit/test_storage.py -v`.

---

## 8. Stale / contradictory artifacts (do not cite as current)

| Artifact | Problem | Current truth |
|---|---|---|
| `results/VALIDATION/phase2/schema_validation.json` | Dated 2026-12-20; `metadata_provider="upload"`, markers non-`b<id>`, no `PaperLinks.errors` | Contract now `provider="parsed"`, resolved `b<n>` markers, `PaperLinks.errors` present |
| `results/VALIDATION/reports/TRACEABILITY_MATRIX.md` | Rows M2-047/050/062/063/070 say PLANNED/absent; 2.1 says storage pending | All five modules exist and are tested |
| `results/VALIDATION/reports/BLOCKER_REGISTER.md` | B-04 says M2-047/050/062/063/070 absent; B-02 says links persistence depends on absent storage | B-04 is resolved; `pipeline.run_batch(run_links=true)` calls `repo.save_links` |
| `results/VALIDATION/reports/FAILED_TEST_REPORT.md` | N-05 says pipeline/storage/API absent | Modules exist; historical F-01..F-07 retained correctly as history |
| `docs/M2_RETRIEVAL_REPORT.md` | Says links SQLite persistence not done | Persistence exists in pipeline; only the standalone links report script did not persist |

These files must either be corrected or clearly marked historical before any commit.

---

## 9. Pre-commit inventory

### 9.1 Working-tree shape

`git status --porcelain=v1 -uall`: **299 entries = 26 modified + 273 untracked; 0 deleted, 0 renamed, 0 staged.**

### 9.2 Modified files — include (reviewed, in scope)

| File | Why it belongs |
|---|---|
| `.env.example`, `config/settings.yaml` | Additive config for GROBID/retrieval/storage |
| `docker/docker-compose.grobid.yml`, `docs/GROBID_SETUP.md` | Digest pin + setup docs |
| `docs/schemas/PaperLinks.json` | Additive `errors` field |
| `src/csmc07/config.py`, `schemas.py` | Config + canonical contract |
| `src/csmc07/ingestion/store.py` | Windows concurrent-write lock fix |
| `src/csmc07/parsing/{headings,pymupdf_parser,router,tei}.py` | Batch A parser remediation |
| `tests/unit/{test_headings,test_ingestion,test_pymupdf_parser,test_router,test_tei,test_data_cards}.py` | Regression tests for the above |
| `STATUS.md`, `CHANGELOG.md` | Status/decision record |
| `m1/data_cards/limitgen.md`, `m1/reports/M1_CLOSURE.md`, `results/M1-008/closure_validation.json`, `results/M1-011/*` | M1-011 card regeneration + INT-043 guard |

No secrets found in these diffs; only deliberate test/demo strings
(`secret-test`, `secret-key-value`, `demo-secret-key`). PyMuPDF diff (+1511/−108) contains generic
helpers, no paper-specific hardcoding.

### 9.3 Untracked files — include (new source/tests/scripts/docs)

Include only if they are intentional deliverables: `src/csmc07/parsing/chunking.py`,
`src/csmc07/storage/**`, `src/csmc07/pipeline.py`, `src/csmc07/api/**`, `src/csmc07/retrieval/**`,
`src/csmc07/analysis/embeddings.py` (M2-047 embeddings; bridge modules `gap_engine.py`/`taxonomy.py`/`legacy_adapter.py` are absent),
`tests/unit/test_chunking.py`, `test_pipeline.py`, `test_storage.py`, `test_api.py`,
`test_retrieval_*.py`, `test_papermage_parser.py`, `tests/integration/test_m2_end_to_end.py`,
`tests/characterization/*`, `scripts/{demo_m2,init_db,export_openapi,run_links_report,run_retrieval_eval,run_dedup_eval,run_pdf_fetch_stats,collect_grobid_version_evidence}.py`,
`docs/M2_COMPLETION_REPORT.md`, `docs/M2_RETRIEVAL_REPORT.md`,
`results/M2-022/*`, `results/M2-040..M2-046/*`, `results/M2-063/*`, `results/M2-070/full_test_log.txt`,
`results/VALIDATION/phase2/heading_review_*`, `results/VALIDATION/phase2/HEADING_REVIEW_README.md`,
`results/VALIDATION/reports/M2_REMEDIATION_REPORT.md`, `M2_VALIDATION_AUDIT.md`.

### 9.4 Untracked files — exclude (generated/duplicate/diagnostic)

- `results/VALIDATION/phase2/baseline_backup_2026-12-21/**` — duplicate snapshot of current outputs.
- `results/VALIDATION/phase2/diag_*.txt`, `diag_metrics.py`, and similar scratch diagnostics.
- Any `__pycache__/`, `*.pyc`, local SQLite DBs, `.env`, downloaded PDFs/images — must stay ignored.
- `results/VALIDATION/phase2/schema_validation.json` — stale; correct or exclude.

### 9.5 Pre-commit risks

1. Committing 273 untracked files indiscriminately would include backup/diagnostic noise.
2. Stale reports (§8) would ship contradictory claims.
3. M2-030 artifacts are absent, so any commit message implying full M2 completion is wrong.
4. `results/M2-046/links_report.md` uses PyMuPDF refs, not the official GROBID-ref deliverable.
5. Working tree is dirty on `agent/m0-m3`; no commit is authorized in this audit.

---

## 10. Bottom line

- M2 is **not** VALIDATED or ACCEPTED. It is largely IMPLEMENTED and TESTED (498/498 tests pass).
- Mandatory gaps: M2-011/M2-030 (human test set + official harness/report), M2-031 stock
  CoreRecipe/full-set comparison, official PaperLinks-vs-GROBID deliverable, and INT-041 evidence.
- Optional gaps: M2-060/061 bridge and M3 summarizers, both surfaced as structured 501s.
- External blockers: human gold signatures, Semantic Scholar API key, PostgreSQL server.
