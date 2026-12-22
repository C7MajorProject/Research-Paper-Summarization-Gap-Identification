# M2 Completion Report — PDF Parsing, Storage, Chunking/Embeddings, Retrieval, Batch Pipeline and API

**Date:** 2026-12-21 (UTC)  
**Branch / HEAD:** `agent/m0-m3` at `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65` (working tree dirty; **no commits, pushes, merges or deployments were made**)  
**Scope:** M2 implementation and integration evidence only. No M3 training, summarizers or experiments were started.

This report completes task **M2-070** and closes the M2 evidence trail for **M2-047**, **M2-050**, **M2-062**, **M2-063** and the related M2 work already recorded in `docs/M2_RETRIEVAL_REPORT.md`, `results/VALIDATION/reports/M2_REMEDIATION_REPORT.md`, `STATUS.md` and `CHANGELOG.md`. Every number below comes from the saved evidence files cited; unexecuted or mocked steps are stated explicitly.

---

## 1. Executive summary

**State: TESTED (integration/e2e verified) — not VALIDATED / ACCEPTED.** The M2 pipeline runs end to end for a single paper and for batches:

`PDF upload/fetch → ingest validation → parser router (GROBID / PyMuPDF) → ParsedPaper → SQLite storage → section-bounded chunks → optional real MiniLM embeddings → optional related-paper links → batch API + exports`

What is verified with real components:

- **Ingestion** validation and atomic storage (all error codes, multi-file uploads).
- **PDF parsing:** live GROBID `0.8.2-SNAPSHOT` (digest-pinned image `grobid/grobid:0.8.1`), PyMuPDF `1.28.2`, and the VILA Papermage adapter on its documented subset.
- **Storage:** 11 SQLAlchemy tables, Pydantic JSON round-trips, chunk/embedding cache, run/timing rows.
- **Chunking + embeddings:** deterministic chunks and **real `sentence-transformers/all-MiniLM-L6-v2`** 384-d unit vectors on CPU (`USE_TF=0`), DB cache hits and cosine retrieval over persisted vectors.
- **Batch pipeline:** deterministic per-paper ordering, failure isolation, per-stage `StageTiming` rows, progress callback, redacted config snapshots (`s2_api_key` → `***`).
- **FastAPI app:** 11 operations, consistent error envelope, background batches persisted in the run table, JSON/Markdown exports, OpenAPI 3.1.0 exported to `docs/openapi.json` and matching the live app.
- **Tests:** full suite (unit + API + integration + characterization) — see §7 for the recorded count.

What is **not** verified or not implemented, and is **not** claimed:

- **Optional M2-060 gap-engine bridge / M2-061 legacy converter** are not implemented. `/papers/{id}/analyze` returns a 200 `PaperAnalysis` with `gap_analysis=null`, `summaries=[]` and an explicit `GAP_ANALYSIS_UNAVAILABLE` error; summarizer requests and `run_gap_engine=true` return structured **501**; `/api/v0/analyze` validates the upload then returns structured **501 `LEGACY_ANALYZER_UNAVAILABLE`**.
- **M3 summarizers** are not implemented (out of M2 scope); summary requests return structured 501 — nothing is fabricated.
- **Live Semantic Scholar search/graph** without an API key is rate-limited (recorded live attempt: HTTP **429**, `results/M2-070/live_s2_attempt.json`). E2E scenarios 1 (search) and 4 (graph) therefore use `respx` mocks for those HTTP boundaries; the code under test (dedup, fetch/ingest, router, links cross-check, persistence, API) is real. Scenario 1 live GROBID uses the **real local manifest PDFs** (`data/corpus_pdfs/`) with only the search/PDF HTTP transport mocked.
- **Human-verified parser gold** is absent. All parser quality metrics are **provisional** (`human_verified=false`); the 21-paper heading review pack awaits a human reviewer.
- **M2-031 Papermage deviation:** the VILA adapter uses a documented heuristic row-grouping `blocks` layer instead of stock `CoreRecipe` (dead PubLayNet URL + Windows `iopath` bug) and was run on the 4-reference-PDF subset only. It is **not** stock CoreRecipe.
- **PostgreSQL smoke test** was not run (optional; no server configured). SQLAlchemy URL override via `CSMC07_DATABASE_URL` / `Settings.database_url` is supported and unit-tested (`psycopg2` installed).

---

## 2. Handover M2-A…E acceptance review

> **Source note:** The literal "handover §8" text is **not present in the repository**; `M2_EXECUTION_TASKS.md` only references it. The criteria below are therefore derived verbatim/faithfully from the task acceptance lines in `project-plan/tasks/M2_EXECUTION_TASKS.md` (M2-010, M2-022/023/024, M2-030, M2-040–046, M2-060/062). This derivation is recorded so the mapping is auditable rather than invented.

| Criterion | Derived acceptance line | Status | Evidence and qualification |
|---|---|---|---|
| **M2-A** — Ingestion | Multiple valid PDFs accepted; invalid ones fail gracefully with codes (M2-010) | **Met** | 15/15 ingestion robustness checks pass (`results/VALIDATION/phase2/ingestion_robustness.json`): valid path/bytes/`.PDF`/magic-at-offset/duplicate idempotency/two distinct IDs OK; `NOT_PDF`, `CORRUPT`, `ENCRYPTED`, `TOO_LARGE`, `NOT_FOUND` fail gracefully. Upload API returns per-file results (`scenario2_upload_batch_embeddings.json`: 2 valid + 1 invalid `NOT_PDF` without aborting valid files). Unit tests `tests/unit/test_ingestion.py` pass. |
| **M2-B** — Parser failure handling | GROBID/TEI/router failure handling; failure modes covered; structured fallback instead of silent corruption (M2-022/023/024; "handover Decision 3 failure principle satisfied; `ParserInfo` always populated") | **Met** | Live GROBID parse/chunk on 3 real manifest PDFs: 3/3 ok, 127 chunks (`scenario1_grobid_realpdfs.json`). Synthetic PDF live forced GROBID: 2 sections / 2 refs / 2 `b<id>` markers / 2 chunks (`grobid_live.json`). GROBID unreachable: `auto` falls back to PyMuPDF with `status="fallback"`, `fallback_from="grobid"`, recorded error; forced `grobid` returns structured 422 `PARSE_FAILED` (`scenario3_grobid_fallback.json`; `tests/integration/test_m2_end_to_end.py`; router/TEI/GROBID unit tests). 30-PDF live GROBID rerun 30/30 schema-valid (`results/VALIDATION/phase2/realpdf_grobid.json`). |
| **M2-C** — Parser comparison & policy | Report states which parser better for which fields and why the policy was chosen (M2-030) | **Partially met** | Evidence-backed provisional comparison exists (`results/VALIDATION/phase2/parser_comparison.{json,md}`, `results/VALIDATION/reports/M2_REMEDIATION_REPORT.md`) and states the routing policy: `auto` tries GROBID first (structured TEI references/metadata), falls back to PyMuPDF when GROBID is unavailable/fails the quality gate; forced choices never silently fall back. Observed: PyMuPDF 30/30 ok, faster median 6.46 s vs GROBID 9.05 s, provisional heading F1 0.7697 vs 0.6686 and section-split 0.9285 vs 0.7391; GROBID better structured `biblStruct` reference fields but 1/30 reference leak and no paragraph bbox coords; Papermage VILA 4/4 ok on the subset at median 136.06 s with provisional section-split 0.9074 (not stock CoreRecipe, subset only). **Not met fully:** official M2-030 artefacts (`evaluation/parser_eval.py`, `scripts/run_parser_eval.py`, `results/M2-030/*`, `docs/M2_PARSER_COMPARISON_REPORT.md`, `manual_ratings_template.csv`) are absent and gold is `human_verified=false` (M2-011 human gold absent), so metrics remain provisional and manual readability ratings are "not yet rated". |
| **M2-D** — Retrieval / dedup / links | Dedup by DOI/stable ID + fuzzy fallback with merge log; related-paper links cross-check (M2-042/M2-045/M2-046) | **Met** (with live-search limitation) | Dedup 50-pair evaluation: TP 25 / FP 0 / FN 0 / TN 25, precision = recall = F1 = **1.0**, 0 Part-I/II false merges (`results/M2-042/dedup_eval.json`). Scenario 1: 4 provider rows → 3 unique results, 1 `merge_events` row persisted (`scenario1_offline_search.json`). Scenario 4: title resolution + S2 references/citations cross-checked against parsed refs (`matched_by="title"`, 1/2 parsed refs matched as `source="both"` / `parsed_ref_id="b0"`, 1 citation), persisted and returned by `GET /papers/{id}/links` (`scenario4_links.json`; `tests/unit/test_retrieval_*.py` 80 tests). Live retrieval report: links 9/10 papers `OK`, 333/435 refs matched (76.6%), 427 S2 refs / 16 citations (`results/M2-046/links_report.md`). Live `/paper/search` remains 429 without an API key; M2-044 live metrics/manual P@10 remain blocked (recorded honestly, not estimated). |
| **M2-E** — Per-paper batch results / errors | Understandable per-paper results/errors (M2-062 acceptance; optional M2-060 gap bridge was marked M2-E in the task header) | **Met** for batch isolation (M2-062); **Not implemented** for optional M2-060/061 bridge | Scenario 5: 1 valid paper succeeds and 4 failures are isolated with stable codes (`CORRUPT`, `PARSE_FAILED: NO_TEXT_LAYER`, `input:3: NOT_FOUND`, `LICENCE_BLOCKED`); deterministic progress order 1..5 with statuses `ok, failed×4`; API batch reports unknown `paper_id` as `PAPER_NOT_FOUND` without failing the valid paper (`scenario5_failure_isolation.json`). Scenario 2/1 report per-paper parser status, sections, references, chunks, timings, errors. The optional gap-engine bridge (M2-060) and legacy converter (M2-061) are **not** implemented and are exposed explicitly (`GAP_ANALYSIS_UNAVAILABLE`, 501s) — no gaps or legacy output are fabricated. |

---

## 3. Per-task completion matrix

Maturity vocabulary: `PLANNED < IMPLEMENTED < TESTED < VALIDATED < ACCEPTED`. "TESTED" here means the stated automated/integration tests actually executed and passed; it does **not** imply human validation or owner acceptance.

| ID | Implementation location | Tests performed (actual result) | Evidence | Maturity | Remaining blocker |
|---|---|---|---|---|---|
| **M2-047** Chunk store + embedding service | `src/csmc07/parsing/chunking.py`; `src/csmc07/analysis/{__init__,embeddings}.py`; `chunks`/`embeddings`/`chunk_embeddings` tables in `src/csmc07/storage/models.py`; config in `src/csmc07/config.py` / `config/settings.yaml` | `test_chunking.py` (10) + `test_embeddings.py` (8): **18 passed** (`results/M2-047/test_log.txt`). Real MiniLM run: 4 chunks (45–65 tokens), 4×384 float32 unit vectors, first call incl. model load 15.797 s, cache-hit 0.0026 s, identical cached vector (`results/M2-047/real_chunk_embed.json`). Integration scenario 2: 5 chunks → 5 persisted embeddings, cache hit verified (`scenario2_upload_batch_embeddings.json`). | `results/M2-047/*`; `results/M2-070/scenario2_upload_batch_embeddings.json` | **TESTED** (not VALIDATED) | M3-108 import/consumption check not executable until M3 exists (this is the single chunker; no second chunker added). Embeddings are computed only when `embed_chunks=true` (not automatic), as specified. |
| **M2-050** Storage layer | `src/csmc07/storage/{__init__,models,repo}.py`; `scripts/init_db.py`; `Settings.database_url` / `CSMC07_DATABASE_URL` | `test_storage.py`: **12 passed** (`results/M2-050/test_log.txt`) covering in-memory/temp SQLite CRUD, idempotent upsert, Pydantic JSON round-trip equality, chunk replace with `chunk_embeddings` cascade, embedding cache model isolation, run lifecycle, merge/links, stage timings. `scripts/init_db.py` created 11 tables (`results/M2-050/init_db_output.json`); storage verification checks all true (`results/M2-050/storage_verification.json`). Integration scenarios persist papers/parsed/analyses/runs/chunks/embeddings/links/timings. | `results/M2-050/*`; integration scenario JSONs | **TESTED** (not VALIDATED) | Optional PostgreSQL smoke test not run (no PostgreSQL server configured; `psycopg2` available; URL override supported and tested with SQLite URL). Alembic optional not implemented. |
| **M2-062** Batch pipeline with isolation | `src/csmc07/pipeline.py` (`PaperInput`, `BatchOptions`, `run_batch`, `PipelineConfigError`, `batch_result_to_json`, `merge_parsed_metadata`) | `test_pipeline.py`: **11 passed** (`results/M2-062/test_log.txt`): ordering/isolation, stage timings, progress callback, prefetch concurrency isolation, config redaction, optional gap/summarizer seams, metadata merge preserving retrieval IDs, input validation. Integration scenarios 1/2/3/4/5 + live GROBID passed. `results/M2-062/pipeline_integration_evidence.json`: all 6 offline check groups `true`, `live_grobid_scenario1="completed"`. | `results/M2-062/*`; `results/M2-070/scenario*.json` | **TESTED** (not VALIDATED) | Optional M2-060 gap engine / M2-061 legacy adapter not implemented (`run_gap_engine=true` / `summarizers` raise `PipelineConfigError` in batch or structured 501 at API). Live Semantic Scholar search/graph HTTP calls mocked in e2e due to HTTP 429. |
| **M2-063** M2 API endpoints | `src/csmc07/api/{__init__,errors,main,routes_papers,routes_search,routes_batch,routes_legacy}.py`; `scripts/export_openapi.py`; `docs/openapi.json` | `tests/api/test_api.py`: **20 passed** (`results/M2-063/test_log.txt`), covering every route, invalid upload, provider failure → 502, unknown paper → 404, analyze parse-status/501s, links, legacy validation+501, background batch, exports, CORS/validation, and INT-043 non-API import guard. Demo `api_examples.json`: **21** request/response examples with status counts `{200:7, 202:1, 400:3, 404:3, 422:2, 501:4, 502:1}`, all error bodies matching `{error:{code,message,paper_id?}}`. OpenAPI 3.1.0: **11 paths / 11 operations / 29 schemas**, exported file matches `create_app().openapi()` (`openapi_summary.json`: `exported_matches_app=true`). | `results/M2-063/*`; `docs/openapi.json`; integration scenarios | **TESTED** (not VALIDATED) | Optional M2-060/061 and M3 summarizers return structured 501s by design. `/papers/{id}/analyze` with defaults returns parse/status-only 200 with explicit error; no gap/summary output claimed. `POST /papers/fetch-pdf` intentionally requires `pdf_url` (400 `NO_PDF_URL`). |
| **M2-070** Integration tests + evidence report | `tests/integration/test_m2_end_to_end.py`; `scripts/demo_m2.py`; `docs/M2_COMPLETION_REPORT.md`; `results/M2-070/*` | Offline e2e `-m "not grobid"`: **5 passed** (`results/M2-070/integration_offline_test_log.txt`). Live GROBID e2e `-m grobid`: **2 passed** (`results/M2-070/integration_grobid_test_log.txt`). Full suite: **498 passed** (`results/M2-070/full_test_log.txt`). Demo generated all 11 evidence JSONs (`results/M2-070/demo_results.json`; `demo_console.txt`). | `results/M2-070/*`; `results/M2-062/pipeline_integration_evidence.json`; `results/M2-063/*` | **TESTED** (not VALIDATED / ACCEPTED) | Live Semantic Scholar search/graph rate-limited (429, no API key); human gold unsigned; M2-030 official harness/report absent; M2-031 stock CoreRecipe/full 30-PDF run blocked; optional M2-060/061 absent; owner decisions in §8 unresolved. |
| **M2-010** PDF intake (related) | `src/csmc07/ingestion/{validate,store}.py` | 15/15 robustness cases pass (`results/VALIDATION/phase2/ingestion_robustness.json`); `test_ingestion.py`: **14 passed** including concurrent identical-ingest thread-safety regression (`results/M2-010/test_log_concurrency_fix.txt`); API mixed upload passes. | `results/VALIDATION/phase2/ingestion_robustness.json`; `results/M2-010/test_log_concurrency_fix.txt`; `scenario2_upload_batch_embeddings.json` | **TESTED** | None for M2 scope (concurrent identical-ingest `os.replace` race fixed by per-path locking + retry). |
| **M2-021 / M2-023 / M2-024** Parsers/router (related) | `src/csmc07/parsing/{pymupdf_parser,tei,grobid,router}.py` | PyMuPDF 30/30 ok, 0 missing metadata, 0 leaks, 1,340/1,340 `b<id>` markers; GROBID 30/30 schema valid, 1,800/1,800 markers, 1/30 reference leak, no paragraph bbox coords; router fallback/forced tests pass; live GROBID 30/30 and e2e 2/2 pass. | `results/VALIDATION/phase2/realpdf_{pymupdf,grobid}.json`; `results/M2-070/{grobid_live,scenario1_grobid_realpdfs,scenario3_grobid_fallback}.json` | **TESTED** (provisional quality) | Human gold (`results/VALIDATION/phase2/heading_review_*`) unsigned; parser quality not VALIDATED; residual GROBID leak and missing paragraph coords documented. |
| **M2-022** GROBID service (related) | `docker/docker-compose.grobid.yml`; `src/csmc07/parsing/grobid.py`; `docs/GROBID_SETUP.md` | Live client/unit tests pass; live 30-PDF rerun 30/30 ok; container `/api/version` = `0.8.2-SNAPSHOT` under digest-pinned `grobid/grobid:0.8.1@sha256:201340c6…ff6c`. | `results/M2-022/{image_version_evidence.json,version_evidence.md}`; `results/VALIDATION/phase2/realpdf_grobid.json` | **TESTED** | Runtime version `0.8.2-SNAPSHOT` is upstream image packaging, recorded not hidden. Live tests require local Docker container. |
| **M2-030** Parser evaluation harness/report (related) | Provisional comparison artefacts only (`results/VALIDATION/phase2/parser_comparison.{json,md}`, `results/VALIDATION/reports/M2_REMEDIATION_REPORT.md`) | Provisional comparison generated; no official `evaluation/parser_eval.py`, `scripts/run_parser_eval.py`, `results/M2-030/*`, `docs/M2_PARSER_COMPARISON_REPORT.md` or manual ratings template. | `results/VALIDATION/phase2/parser_comparison.{json,md}`; `results/VALIDATION/phase2/HEADING_REVIEW_README.md` | **IMPLEMENTED / PARTIAL** | Official harness/report artefacts absent; M2-011 human gold absent (`human_verified=false`); manual readability ratings "not yet rated". |
| **M2-031** Papermage adapter (related, mandatory) | `src/csmc07/parsing/papermage_parser.py`; isolated pinned env | 8 unit tests pass; VILA 4/4 ok on the 4-reference-PDF subset (169/169 `b<id>` markers, 0 leaks, provisional section-split 0.9074); same-subset comparison with PyMuPDF/GROBID. | `results/VALIDATION/phase2/papermage_vila_results.json`; `parser_comparison.{json,md}`; `tests/unit/test_papermage_parser.py` | **IMPLEMENTED / PARTIAL** | Documented deviation: heuristic row-grouping `blocks` instead of dead stock `CoreRecipe` (owner decision required); full 30-PDF VILA run not done (CPU cost). |
| **M2-040–M2-046** Retrieval/links (related) | `src/csmc07/retrieval/` | 80 unit tests pass; dedup 50 pairs P=R=1.0; PDF fetch 10/10; links 9/10 papers OK, 333/435 refs matched (76.6%), 427 refs / 16 citations; scenario 4 persisted links. | `docs/M2_RETRIEVAL_REPORT.md`; `results/M2-040..M2-046`; `results/M2-070/scenario4_links.json` | **IMPLEMENTED / TESTED** | Live `/paper/search` HTTP 429 and no API key; M2-044 live metrics/manual P@10 blank; live citation calls partly 429. |
| **M2-060 / M2-061** Optional bridge | None (optional, not in official M2) | Not implemented; explicit `GAP_ANALYSIS_UNAVAILABLE`, `PipelineConfigError`, structured 501s; `/api/v0/analyze` validates upload before 501. | `results/M2-063/api_examples.json`; `scenario2_upload_batch_embeddings.json`; `tests/api/test_api.py` | **NOT IMPLEMENTED (optional)** | Owner decision whether optional bridge is required; legacy shape contract test against `Pavan/Connections with members.txt` not executed. |

---

## 4. End-to-end scenario evidence (M2-070)

All scenario JSONs were produced by `scripts/demo_m2.py` using temporary databases/PDF caches under the OS temp directory; only JSON evidence remains in `results/`.

| Scenario | Live vs mocked boundary | Actual result | Evidence |
|---|---|---|---|
| **1 offline** — topic query → dedup → select 3 → fetch/ingest → parse → analyze | Semantic Scholar `/paper/search` and PDF URLs mocked with `respx`; real code: `/search` persistence, ingestion validation, PyMuPDF parse, chunking, batch API | 4 provider rows (3 manifest arXiv + 1 weak-title duplicate) → **3** deduped results, **1** `merge_events`; 3/3 papers fetched (synthetic PDF bytes via mocked URLs), 3/3 parsed `pymupdf/ok` (4 sections / 2 refs / 4 chunks each, **12 chunks** total); analyze returns 200 parse/status-only with explicit `GAP_ANALYSIS_UNAVAILABLE`; summarizer request 501. | `results/M2-070/scenario1_offline_search.json` |
| **1 live GROBID + real PDFs** — same flow on real manifest PDFs `2601.04377`, `2601.07939`, `2602.08709` | Search + PDF HTTP transport mocked with `respx` (real local PDF bytes served); **live GROBID 0.8.2-SNAPSHOT parse + chunking** | 3/3 papers ok, 0 failures: 32/15/15 sections, 86/42/25 references, **127 chunks** total; token maxima 250/256/254 ≤ 256; titles preserved from parsed metadata; timings recorded (e.g. 24.1 s for the 31-page PDF). | `results/M2-070/scenario1_grobid_realpdfs.json` |
| **2 upload + embeddings + retrieval** — 2 valid PDFs + 1 invalid (`notes.txt`) | Real FastAPI/TestClient, real PyMuPDF, real MiniLM on CPU (`USE_TF=0`), real SQLite | Upload: 2 valid (`ok=true`) + 1 invalid (`NOT_PDF`), 2 distinct IDs. Parsed 4 sections/2 refs and 1 section/0 refs (the `two_column` fixture has no detected title heading so parsed title falls back to stored `paper_id`). Batch: **5 chunks** (4+1), **5 persisted embeddings** (dim **384**, norms ≈1.0), cache hit matches stored vector; cosine retrieval top-1 score **0.462849** on chunk `p_579f7f3af5a5:pymupdf:2` (Method) containing "missing human evaluation"; 8 `StageTiming` rows across `ingest/parse/chunk/other`; `config_snapshot` redacts `s2_api_key` to `***` and export contains no secret; health ok; JSON+MD exports; invalid export format 400 `INVALID_FORMAT`; links not computed 404 `LINKS_NOT_FOUND`. | `results/M2-070/scenario2_upload_batch_embeddings.json` |
| **3 GROBID unreachable → fallback** | Reproducible unreachable GROBID URL `http://127.0.0.1:9` (container not stopped mid-run; this is stated in the evidence) | `/health`: `grobid=false`; `auto` parse returns 200 with `pymupdf`, `status="fallback"`, `fallback_from="grobid"`, error `GROBID timeout after 1.0s`; forced `grobid` returns **422 `PARSE_FAILED`** (no silent fallback); batch with `auto` persists 4 chunks and `status="fallback"`. | `results/M2-070/scenario3_grobid_fallback.json` |
| **4 related-paper links** | S2 search/references/citations endpoints mocked with `respx`; real resolution, cross-check, persistence, API route | `links.status="OK"`, `s2_paper_id="s2-root"`, `matched_by="title"`, `n_parsed_refs=2`, `n_matched_refs=1`; reference "A Study of Transformers" has `source="both"`, `parsed_ref_id="b0"`; S2-only ref `source="s2"`; 1 citation (`is_influential=true`); persisted `paper_links` row; 1 call each to search/references/citations. | `results/M2-070/scenario4_links.json` |
| **5 failure isolation** | Real pipeline + repo; corrupt/blank/missing/licence-blocked inputs | Pipeline: 1 valid paper succeeds (4 chunks), **4** isolated failures — `p_1515c00c5fa7: CORRUPT`, `p_ccac6254fcd7: PARSE_FAILED: NO_TEXT_LAYER`, `input:3: NOT_FOUND`, `p_bc1507528c3c: LICENCE_BLOCKED`; progress `1..5`, statuses `ok, failed×4`; run persisted `completed`. API batch with unknown ID returns completed with `failures={"p_ffffffffffff": "PAPER_NOT_FOUND"}` and the valid paper in `papers`. | `results/M2-070/scenario5_failure_isolation.json` |
| **GROBID live probe** | Live GROBID on synthetic PDF | Forced parse ok: 2 sections, 2 references, 2 `b<id>` citation markers, `metadata.provider="parsed"`; batch chunking produced 2 chunks (45–118 tokens). | `results/M2-070/grobid_live.json` |
| **Live Semantic Scholar attempt** | Real HTTP call to configured S2 base URL, no API key, no retries, 10 s timeout | Outcome `error`, `ProviderError`, HTTP **429**, recorded honestly; no secret written. | `results/M2-070/live_s2_attempt.json` |
| **API examples** | Real FastAPI TestClient (502 example simulated S2 503 via `respx`) | 21 examples; status counts `{200:7, 202:1, 400:3, 404:3, 422:2, 501:4, 502:1}`; every error body matches the error envelope; table counts recorded. | `results/M2-063/api_examples.json` |
| **OpenAPI parity** | Exported `docs/openapi.json` vs `create_app().openapi()` | OpenAPI 3.1.0; 11 paths / 11 operations / 29 schemas; `exported_matches_app=true`; no path/method/schema differences. | `results/M2-063/openapi_summary.json` |
| **Pipeline integration evidence** | Aggregated checks from scenarios 1–5 | All 6 offline checks `passed=true`; `live_grobid_scenario1.status="completed"`, `passed=true`. | `results/M2-062/pipeline_integration_evidence.json` |

### Batch API behavior delivered (M2-063)

- `GET /health` → `{status, grobid, models_loaded}` (lazy model tracking).
- `POST /papers/upload` → per-file `list[IngestResult]`; accepts multipart `files[]` and compatibility `files`; missing files → 400 `NO_FILES`.
- `POST /search` → deduped `{results, errors}` persisted to papers/merge events; provider failure → 502 `PROVIDER_ERROR`; invalid year range → 422 `INVALID_YEAR_RANGE`.
- `POST /papers/fetch-pdf` → requires `pdf_url` (400 `NO_PDF_URL`); licence guard deny-by-default (`LICENCE_BLOCKED`).
- `POST /papers/{paper_id}/parse` → `ParsedPaper`; unknown ID 404 `PAPER_NOT_FOUND`; forced GROBID failure 422 `PARSE_FAILED`; `auto` falls back with `status="fallback"`.
- `GET /papers/{paper_id}/links` → persisted `PaperLinks`; not computed → 404 `LINKS_NOT_FOUND`.
- `POST /papers/{paper_id}/analyze` → 200 parse/status-only `PaperAnalysis` with `gap_analysis=null`, `summaries=[]`, explicit error; `summarizers` or `run_gap_engine=true` → 501 `SUMMARIZERS_NOT_IMPLEMENTED` / `GAP_ENGINE_NOT_IMPLEMENTED`.
- `POST /batch` → 202 `{run_id}`; background task persisted in `runs` table; gap engine/summarizers → 501; invalid body → 422 `VALIDATION_ERROR`; `GET /batch/{run_id}` → run status + `BatchResult` when done; unknown run 404 `RUN_NOT_FOUND`.
- `GET /batch/{run_id}/export?format=json|md` → attachment; any other format → 400 `INVALID_FORMAT`; config snapshot redacts secrets.
- `POST /api/v0/analyze` → accepts `file`/`files`/`files[]`, validates and stores the PDF, then returns structured 501 `LEGACY_ANALYZER_UNAVAILABLE` (M2-061 optional converter not implemented); invalid file → 422 `INVALID_PDF`; empty → 400 `NO_FILES`.
- All errors use `{"error": {"code": str, "message": str, "paper_id"?: str}}`; CORS configured from `Settings.api_cors_origins`; `/docs` served by FastAPI; `src/csmc07/` outside `api/` does not import FastAPI/Starlette/Streamlit (enforced by test).

---

## 5. Contract decisions and documented deviations

1. **Citation-marker contract:** canonical `DATA_AND_API_CONTRACTS.md` is implemented at source: `metadata.provider="parsed"` for parser output, `Paragraph.citation_markers` are resolved `b<n>` reference IDs, and `CitationContext.marker` stores the raw display marker plus optional `ref_id`. This supersedes the older M2-021 wording that stored raw markers in `citation_markers` (recorded in `CHANGELOG.md` and `results/VALIDATION/reports/M2_REMEDIATION_REPORT.md`).
2. **GROBID image version:** deployment pins `grobid/grobid:0.8.1@sha256:201340c6…ff6c`; the official image ships `0.8.2-SNAPSHOT` jars, so `ParserInfo.version` and evidence record `0.8.2-SNAPSHOT`. Upstream packaging detail, not local drift.
3. **Papermage deviation:** VILA predictor (`allenai/ivila-row-layoutlm-finetuned-s2vl-v2`) in an isolated pinned env with a deterministic heuristic row-grouping `blocks` layer in place of the unavailable PubLayNet `CoreRecipe` block model; evaluated on the 4-reference-PDF subset only. This is **not stock Papermage `CoreRecipe`** and is flagged for owner decision.
4. **Chunking/embeddings:** section-bounded, paragraph-packed chunks; oversize-paragraph sentence → word → char fallback; stable `chunk_id=f"{paper_id}:{parser}:{seq}"`; default tokenizer `sentence-transformers/all-MiniLM-L6-v2`, default embedding model `all-MiniLM-L6-v2`; lazy model loading; cache keyed `(sha1(text), model)`; embeddings computed only when requested.
5. **Storage:** SQLite default; SQLAlchemy URL via `Settings.database_url` / `CSMC07_DATABASE_URL`; JSON columns preserve Pydantic round-trips; chunk replacement deletes dependent `chunk_embeddings` (FK cascade plus explicit delete).
6. **Batch defaults:** `chunk=True`, `embed_chunks=False`, `run_links=False`, `run_gap_engine=False`; API/batch options requesting missing seams return `PipelineConfigError` (batch tool) or structured 501 (API). `config_snapshot` and exports redact `s2_api_key`.
7. **API compatibility:** both `files[]` and `files` are accepted for upload; legacy `/api/v0/analyze` accepts `file`/`files`/`files[]`; exports support `json`/`md` only; `/papers/fetch-pdf` needs `pdf_url`.
8. **M1-011 card regeneration:** adding M2 settings to `config/settings.yaml` changed a tracked input of the deterministic `limitgen` data card. Cards/summary were regenerated (`m1/data_cards/limitgen.md`, `results/M1-011/cards_summary.json`), pinned hashes updated in `tests/unit/test_data_cards.py` and `m1/reports/M1_CLOSURE.md`, and M1 closure re-verified 15/15. No M1 dataset content or frozen protocol changed.
9. **Concurrent PDF storage:** `store_pdf` serializes writes per destination path with a process-local lock and retries transient Windows sharing violations, accepting already-identical stored bytes. This fixes a Windows `os.replace` race exposed by prefetch threads ingesting identical bytes; regression test `test_concurrent_identical_ingest_is_thread_safe` added.

---

## 6. Limitations and honest caveats

- **Live Semantic Scholar is rate-limited:** no `SEMANTIC_SCHOLAR_API_KEY` is configured; live `/paper/search` returned HTTP 429 (`live_s2_attempt.json`). E2E search and graph HTTP boundaries are mocked with `respx`; live reference/citation partial success from the earlier retrieval run is recorded in `docs/M2_RETRIEVAL_REPORT.md`. M2-044 live metrics and human P@10 remain blank/null.
- **Mocks are boundaries, not fake components:** mocked parts are limited to S2 `/paper/search` + S2 graph endpoints + PDF URL transport (serving either synthetic bytes or real local manifest PDF bytes). Ingestion, storage, parsing (PyMuPDF/live GROBID), chunking, real MiniLM embeddings, retrieval cosine scan, dedup, links cross-check, batch pipeline and API are real code in the e2e runs.
- **Synthetic fixture vs real corpus:** scenarios 2/3/4/5 use generated fixture PDFs (`tests/fixtures/make_test_pdfs.py`) for deterministic failure and embedding tests; scenario 1 live GROBID uses three real manifest PDFs under ignored `data/corpus_pdfs/`. The `two_column` fixture has no detectable title heading, so its parsed title falls back to the stored `paper_id` — asserted explicitly.
- **Parser quality is provisional:** human gold (M2-011) is absent; heading gold in the review pack is PDF-outline-derived and `human_verified=false`; all parser metrics carry `provisional` labels. GROBID has 1/30 residual reference leak and no paragraph bbox coordinates; VILA subset has observed artifacts and is not stock CoreRecipe.
- **Retrieval vector search:** scenario 2 retrieval is an in-process cosine scan over persisted chunk embeddings, not a FAISS/BM25 index (M7 scope).
- **Analyze endpoint:** default analyze is parse/status only; it does not produce gaps or summaries. Optional M2-060/M2-061 and M3 summarizers are absent and return explicit errors/501s.
- **Optional PostgreSQL smoke:** not executed (no server); URL override supported and covered by SQLite-URL tests. `psycopg2` is present.
- **Harmless warnings seen in logs:** PyMuPDF `fitz` deprecation warning and tokenizer sequence-length warning during chunking (chunk length is measured in tokens, not the tokenizer's 512 model max); neither indicates a failure.

---

## 7. Full test suite recorded result

Command (from repo root, with `USE_TF=0` and `TF_CPP_MIN_LOG_LEVEL=3`):

```
python -m pytest tests/unit tests/api tests/integration tests/characterization -v -o addopts=""
```

Result: **498 passed** (496 previous + 1 INT-043 import-guard test + 1 concurrent-ingest regression test); no failures, no skips while GROBID is running locally. Log: `results/M2-070/full_test_log.txt`.

Targeted logs:

| Suite | Result | Log |
|---|---|---|
| `tests/unit/test_chunking.py` + `test_embeddings.py` | 10 + 8 = **18 passed** | `results/M2-047/test_log.txt` |
| `tests/unit/test_storage.py` | **12 passed** | `results/M2-050/test_log.txt` |
| `tests/unit/test_pipeline.py` | **11 passed** | `results/M2-062/test_log.txt` |
| `tests/api/test_api.py` | **20 passed** | `results/M2-063/test_log.txt` |
| `tests/integration/test_m2_end_to_end.py -m "not grobid"` | **5 passed** | `results/M2-070/integration_offline_test_log.txt` |
| `tests/integration/test_m2_end_to_end.py -m grobid` | **2 passed** | `results/M2-070/integration_grobid_test_log.txt` |
| Full suite | **498 passed** | `results/M2-070/full_test_log.txt` |
| M1 closure verifier | **15/15 checks pass** | `results/M1-008/closure_validation.json`, `verification_console.txt` |
| M1-011 data cards `--check` | **6 cards, 27 invariants passed** | `results/M1-011/check_console.txt`, `cards_summary.json` |

Reproduction:

```
$env:USE_TF="0"; $env:TF_CPP_MIN_LOG_LEVEL="3"
python scripts/init_db.py --database-url sqlite:///./tmp_m2.sqlite
python scripts/export_openapi.py
python -m pytest tests/unit tests/api -q -o addopts=""
python -m pytest tests/integration/test_m2_end_to_end.py -q -o addopts="" -m "not grobid"
python -m pytest tests/integration/test_m2_end_to_end.py -q -o addopts="" -m grobid   # needs local GROBID + data/corpus_pdfs
python scripts/demo_m2.py
python m1/scripts/make_data_cards.py --check --summary results/M1-011/cards_summary.json
python m1/scripts/check_m1_closure.py
```

---

## 8. Blockers and owner decisions required

| # | Decision / blocker | Impact on M2 | Current honest state |
|---|---|---|---|
| 1 | **Approve or reject Papermage VILA heuristic row-grouping deviation** vs stock Papermage `CoreRecipe` (dead PubLayNet URL + Windows `iopath` bug) and the 4-PDF subset run | Determines whether M2-031 is accepted and whether the full 30-PDF VILA run (CPU ~10–20 s/page, estimated ~110 min) is required | Adapter implemented and 4-PDF subset tested; documented deviation; no acceptance claimed |
| 2 | **Dataset licences / usage approvals** (M1 registry 5 UNKNOWN datasets, shortlist approval, etc.) | Not an M2 code blocker, but affects later M3 dataset activation | Fail-closed; no content downloaded; approvals pending |
| 3 | **Semantic Scholar API limitations / API key** (live `/paper/search` and some `/citations` return 429 unauthenticated) | Live retrieval metrics (M2-044), live search demonstration, and removal of e2e S2 mocks | Live attempt recorded (429); e2e mocks documented as boundaries; M2-044 live numbers `null`, manual P@10 blank |
| 4 | **Human verification of parser quality / heading gold** (M2-011, M2-030 manual ratings) | Provisional parser metrics cannot become VALIDATED; M2-030 acceptance only partially met | Heading review pack built with blank reviewer fields; `human_verified=false`; official M2-030 harness/report absent |
| 5 | **GPU / compute budget and M3 protocol changes** (Q-09/Q-10 etc.) | M3 summarizers/training and `/api/v0/analyze` legacy output not started; M3 protocol frozen | No M3 code/training; structured 501s; frozen M1 protocol untouched |
| 6 | **Optional M2-060 gap-engine bridge / M2-061 legacy converter** (not in official M2) | Determines whether `/papers/{id}/analyze` and `/api/v0/analyze` must produce gap/legacy output instead of parse-status / 501 | Not implemented (optional); explicit errors/501s; no fabricated output |

**Other open notes:** PostgreSQL smoke test optional and not run; Alembic optional not used; local GROBID Docker container is required for live GROBID tests/demo.

---

## 9. Evidence index

- **M2-047:** `results/M2-047/{env.json,test_log.txt,real_chunk_embed.json,real_chunk_embed_console.txt}`
- **M2-050:** `results/M2-050/{env.json,test_log.txt,init_db_output.json,storage_verification.json}`
- **M2-062:** `results/M2-062/{env.json,test_log.txt,pipeline_integration_evidence.json}`
- **M2-063:** `results/M2-063/{env.json,test_log.txt,api_examples.json,openapi_summary.json}`, `docs/openapi.json`, `scripts/export_openapi.py`
- **M2-070:** `results/M2-070/{env.json,demo_results.json,demo_console.txt,full_test_log.txt,integration_offline_test_log.txt,integration_grobid_test_log.txt,scenario1_offline_search.json,scenario1_grobid_realpdfs.json,scenario2_upload_batch_embeddings.json,scenario3_grobid_fallback.json,scenario4_links.json,scenario5_failure_isolation.json,grobid_live.json,live_s2_attempt.json}`
- **Related M2 retrieval / remediation / validation:** `docs/M2_RETRIEVAL_REPORT.md`; `results/VALIDATION/reports/M2_REMEDIATION_REPORT.md`; `results/VALIDATION/phase2/{parser_comparison.json,parser_comparison.md,realpdf_pymupdf.json,realpdf_grobid.json,papermage_vila_results.json,heading_review_pack.json,HEADING_REVIEW_README.md,ingestion_robustness.json}`; `results/M2-040..M2-046`
- **M1 reconciliation after `config/settings.yaml` update:** `results/M1-011/{cards_summary.json,generate_console.txt,check_console.txt}`, `m1/data_cards/limitgen.md`, `results/M1-008/{closure_validation.json,verification_console.txt}`
- **Implementation:** `src/csmc07/{pipeline.py,config.py,schemas.py,parsing/chunking.py,parsing/papermage_parser.py,analysis/embeddings.py,storage/,api/,retrieval/}`; `scripts/{init_db.py,export_openapi.py,demo_m2.py}`; tests under `tests/{unit,api,integration,characterization}/`.
