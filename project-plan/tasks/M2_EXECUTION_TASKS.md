# M2_EXECUTION_TASKS.md — PDF parsing & related-paper retrieval

> **REVISED 2026-12-18 against the official plan (`docs/OFFICIAL_MODULE_PLAN.md`):** official M2 = 2.1 GROBID sections+references · **2.2 papermage comparison (MANDATORY → M2-031 is now mandatory)** · **2.3 Semantic Scholar citations and references (new tasks M2-045, M2-046)**. Official metric: **section-split accuracy** (added to M2-030). Official deliverable: **parsed papers with related-paper links**. Gap-engine integration (M2-060, M2-061) is **not** in official M2 (belongs to M5/M6) → now **OPTIONAL bridge**; M2-062 runs without it (flag `run_gap_engine=false` by default).

Source of requirements: official plan + handover §2.3, §6–§8, §10 (M2-A…E). Contracts: `docs/DATA_AND_API_CONTRACTS.md`. Algorithms: `research/ALGORITHM_SELECTION.md`.

**Common DoD:** code in `src/csmc07/...` with type hints/docstrings · unit tests pass (`pytest -q`) · evidence in `results/<ID>/` · `STATUS.md` updated · no edits to `Pavan/` or `Gnana Prasuna/` · commit `"<ID>: ..."`.

Task template fields abbreviated: **Obj / Why / Inspect / Create-Modify / Interfaces / Steps / Errors / Tests / Deliver / Accept / Depends**.

---
## M2-001 — Scaffold, config, schemas, CI
- **Obj:** Create the package layout (SYSTEM_ARCHITECTURE §2), `pyproject.toml`, `requirements.txt` (+ `requirements.lock` via `pip freeze` after install), `config/settings.yaml`, `src/csmc07/{config,schemas,protocols}.py`, `tests/`, `.github/workflows/ci.yml` (pytest + ruff), `.gitignore` (data/, .env, results/**/raw large files), `.env.example`, `STATUS.md`.
- **Why:** Shared interfaces must be frozen before parallel work (INTEGRATION_STRATEGY §1).
- **Inspect:** repo root layout, existing requirements if any (INT-000 output).
- **Interfaces:** implement every Pydantic model in DATA_AND_API_CONTRACTS §1 exactly; `Settings` loaded from YAML + env (pydantic-settings) with keys: `grobid_url`, `s2_api_key`, `max_pdf_mb=50`, `parser_quality{min_sections=3,min_chars=3000}`, `paths{data,cache,results}`, `seed=42`.
- **Steps:** (1) create layout; (2) write models; (3) JSON-schema export script `scripts/export_schemas.py` → `docs/schemas/*.json`; (4) round-trip tests (model → json → model); (5) CI.
- **Errors:** invalid config → clear `ConfigError`.
- **Tests:** `tests/unit/test_schemas.py` (valid/invalid samples for each model; enums enforced; `paper_id` format).
- **Accept:** `pip install -e .` OK on clean venv; `pytest` green; schemas JSON exported; CHANGELOG created with `schemas v1`.
- **Depends:** INT-000.

## M2-002 — Legacy snapshot + characterisation tests
- **Obj:** Preserve current behaviour of `Pavan/gap_engine.py` before any refactor.
- **Create:** `legacy/gap_engine.py` (verbatim copy + header comment with source commit), `tests/characterization/test_legacy_gap_engine.py`, `tests/fixtures/pdfs/*` (≥3 small PDFs, licence OK; may use the 4 reference papers if licence permits local test use), `tests/fixtures/golden/legacy_{name}.json`.
- **Steps:** install legacy deps (PyMuPDF, spaCy `en_core_web_sm`, sentence-transformers, scikit-learn); run legacy engine on fixtures with seed set; save outputs as golden; write test comparing structure (keys, lengths ≤ limits) and exact sentences (allow score tolerance 1e-4). Document exact versions in `results/M2-002/env.json`.
- **Errors:** if legacy cannot run (missing model, crash) → record crash in `results/M2-002/legacy_failures.md`, mark audit row `REPLACE/CORRECT`; do not patch legacy silently.
- **Accept:** golden files exist; test passes against the copy; discrepancies versus handover claims (e.g., SciBERT) logged in `docs/EXISTING_IMPLEMENTATION_AUDIT.md`.
- **Depends:** M2-001.

## M2-010 — PDF intake & validation (M2-A)
- **Create:** `ingestion/validate.py`, `ingestion/store.py`.
- **Interfaces:** `ingest_pdf(source: str|bytes, filename: str|None=None, settings) -> IngestResult`.
- **Steps:** (1) accept path or bytes; (2) extension `.pdf` (case-insens.) OR magic bytes `%PDF-` at offset ≤ 1024 (magic bytes are authoritative; mismatch extension only warns); (3) size ≤ `max_pdf_mb` else `TOO_LARGE`; (4) open with PyMuPDF: failure → `CORRUPT`; `doc.needs_pass` → `ENCRYPTED`; `page_count==0` → `CORRUPT`; (5) SHA-256 of bytes; (6) `paper_id = "p_"+sha256[:12]` for uploads (content-addressed → same file same id); for retrieved metadata-only records `paper_id` = hash of canonical key (M2-042) and PDF later linked by `link_pdf(paper_id, ingest_result)`; (7) copy to `data/pdfs/{paper_id}.pdf` (atomic write; skip if exists with same hash); (8) return `IngestResult`.
- **Errors:** never raise to caller for bad input; return `ok=False,error=code`.
- **Tests:** valid PDF; renamed non-PDF; truncated PDF; encrypted PDF (create with PyMuPDF); empty file; >limit (use small configured limit); duplicate upload idempotent; two valid PDFs batch.
- **Accept:** handover M2-A acceptance: multiple valid PDFs accepted; invalid ones fail gracefully with codes.
- **Depends:** M2-001.

## M2-011 — Representative PDF test set with manual ground truth
- **Create:** `tests/parser_testset/{pdfs,gold}/`, `tests/parser_testset/README.md`, `gold/<id>.json` (title, authors[], abstract, headings[], reference_count, sampled_reference_titles[10], notes).
- **Selection:** ≥ 10 (target 15) from `m1/data/corpus_manifest.csv` flagged `in_parser_testset`, covering: single/double column; arXiv + publisher; tables/equations heavy; one low-quality/scan-like; the 4 repo reference PDFs. Only licence-OK files committed; others referenced by manifest + fetch script.
- **Steps:** auto-prefill gold from GROBID output? **No** — avoids circularity; prefill from the arXiv/S2 API metadata for title/authors/abstract, then human-correct headings/reference counts by opening PDFs. Mark `gold_status: needs_human_review` for fields not manually checked.
- **Accept:** ≥ 10 PDFs; every gold file has all fields; human-verified flag set only by a human (leave `false` otherwise and list in report).
- **Depends:** M2-010, M1-005.

## M2-020 — Heading normaliser
- **Create:** `parsing/headings.py`: `normalize_heading(raw:str)->str|None` implementing DATA_AND_API_CONTRACTS §5 plus numbering strip (`^\d+(\.\d+)*\.?\s*`, roman numerals, `A.` lettering).
- **Tests:** ≥ 40 parametrised headings ("1 Introduction", "II. RELATED WORK", "5.2 Limitations and Future Work" → `limitations` (rule: contains both → `limitations`; documented), "Conclusions", "Acknowledgments" → `other`, "References" → `references` special token used by cutters).
- **Accept:** all tests pass; shared by both parsers.
- **Depends:** M2-001.

## M2-021 — PyMuPDF structured parser (fallback)
- **Create:** `parsing/pymupdf_parser.py` (class `PyMuPdfParser(PdfParser)`), `parsing/text_clean.py` (port unicode normalisation, de-hyphenation, whitespace logic from legacy; keep behaviour identical, tests prove it).
- **Interfaces:** `parse(pdf_path, paper_id)->ParsedPaper` with `parser=ParserInfo(name="pymupdf", version=fitz.__doc__ version)`.
- **Steps:** follow ALGORITHM_SELECTION §2. Title = largest-font text on page 1 (top 40% of page); authors/abstract best-effort (abstract = text after heading "Abstract" until next heading or first ~250 words; else None). Sections: split by detected headings; text before first heading → section "front". Paragraphs split on blank-line gaps/ block boundaries; each carries `page`. References: text after references heading parsed into `Reference(raw=...)` split on `[n]`/numbered/`\n` blocks; fields besides `raw` best-effort None. Citation markers: regex `\[(\d+(?:[,–-]\s*\d+)*)\]` and `(Author et al., YYYY)` stored as strings.
- **Errors:** per-page exception → skip page, append `errors`; zero text pages → `status="failed"`, error `"NO_TEXT_LAYER"` (scanned PDF; OCR out of scope).
- **Tests:** on parser test set: returns ≥1 section, `full_text` excludes references, page numbers in range; two-column fixture reading order test (first paragraph of intro precedes second column text); header/footer removal test; scanned fixture → NO_TEXT_LAYER.
- **Accept:** parses ≥ 90% of test set without crash; no exceptions escape.
- **Depends:** M2-020.

## M2-022 — GROBID service (Docker) + client
- **Create:** `docker/docker-compose.grobid.yml` (pinned image tag; port 8070; mem limit documented), `parsing/grobid.py::GrobidClient` (`is_alive()`, `version()`, `process_fulltext(pdf_path)->str TEI`), `scripts/start_grobid.sh`, `docs/GROBID_SETUP.md`.
- **Steps:** (1) choose image tag after checking Docker Hub/GROBID docs (record in `results/M2-022/versions.txt`); prefer CRF-only lightweight image if CPU/RAM constrained; (2) `POST /api/processFulltextDocument` multipart `input=<pdf>` with `consolidateHeader=0`, `consolidateCitations=0`, `segmentSentences=1`, `teiCoordinates=head`, `teiCoordinates=s`, `teiCoordinates=biblStruct`, `teiCoordinates=ref`; (3) handle HTTP 200 → TEI; 204 → no content (treat as failure); 503 → retry with `Retry-After`/backoff (max 3); timeout 120 s configurable; (4) `GET /api/version` for `ParserInfo.version`.
- **Errors:** connection refused → `GrobidUnavailable`; raise typed exceptions consumed by router.
- **Tests:** mocked HTTP (200/204/503/timeouts) unit tests; integration test marked `@pytest.mark.grobid` skipped if service down; live run saved TEI for ≥ 3 PDFs to `tests/fixtures/tei/`.
- **Accept:** TEI obtained for the 4 reference PDFs; failure modes covered by tests.
- **Depends:** M2-001. **Risk:** R1.

## M2-023 — TEI → ParsedPaper converter
- **Create:** `parsing/tei.py::tei_to_parsed(tei_xml:str, paper_id, pdf_path)->ParsedPaper`, `parsing/grobid_parser.py::GrobidParser(PdfParser)`.
- **Steps:** use `lxml`; XPaths per ALGORITHM_SELECTION §3; `Section.heading` from `<head>`, `heading_norm` via M2-020; nested `div` → flatten with heading path "A > B"; paragraph text = concatenated text of `<p>` incl. `<ref>` text; collect `ref[@type='bibr']/@target` → `citation_markers`; page from `coords="p,x,y,w,h;..."` first token of first coord; `Section.page_start/page_end` min/max; references from `biblStruct`: title (`analytic/title` or `monogr/title`), authors, year (`date/@when`), venue, DOI (`idno[@type='DOI']`); `ref_id` from `xml:id`. `full_text` = join of body paragraphs. Abstract may contain multiple `<p>`/`<div>`.
- **Errors:** missing parts → None/empty lists not exceptions; malformed XML → raise `TeiParseError` (router falls back).
- **Tests:** on saved TEI fixtures: title non-empty, ≥ 3 sections, references count > 0, marker→reference linkage ≥ 70% resolves (report actual), pages present when coords on.
- **Accept:** converter outputs validate against `ParsedPaper`; tests pass.
- **Depends:** M2-020, M2-022.

## M2-024 — Parser router with fallback + quality gate
- **Create:** `parsing/router.py::ParserRouter(parsers, settings)`, `parse(pdf_path, paper_id, prefer="auto")`.
- **Steps:** ALGORITHM_SELECTION §1; `prefer="pymupdf"|"grobid"` forces one (no fallback for forced grobid but returns `failed` status). Cache parsed JSON at `data/cache/parsed/{paper_id}.{parser}.json` keyed by (sha256, parser version); `force=True` bypasses. Log stage durations.
- **Tests:** GROBID mocked down → fallback status + both errors recorded; GROBID OK but poor (mock sections=1) → fallback; both fail → `status="failed"` result object not exception; cache hit test.
- **Accept:** handover Decision 3 failure principle satisfied; `ParserInfo` always populated.
- **Depends:** M2-021, M2-023.

## M2-030 — Parser evaluation harness and report (M2-C)
- **Create:** `evaluation/parser_eval.py`, `scripts/run_parser_eval.py`, `results/M2-030/{metrics.csv,per_paper.csv,raw/*.json}`, `docs/M2_PARSER_COMPARISON_REPORT.md`.
- **Steps:** run PyMuPDF and GROBID (and PaperMage if M2-031 done) over test set; compute metrics in TESTING plan §3.1; time each; manual 1–3 readability ratings entered via a CSV template `results/M2-030/manual_ratings_template.csv` (human fills); aggregate; write report with table, per-field winner, failure rate, limitations, final routing policy justification.
- **Rules:** report only numbers from the CSVs; if manual ratings absent, state "not yet rated".
- **Tests:** metric functions unit-tested on toy inputs (title match, F1, heading P/R).
- **Accept:** handover M2-C acceptance: report states which parser better for which fields and why the policy was chosen.
- **Depends:** M2-011, M2-024.

## M2-031 — papermage adapter + comparison (MANDATORY — official 2.2)
- **Create:** `parsing/papermage_parser.py` implementing `PdfParser`; extend M2-030 harness.
- **Steps:** check PaperMage's current install/docs first (heavy deps; may need extra models); map its Document layers (sections/paragraphs/bibliography) to `ParsedPaper`; same metrics.
- **Accept:** papermage appears as a third column in the report (same metrics incl. section-split accuracy) with failure notes. If it cannot be installed within a 1-day time-box, document exact errors and versions tried, run the comparison on whatever subset works, and flag the gap to the team (it is an official sub-module, do not silently drop it).
- **Depends:** M2-030.

## M2-040 — Semantic Scholar client
- **Create:** `retrieval/base.py` (`PaperSearchProvider` protocol already in `protocols.py`), `retrieval/http.py` (shared client: `httpx`, retry/backoff, disk cache), `retrieval/semantic_scholar.py::SemanticScholarProvider`.
- **Steps:** (1) **first read the live API docs** and record endpoint/fields/rate-limit info in `results/M2-040/api_notes.md`; (2) `search(query, limit, year_min=None)` → `GET /graph/v1/paper/search?query=...&limit=...&offset=...&fields=paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,citationCount,url` (paginate to `limit`, API per-page max per docs); (3) header `x-api-key` if configured; (4) retry on 429/5xx with exponential backoff + jitter, honour `Retry-After`, max 5; timeout 30 s; (5) cache raw JSON by hash of (url, params) with TTL 7 days; (6) convert to `PaperRecord` through M2-041 (call normaliser); preserve `provider="semantic_scholar"`, `retrieved_at=UTC now`.
- **Errors:** missing fields tolerated; partial pages returned with `errors`; total failure raises `ProviderError` (API layer returns structured error).
- **Tests:** `respx` fixtures: normal, missing abstract/DOI/openAccessPdf (null), 429 with Retry-After, 500 then success, malformed JSON, empty results; recorded real fixtures from one live run saved in `tests/fixtures/s2/`.
- **Accept:** live smoke run for 3 queries saved to `results/M2-040/`; no unhandled exceptions in tests.
- **Depends:** M2-001.

## M2-041 — Metadata normaliser
- **Create:** `retrieval/normalize.py`: `normalize_doi`, `normalize_arxiv_id`, `normalize_title`, `normalize_authors`, `canonical_key(record)`, `to_paper_record(provider, raw)`.
- **Rules:** DOI: lowercase, strip `https://doi.org/`, `doi:`, whitespace, trailing punctuation; arXiv: strip `arXiv:`, version `v\d+`, handle old-style ids `cs/0112017`; title: ALGORITHM_SELECTION §4; year int 1900–current+1 else None; empty strings → None; HTML entities unescaped; abstract whitespace collapsed.
- **Tests:** ≥ 30 parametrised cases incl. URL forms, case, versions, unicode, missing values.
- **Accept:** all pass; `paper_id` deterministic from `canonical_key`.
- **Depends:** M2-040 (field list), M2-001.

## M2-042 — Deduplicator
- **Create:** `retrieval/dedup.py::deduplicate(records)->(list[PaperRecord], list[MergeEvent])`.
- **Steps:** ALGORITHM_SELECTION §4 union-find; deterministic ordering; merge policy; `merged_from` populated; `MergeEvent{kept_id, merged_ids, reason}` logged.
- **Tests:** the 50-pair set (25 dup incl. arXiv vs DOI vs S2 id variants, preprint vs published with same title; 25 near-misses: same title different year ±5, "Part I/II", same title different authors); assertion on precision/recall computed, saved to `results/M2-042/dedup_eval.json` (do not hard-code expected numbers except: no false merge on the explicit near-miss "Part I/II" cases).
- **Accept:** handover Decision 5: records deduplicated by DOI/stable ID with fuzzy fallback; merge log produced.
- **Depends:** M2-041.

## M2-043 — Open-access PDF fetcher with licence guard
- **Create:** `retrieval/pdf_fetch.py::fetch_pdf(record, settings)->IngestResult`.
- **Steps:** candidate URLs in order: `record.pdf_url`; if `arxiv_id` → `https://arxiv.org/pdf/{id}`; polite delay (≥ 3 s between arXiv requests), custom User-Agent with contact email from settings; check `Content-Type` and magic bytes; size limit streaming; pass to `ingest_pdf`; guard: if `licences.is_use_permitted(paper, "local_processing")` is False (registry from M1-002) → return `ok=False,error="LICENCE_BLOCKED"`; **never** commit fetched PDFs (`data/` gitignored).
- **Errors:** HTML landing page instead of PDF → `NOT_PDF`; 403/404 → `UNAVAILABLE`; no URL → `NO_OA_PDF` (UI prompts user to upload).
- **Tests:** mocked responses for each case; magic-byte rejection.
- **Accept:** attempt on ≥ 10 papers from corpus manifest; success rate recorded (`results/M2-043/fetch_stats.json`).
- **Depends:** M2-042, M2-010, M1-002.

## M2-044 — Retrieval evaluation (sanity)
- **Create:** `scripts/run_retrieval_eval.py`, `results/M2-044/*`, `docs/M2_RETRIEVAL_REPORT.md`.
- **Steps:** TESTING plan §3.2: 10 queries from M1 topics; metrics counts/percentages; duplicate rate before/after; manual P@10 sheet for 5 queries (`manual_relevance_template.csv`, human fills); dedup eval from M2-042.
- **Accept:** report with numbers only from outputs; limitations section (API drift, single reviewer).
- **Depends:** M2-042.

## M2-050 — Storage layer
- **Create:** `storage/models.py` (SQLAlchemy 2: `papers`, `pdf_files`, `parsed_papers` (JSON column + parser fields), `analyses`, `runs`, `merge_events`), `storage/repo.py` (CRUD), Alembic optional.
- **Interfaces:** `Repo.upsert_paper(PaperRecord)`, `get_paper`, `save_parsed(ParsedPaper)`, `get_parsed(paper_id, parser?)`, `save_analysis`, `create_run/finish_run`.
- **Tests:** in-memory SQLite CRUD, upsert idempotency, JSON round-trip equals original model.
- **Accept:** schema creation script `scripts/init_db.py`; PostgreSQL URL accepted via settings (smoke-test OPTIONAL).
- **Depends:** M2-001.

## M2-060 — Gap-engine adapter (OPTIONAL bridge; not in official M2) (M2-E)
- **Obj:** Feed parsed content to the existing logic without rewriting its core.
- **Create:** `analysis/taxonomy.py` (anchors, 5 categories, recommendation templates, **copied from legacy verbatim**, with test that compares to legacy module constants), `analysis/embeddings.py` (lazy singleton `get_embedder(name)`), `analysis/gap_engine.py::GapEngine.analyze(paper:ParsedPaper)->GapAnalysis`.
- **Steps:**
  1. Port legacy functions (sentence filters, anchor similarity, threshold 0.28, keyword methodology pass, top-k limits 4 internal/3 returned, gap pool classification) preserving behaviour.
  2. Change input: iterate `paper.sections[*].paragraphs[*]`; run spaCy per paragraph; each sentence keeps `Evidence(paper_id, section_id, heading_norm, page, para_id, sentence)`.
  3. Exclude sections `references`/`front` boilerplate; do not re-strip references (parser already did).
  4. Score field renamed `similarity_score`; add `engine_version="0.1-legacy-port"`, `embedding_model`.
  5. **No behavioural improvements in this task** (thresholds etc. → BL-010). Add flag `legacy_mode=True`.
  6. Equivalence test: for fixtures parsed by PyMuPDF parser, selected sentences overlap ≥ X% with golden legacy outputs — report actual overlap in `results/M2-060/equivalence.md`; differences explained (paragraph vs flat text segmentation).
- **Errors:** empty paper → `GapAnalysis` with empty lists + warning; model load failure → raise `EngineUnavailable`.
- **Tests:** unit with tiny synthetic ParsedPaper; contract validation; provenance non-null for pages when parser provides them.
- **Accept:** engine runs on parsed output from both parsers; each extracted statement has evidence with paper_id and sentence; legacy output fields reproducible via M2-061.
- **Depends:** M2-002, M2-024.

## M2-061 — Legacy-shape converter (OPTIONAL bridge)
- **Create:** `analysis/legacy_adapter.py::to_legacy(GapAnalysis)->dict`.
- **Steps:** obtain exact sample JSON from `Pavan/Connections with members.txt`; mirror keys/types (lists of strings; gaps with category/statement/score/recommendation — confirm names); contract test uses the sample JSON's key set.
- **Accept:** `POST /api/v0/analyze` returns identical key set to the sample; frontend member confirms (human check noted in STATUS).
- **Depends:** M2-060.

## M2-062 — Batch pipeline with per-paper isolation
- **Create:** `pipeline.py::run_batch(inputs:list[PaperInput], options)->BatchResult`; `PaperInput` = `{paper_id|pdf_path|PaperRecord}`.
- **Steps:** per paper: ensure PDF (fetch/ingest) → parse (router) → analyze (engine) → save; wrap each stage in try/except producing `errors[]`; continue; stage timings logged; concurrency: sequential by default (CPU), `max_workers` config for I/O-bound fetch only; deterministic ordering; progress callback.
- **Tests:** batch of 5 with 1 corrupt, 1 NO_OA_PDF, 1 GROBID-fail → 3 successes, 2 failures reported; ordering stable; no exception escapes.
- **Accept:** handover M2-E acceptance: understandable per-paper results/errors.
- **Depends:** M2-043, M2-050 (M2-060 only if `run_gap_engine=true`). Also records related-paper links via M2-046 when enabled.

## M2-063 — API endpoints for M2
- **Create:** `api/main.py`, `api/routes_{papers,search,batch,legacy}.py` per DATA_AND_API_CONTRACTS §3 (M2 subset: health, upload, search, fetch-pdf, parse, analyze, batch, legacy analyze).
- **Steps:** FastAPI + Pydantic; CORS for configured frontend origin; background batch with run table; consistent error envelope; OpenAPI at `/docs`; export `docs/openapi.json` by script.
- **Tests:** TestClient for each route incl. invalid file upload, provider failure → 502 envelope, unknown paper → 404.
- **Accept:** all endpoints callable; OpenAPI exported.
- **Depends:** M2-062.

## M2-070 — M2 integration test + evidence report
- **Create:** `tests/integration/test_m2_end_to_end.py`, `scripts/demo_m2.py`, `results/M2-070/*`, `docs/M2_COMPLETION_REPORT.md`.
- **Steps:** scenario 1: topic query → dedup → select 3 → fetch/ingest → parse (GROBID) → analyze; scenario 2: upload 2 PDFs + 1 invalid; scenario 3: GROBID stopped → fallback; save all JSON outputs and logs; report checks every M2-A…E acceptance line from handover §8 with evidence links and honest limitations.
- **Accept:** each M2-A…E criterion marked Met/Partially/Not met with evidence; no unexecuted claims.
- **Depends:** M2-030, M2-044, M2-063.

## M2-080 — OpenAlex adapter (OPTIONAL)
Implement `retrieval/openalex.py` against the same protocol; abstract reconstruction from inverted index; dedup across providers; test with fixtures. **Gate:** only after M2-070 passes.

## M2-081 — BM25 / dense / RRF / cross-encoder retrieval (OPTIONAL)
Re-rank retrieved candidate abstracts for a query. BM25 (`rank_bm25`), dense (MiniLM), RRF `score=Σ 1/(k+rank_i)`, k=60, cross-encoder rerank top-30 (`cross-encoder/ms-marco-MiniLM-L-6-v2`). Evaluate vs plain S2 ordering on M2-044 relevance judgments. **Gate:** only after M2-070 and Tier-2 tasks.


---
# ADDENDUM (2026-12-18) — official-plan tasks

## Section-split accuracy (official metric) — add to M2-030
Define on the gold files of M2-011: `section_split_accuracy` = fraction of gold section headings (normalised by M2-020, fuzzy ≥ 90) that appear in the parser output **in the correct order**, plus (a) boundary accuracy: for each gold section, token-level F1 between gold and predicted section text (3 pages sampled manually), (b) heading precision/recall. Gold headings must be human-verified. Report per parser (PyMuPDF, GROBID, papermage). Math note for Review: state the formula in `m0/MATH_NOTES.md`.

## M2-045 — Semantic Scholar citations and references (official 2.3)
- **Create:** `retrieval/semantic_scholar_graph.py::get_references(paper_key, limit)`, `get_citations(paper_key, limit)`, `resolve_paper(parsed_or_record)->s2_paper_id`.
- **Steps:** (1) read the live API docs and the `semanticscholar` Python package docs; choose the package or raw `httpx` (the official plan names the `semanticscholar` library — use it if stable, wrap behind our interface; record versions); (2) resolve a paper to an S2 id by DOI (`DOI:`), arXiv (`ARXIV:`), else title search with fuzzy match ≥ 95 + year/author check (log `matched_by`); (3) endpoints `/paper/{id}/references` and `/paper/{id}/citations` with fields `paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,citationCount,isInfluential,contexts,intents` (⚠ verify availability), pagination, limit default 100; (4) normalise to `PaperRecord` through M2-041 and dedup (M2-042); (5) retry/cache as M2-040.
- **Errors:** unresolved paper → `links.status="UNRESOLVED"` (not an exception); API 404/429/5xx per M2-040 rules.
- **Tests:** respx fixtures (found by DOI, by arXiv, by title, not found, empty citations, pagination, 429).
- **Accept:** for ≥ 10 papers from the parser test set, references/citations retrieved; counts, resolution rate and failures recorded in `results/M2-045/`.
- **Depends:** M2-040, M2-041, M2-042.

## M2-046 — Related-paper links for parsed papers (official deliverable)
- **Create:** `retrieval/links.py::build_links(parsed:ParsedPaper)->PaperLinks` (schema in DATA_AND_API_CONTRACTS §1b), storage in `paper_links` table.
- **Steps:** (1) resolve parsed paper to S2 id (M2-045); (2) fetch references/citations from S2; (3) **cross-check against GROBID-extracted references**: match each parsed `Reference` to an S2 reference (DOI exact, else title fuzzy ≥ 90 + year) → `matched`, `unmatched_parsed`, `unmatched_s2`; (4) mark each link's `source` ∈ {"s2","parsed","both"}; (5) cache.
- **Tests:** synthetic ParsedPaper + fixtures; match logic unit tests incl. near-duplicate titles.
- **Accept:** `results/M2-046/links_report.md` with per-paper counts and match rates (numbers from script); each processed paper yields a `PaperLinks` object; deliverable "parsed papers with related-paper links" demonstrable via `scripts/demo_m2.py`.
- **Depends:** M2-023, M2-045, M2-050.


---
# ADDENDUM 2 (2026-12-18) — future-module readiness changes (see `docs/FUTURE_MODULE_ALIGNMENT.md`)
- **M2-022:** also persist the raw TEI at `data/cache/tei/{paper_id}.tei.xml`.
- **M2-023:** keep TEI `coords` → `Paragraph.coords` (list of `Box`), compute `char_start/char_end`, and populate `citation_contexts` (marker + containing sentence). Raw `coords` required by M9 evidence links and M7 tables.
- **M2-021:** fill `Paragraph.coords` from PyMuPDF block bboxes when available (page-relative).
- **M2-045:** paginate beyond 100 (configurable `max_links`, default 500), keep `publication_date`, `year`, abstract, ids for every linked paper (M6.4 needs "later citing papers"); never truncate silently — record `truncated: bool`.
- **M2-062:** persist `StageTiming` rows (ingest, parse, links, chunk) per paper; keep stages pure/idempotent, cache keyed by `(sha256, parser_version, config_hash)`.
- **M2-063:** `src/csmc07/` (except `api/`) must not import FastAPI/Starlette/Streamlit — enforced by test (INT-043).

## M2-047 — Chunk store and embedding service (shared utility; no retrieval built)
- **Obj:** Deterministic, provenance-preserving chunks of every ParsedPaper, persisted; and a lazy embedding interface with cache — used now by M3-108 (section-wise) and later by M5/M6/M7.
- **Create:** `parsing/chunking.py::chunk_paper(parsed, tokenizer_name, max_tokens, overlap=0)->list[Chunk]`, `storage` table `chunks`, `analysis/embeddings.py::get_embedder(name)` + `embed(texts)->np.ndarray` with SQLite/disk cache keyed `(sha1(text), model)`; default model `all-MiniLM-L6-v2` (existing choice) configurable.
- **Steps:** paragraph-boundary packing within a section (never across sections); sentence fallback for oversize paragraphs; stable `chunk_id`; store tokenizer name; unit tests for coverage (no text lost), order, determinism, section boundaries; embedding cache hit/miss test; **do not** compute embeddings for all chunks automatically, **do not** build FAISS/BM25 (M7).
- **Accept:** `Chunk` objects persist/reload equal; M3-108 imports this chunker (no second chunker anywhere).
- **Depends:** M2-023, M2-050.
