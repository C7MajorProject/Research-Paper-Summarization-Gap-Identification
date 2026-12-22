# M2 Remediation Report — Batches A–E

**Date:** 2026-12-21 (UTC)  
**Branch:** `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65` (no commits/pushes made)  
**Scope:** Remediate M2 quality defects and remaining prerequisites without starting M3 implementation, without
modifying frozen M1/M3 protocols, and without inventing measurements. All numeric claims below come from saved
outputs listed in the evidence column/sections.

## Summary

| Batch | Area | Result | Key evidence |
|---|---|---|---|
| A | PyMuPDF parser quality + contracts | **TESTED (provisional; 30/30 ok, quality defects fixed)** | `phase2/realpdf_pymupdf.json`, `phase2/pytest_batchA_targeted_final.txt` (136 passed across parser/headings/TEI/router) |
| B | GROBID version/reproducibility + live rerun | **TESTED / packaging note resolved** | `results/M2-022/{image_version_evidence.json,version_evidence.md}`, `phase2/realpdf_grobid.json`, `phase2/grobid_pytest_live_rerun.txt` |
| C | 21-paper heading gold review pack | **BUILT; `human_verified=false`; validated metrics null** | `phase2/heading_review_{sheet.csv,summary.csv,pack.json}`, `phase2/HEADING_REVIEW_README.md` |
| D | Papermage `smashed`/transformers conflict + adapter | **ADAPTER IMPLEMENTED; documented 4-reference-PDF subset TESTED (4/4 ok)**; stock CoreRecipe/full run blocked | `src/csmc07/parsing/papermage_parser.py`, `tests/unit/test_papermage_parser.py` (8 passed), `phase2/papermage_vila_results.json`, `phase2/parser_comparison.{json,md}` |
| E | Semantic Scholar / retrieval (M2-040–046) | **IMPLEMENTED; unit + live refs tested; live search/P@10 blocked** | `src/csmc07/retrieval/`, `docs/M2_RETRIEVAL_REPORT.md`, `results/M2-040…M2-046`, `phase2/pytest_batchE_retrieval_final.txt` (80 passed) |

Full unit suite after all edits: **418 passed in 27.13 s** (`results/VALIDATION/phase2/pytest_unit_remediation_final.txt`).

## Canonical contract supersession (recorded delta)

`DATA_AND_API_CONTRACTS.md` is the canonical contract and is now implemented at source:

- `metadata.provider == "parsed"` for parser output (was `"upload"` in PyMuPDF and TEI conversion).
- `Paragraph.citation_markers` contains resolved `Reference.ref_id` tokens (`b0`, `b1`, …), not raw display markers.
- `CitationContext.marker` holds the raw display marker (`[1]`, `(Author, 2020)`) and `CitationContext.ref_id`
  holds the resolved `ref_id` (or `None` when unresolved).

This supersedes the M2-021 task-document wording that raw citation markers are stored as strings in
`Paragraph.citation_markers`. The delta is recorded here and in `CHANGELOG.md`; no frozen M1/M3 protocol was modified.

## Batch A — PyMuPDF quality/contract fixes

Generic typographic/layout heuristics (no paper-specific hardcoding) were added/fixed in
`src/csmc07/parsing/{pymupdf_parser,headings,tei,router}.py` with regression tests in
`tests/unit/test_{pymupdf_parser,headings,tei,router}.py`:

- Bold detection ignores script/math spans (`_line_is_bold`); heading detection accepts sentence-case/bold headings
  (`_heading_text_like`) while rejecting run-in bold labels, table/figure labels and metadata labels; strict
  `_is_references_heading` and reference-block termination at strong appendix/section headings; no genuine
  level-3/provisional-extra headings deleted.
- Front-matter multi-column page-1 author blocks treated as metadata; `strip_numbering` handles `A.1`/`B.5`;
  numbered reference entries split flush-left; repeated top-margin headers/page numbers skipped in reference mode;
  table-cell "References" rejected as a section heading; repeated-header removal keeps heading-sized lines
  (`ln.size > median_size*1.05`) so a later table-column "References" cannot delete a real References heading.
- `metadata.provider="parsed"` and resolved `b<n>` citation-marker contract at source.

Final 30-PDF rerun (`phase2/realpdf_pymupdf.json`, captured `2026-12-21T04:17:26Z`; console
`phase2/realpdf_pymupdf_console_rerun3.txt`):

| Metric | Baseline 2026-12-20 | Final 2026-12-21 |
|---|---|---|
| Extraction success | 30/30 | **30/30** |
| Schema valid | 30/30 | **30/30** |
| Median latency | 1,529.39 ms | **6,456.40 ms** (p95 21,328.83; max 84,522.41; total 316.28 s) |
| Median sections | 132.5 | **23.5** |
| Median references | 2.0 | **41.0**; 0/30 papers <10 refs (baseline 25/30) |
| Missing title/abstract/authors | 0 / 9 / 4 | **0 / 0 / 0** |
| Paragraph coords coverage | 1.0 | **1.0** |
| `metadata.provider` | `"upload"` | **`["parsed"]`** |
| Citation markers non-`b<id>` | 1,545 / 1,545 | **0 / 1,340** |
| Reference leaks into `full_text` | 0/30 | **0/30** |
| Provisional heading P / R / F1 (21 papers)* | 0.1036 / 0.8349 / 0.1890 | **0.6808 / 0.9285 / 0.7697** |
| Provisional section-split accuracy | 0.8349 | **0.9285** |

*F1 mean 0.7697 is the per-paper mean over all 21 outline papers (zero-match outlier `2609.22248.pdf` contributes 0); the
comparator's 0.8081 is the mean over the 20 papers with non-zero P+R.

`2608.14055.pdf` now yields 26 sections / 59 references (regression fixed). Provisional metrics remain labelled
`human_verified=false` (PDF outlines, levels 1–2); they are not human-validated. The remaining zero-accuracy paper
`2609.22248.pdf` has only the title in its PDF outline (gold-source limitation; reviewer decides).

## Batch B — GROBID version reproducibility + live rerun

- Intended production pin: `grobid/grobid:0.8.1`, pinned by digest
  `sha256:201340c63c3457ea2068271d8fd68509ed2efc5d07737c3dbf65be31cc49ff6c` in
  `docker/docker-compose.grobid.yml`; `docs/GROBID_SETUP.md` aligned.
- Evidence (`results/M2-022/image_version_evidence.json`, `version_evidence.md`): official image label/tag is `0.8.1`
  but the container ships `grobid-core-0.8.2-SNAPSHOT.jar`, `grobid-service-0.8.2-SNAPSHOT.jar`,
  `grobid-trainer-0.8.2-SNAPSHOT.jar` and `/api/version` returns `0.8.2-SNAPSHOT`. This is an upstream packaging
  detail, not local drift; `ParserInfo.version` records the actual runtime version.
- Live pytest rerun: **5 passed** (`phase2/grobid_pytest_live_rerun.txt`).
- Live 30-PDF rerun (`phase2/realpdf_grobid.json`, captured `2026-12-21T03:37:53Z`): **30/30 ok**, schema valid 30/30,
  median **9,050.42 ms**, p95 **19,980.07 ms**, max **36,118.37 ms**, total **346.77 s**, median **20.0 sections**,
  median **41.0 references**, 0 missing title/abstract/authors, `metadata_providers_seen=["parsed"]`,
  **1,800** citation markers all `b<id>`, provisional P **0.5956** / R **0.7391** / F1 **0.6686** (21 papers),
  1/30 reference leak (`2604.22861.pdf`, 2 fragments), paragraph coords coverage 0.0 (page numbers only).

## Batch C — Heading gold human-review pack

- Rebuilt after final parser run by `results/VALIDATION/scripts/build_heading_review_sheet.py`:
  `phase2/heading_review_sheet.csv` (647 evidence/review rows), `heading_review_summary.csv` (21 papers),
  `heading_review_pack.json` (PDF SHA-256/page counts/outline page numbers/expected headings/parser predictions/
  provisional metrics), `HEADING_REVIEW_README.md`.
- All reviewer decision/name/date/signature fields are blank. `human_verified=false` everywhere;
  `validated_means`/validated metrics are `null`; only provisional metrics (P 0.6808 / R 0.9285 / F1 0.7697) are
  recorded, kept separate from any validated metric. Recalculation happens only after human approval.

## Batch D — Papermage conflict investigation and adapter

- Main environment: `papermage.recipes.CoreRecipe` import fails (`smashed` missing), and `papermage[predictors]`
  pins `transformers==4.31.0` / `tokenizers==0.13.3` / `smashed==0.1.10` conflicting with the main env
  (`transformers 4.46.3`, `tokenizers 0.20.3`). Main lock was not altered
  (`phase2/papermage_main_env_error.txt`, `phase2/papermage_pinned_import2.txt`).
- Isolated pinned env (`papermage_pinned_env`): papermage 0.20.0, vila 0.5.0, smashed 0.1.10, transformers 4.31.0,
  tokenizers 0.13.3, torch 2.5.1+cpu, layoutparser 0.3.4, effdet 0.3.0, pdfplumber 0.7.4, pysbd 0.3.4.
- Stock `CoreRecipe` remains unusable: the PubLayNet block-predictor Dropbox URL returns deleted-file HTML and the
  `iopath` cache path fails on Windows for the `?dl=1` URL.
- Implemented `src/csmc07/parsing/papermage_parser.py`: lazy papermage imports; VILA predictor
  `allenai/ivila-row-layoutlm-finetuned-s2vl-v2`; mapping for Title/Author/Abstract/Section/body labels/Bibliography;
  coords from page token boxes; canonical citation contract and `metadata.provider="parsed"`; failed statuses for
  unavailable/parse/mapping failures; pure helpers unit-tested without the predictor stack (8 tests pass).
- **Documented deviation:** VILA is invoked directly with a deterministic heuristic row-grouping `blocks` layer
  attached in place of the PubLayNet block model. This is **not stock `CoreRecipe`** and must not be described as such.
- **Documented subset:** the 4 reference PDFs under `Pavan/` (86 pages; identical SHA-256 to the PyMuPDF/GROBID
  validation inputs) were run with the same metrics by `results/VALIDATION/scripts/run_m2_papermage_vila.py`.
  Full 30-PDF VILA run was not performed (CPU ~10–20 s/page; estimated ~110 minutes). No alternative parser was
  silently substituted; raw `PDFPlumberParser` remains a supplementary token-only probe.

  Final subset run (`phase2/papermage_vila_results.json`, captured `2026-12-21T04:33:03Z`; predictor load 28,102.6 ms;
  versions in `versions` field): **4/4 `ok`**, schema valid 4/4, **0** missing title/abstract/authors,
  median **136,058.87 ms**, p95 **173,774.69 ms**, max **734,868.21 ms**, total **1,029.86 s**, median **25.0 sections**,
  median **36.5 references**, **169/169** citation markers `b<id>`, **0/4** reference leaks, coords coverage 1.0,
  `metadata_providers_seen=["parsed"]`. Provisional outline metrics over the 2 subset papers that have PDF outlines:
  section-split accuracy **0.9074**, heading precision **0.6827**, recall **0.9074**, F1 **0.7786**.

  | PDF (pages) | ms (parse / predict) | sections / refs | paragraphs | markers | authors / abstract chars | provisional acc (P / R / F1) |
  |---|---|---|---|---|---|---|
  | Attention (15) | 173,774.69 (68,332.28 / 95,063.78) | 25 / 40 | 98 | 65 | 7 / 1,147 | 0.8947 (0.7083 / 0.8947 / 0.7907) |
  | BART (10) | 98,343.05 (30,415.43 / 66,093.43) | 25 / 29 | 112 | 30 | 2 / 1,380 | no PDF outline |
  | PEGASUS (55) | 734,868.21 (207,697.98 / 503,042.26) | 36 / 45 | 1,769 | 44 | 2 / 15,760 | 0.92 (0.6571 / 0.92 / 0.7667) |
  | SciBERT (6) | 22,873.00 (6,934.62 / 15,369.00) | 21 / 33 | 40 | 30 | 3 / 818 | no PDF outline |

  Observed VILA artifacts (not hidden): SciBERT title loses the leading word (`": A Pretrained Language Model..."`);
  PEGASUS produces 89 `Abstract`/many `Table` entities and 1,769 paragraphs (long runtime, 588,164.1 KB peak
  allocation); BART/SciBERT have no PDF outline so no provisional gold exists. Same-subset comparison
  (`phase2/parser_comparison.json` `subset_comparison`): PyMuPDF median 2,627.7 ms, acc 0.98;
  GROBID median 6,951.13 ms, acc 0.8137; Papermage VILA median 136,058.87 ms, acc 0.9074 (all 4/4 ok, schema valid,
  0 leaks, identical SHA-256 inputs).

## Batch E — Semantic Scholar / retrieval (M2-040–M2-046)

Implemented under `src/csmc07/retrieval/` (`base.py`, `http.py`, `normalize.py`, `semantic_scholar.py`, `dedup.py`,
`dedup_eval.py`, `pdf_fetch.py`, `semantic_scholar_graph.py`, `links.py`) with 80 unit tests passing
(`phase2/pytest_batchE_retrieval_final.txt`) and `PaperLinks.errors: list[str] = []` additive schema change
(`src/csmc07/schemas.py`, `docs/schemas/PaperLinks.json`). No API keys are present in source, logs, or reports
(`SEMANTIC_SCHOLAR_API_KEY` read from environment only; none present during runs).

- **M2-040 client:** retry/backoff, `Retry-After`, timeout, cache TTL, optional `x-api-key` header, pagination and
  partial-page handling tested with `respx`. Live smoke: all 3 `/paper/search` queries returned HTTP 429, no key
  (`results/M2-040/live_smoke.json`, `api_notes.md`).
- **M2-041 normaliser:** DOI/arXiv/title/authors/canonical-key/`PaperRecord` mappings tested
  (`test_retrieval_normalize.py`).
- **M2-042 deduplicator:** union-find over DOI/arXiv/S2 + constrained weak title/year/first-author merge; Part I/II
  never merge. 50-pair evaluation (`results/M2-042/dedup_eval.json`): TP 25 / FP 0 / FN 0 / TN 25,
  precision = recall = F1 = **1.0**, Part I/II false merges 0.
- **M2-043 OA PDF fetch + licence guard:** deny-by-default guard allows only explicit known licences from the M1-002
  registry or manifest rows with `licence_status=OK` + known `licence_found`, else `LICENCE_BLOCKED`; polite arXiv
  spacing, content/magic checks. Corpus attempt (`results/M2-043/fetch_stats.json`): **10/10 OK**, 0 failed.
- **M2-044 evaluation:** 10 queries (`results/M2-044/queries.json`); live `/paper/search` returned 429 for 0/10
  usable results, so duplicate-rate metrics are `null` (not invented); manual relevance template has blank human
  columns. Blocked on API key/human evaluation.
- **M2-045/046 graph + links:** S2 references live 200 (`tests/fixtures/s2/references_attention.json`), citations
  live 16 (`results/M2-045/live_smoke.json`, `links_fetch_report.json`). 10 parser-test-set papers:
  **9 OK / 1 ERROR** (HTTP 429 on `/citations` for `2601.07939`), 427 S2 references, 333/435 parsed references
  matched (**76.6%** on the 9 OK papers) via DOI exact/title fuzzy ≥90 with year ±1 plus raw-text fallback;
  `results/M2-046/paper_links.json`, `links_report.md`. SQLite persistence not done (depends on absent M2-050).

## Blockers / not done (preserved)

- **B-03 (heading gold/M2-011/M2-030):** human-approved gold absent; review pack unsigned; official parser eval
  harness/report absent.
- **B-01 (narrowed):** stock `CoreRecipe` unusable; heuristic-blocks deviation; only 4-reference-PDF subset run.
- **B-02 (narrowed):** no `SEMANTIC_SCHOLAR_API_KEY`; live `/paper/search` and some `/citations` HTTP 429;
  M2-044 live metrics/manual P@10 blocked; M2-046 SQLite persistence depends on M2-050.
- **B-04:** M2-047 chunking/embeddings, M2-050 storage, M2-062 batch pipeline, M2-063 API, M2-070 e2e/report absent.
- **B-05/B-06/B-14:** resolved 2026-12-21 (see `BLOCKER_REGISTER.md`).
- **M3:** not implemented; frozen M1/M3 protocols untouched; no commits/pushes.

## Fixed-format block

**DONE:** Batch A generic PyMuPDF parser/heading/reference/metadata/contract fixes + regression tests; Batch B GROBID digest pin, version evidence, live pytest + 30-PDF rerun; Batch C 21-paper heading human-review pack rebuilt; Batch D isolated-env investigation + VILA Papermage adapter/unit tests + documented 4-reference-PDF same-metric comparison; Batch E retrieval package (M2-040–046) + tests + live refs/links evidence.  
**EVIDENCE:** `results/VALIDATION/phase2/` (`realpdf_pymupdf.json`, `realpdf_grobid.json`, `papermage_vila_results.json`, `parser_comparison.{json,md}`, `heading_review_*`, `pytest_*`), `results/M2-022/`, `results/M2-040…M2-046/`, `docs/M2_RETRIEVAL_REPORT.md`, `results/VALIDATION/reports/{TRACEABILITY_MATRIX,BLOCKER_REGISTER,M2_TEST_REPORT,FAILED_TEST_REPORT,LATENCY_RESOURCE_REPORT}.md`.  
**FILES CHANGED:** `src/csmc07/parsing/{pymupdf_parser,headings,tei,router}.py`, `src/csmc07/parsing/papermage_parser.py`, `src/csmc07/retrieval/*`, `src/csmc07/schemas.py`, `docker/docker-compose.grobid.yml`, `docs/GROBID_SETUP.md`, `docs/M2_RETRIEVAL_REPORT.md`, `docs/schemas/PaperLinks.json`, tests (`test_pymupdf_parser.py`, `test_headings.py`, `test_tei.py`, `test_router.py`, `test_papermage_parser.py`, `test_retrieval_*.py`, `tests/fixtures/s2/references_attention.json`), scripts (`scripts/collect_grobid_version_evidence.py`, `scripts/run_dedup_eval.py`, `scripts/run_links_report.py`, `scripts/run_pdf_fetch_stats.py`, `scripts/run_retrieval_eval.py`, `results/VALIDATION/scripts/*`), evidence under `results/M2-022/`, `results/M2-040…M2-046/`, `results/VALIDATION/`, `CHANGELOG.md`, `STATUS.md`.  
**TESTS EXECUTED:** full unit suite (418); Batch A targeted parser/headings/TEI/router (136); Papermage adapter (8); retrieval (80); live GROBID pytest (5) + 30-PDF PyMuPDF/GROBID batches; 4-PDF VILA subset; dedup/PDF-fetch/links live runs.  
**TESTS PASSED:** 418 unit tests passed in 27.13 s; 136 Batch A targeted passed; 8 adapter tests passed; 80 retrieval tests passed; GROBID live pytest 5 passed; PyMuPDF/GROBID 30/30 ok and schema valid; dedup 25 TP/0 FP/0 FN/25 TN; PDF fetch 10/10; S2 refs live 200 + 9/10 link papers OK.  
**TESTS FAILED:** no unit failures; residual quality: GROBID 1/30 reference leak + no paragraph bbox coords; live S2 search 429 / 1 link paper ERROR; full 30-PDF VILA and stock CoreRecipe not run.  
**TESTS NOT RUN:** human-validated heading gold / validated P/R/F1 (M2-011); M2-030 official harness; stock CoreRecipe/full Papermage run; M2-044 live search metrics + human P@10; M2-047/050/062/063/070; all M3 tasks.  
**MATURITY:** Batch A/B/E `TESTED`; Batch C `PENDING-EXTERNAL`; Batch D `IMPLEMENTED / PARTIAL (subset)`; M2 overall **NOT VALIDATED / NOT ACCEPTED**.  
**BLOCKED:** B-01 (narrowed stock CoreRecipe/full run), B-02 (narrowed S2 key/429/P@10), B-03 (human gold + harness), B-04 (pipeline/storage/API/e2e), B-13 (acceptance); B-05/B-06/B-14 resolved.  
**NEXT:** human review/sign of 21-paper heading pack; decide Papermage isolated-env/heuristic-blocks deviation + full-run scope; provide S2 API key and human P@10; implement remaining M2 pipeline/storage/API/e2e; no M3 before approvals.  
**QUESTIONS:** (a) approve isolated pinned VILA env + documented heuristic-blocks deviation, or require stock CoreRecipe/full 30-PDF run? (b) provide Semantic Scholar API key or accept 429-limited evidence? (c) sign heading review pack for validated gold? (d) priority of remaining M2 modules vs M3 prerequisites?
