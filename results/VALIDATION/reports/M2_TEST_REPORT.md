# M2 Independent Test & Validation Report (PDF parsing, papermage comparison, Semantic Scholar)

**Validation date:** 2026-12-20 (UTC)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`  
**Role:** independent tester/validator; no product code, frozen config, or existing evidence was modified.
All validation artifacts live under `results/VALIDATION/`.

> **Status vocabulary:** `PLANNED` → `IMPLEMENTED` → `TESTED` → `VALIDATED` → `ACCEPTED`.
> No task or requirement is marked `ACCEPTED`: owner/guide sign-off is external and has not been recorded.
> All quantitative claims below come from scripts under `results/VALIDATION/scripts/` and raw outputs under `results/VALIDATION/phase2/`.

---

## 0. 2026-12-21 remediation update (supersedes baseline numbers below)

Batches A–E are documented in full in [`M2_REMEDIATION_REPORT.md`](M2_REMEDIATION_REPORT.md). Sections 1–4 below are the
original 2026-12-20 baseline findings and are retained for history; where they differ, this section and the linked
remediation report win.

- **Batch A (PyMuPDF, M2-021):** parser/heading/reference/front-matter fixes (generic layout heuristics, no paper-specific
  hardcoding) with regression tests (`tests/unit/test_pymupdf_parser.py` 29 passed; headings/TEI/router tests updated).
  Final 30-PDF rerun (`phase2/realpdf_pymupdf.json`, captured 2026-12-21T04:17:26Z): **30/30 ok**, schema valid 30/30,
  median **6,456.4 ms**, p95 **21,328.83 ms**, max **84,522.41 ms**, total **316.28 s**, median **23.5 sections**,
  median **41.0 refs**, **0/30** papers <10 refs, **0** missing title/abstract/authors, paragraph coords coverage 1.0,
  **1,340/1,340** citation markers are `b<id>`, **0/30** reference leaks, `metadata.provider="parsed"` only.
  Provisional PDF-outline metrics (21 papers, `human_verified=false`): section-split accuracy **0.9285**, heading precision
  **0.6808**, recall **0.9285**, F1 **0.7697** (remains provisional; baseline F-06 outlier `2609.22248.pdf` is limited by a
  title-only outline, not a parser regression).
- **Batch B (GROBID, M2-022/023/024):** compose pinned to `grobid/grobid:0.8.1@sha256:201340c6...ff6c`; evidence shows the
  official image ships `0.8.2-SNAPSHOT` jars (`/api/version=0.8.2-SNAPSHOT`) with image label `0.8.1` — upstream packaging,
  not drift (`results/M2-022/`). Live pytest rerun **5 passed**; 30-PDF live rerun **30/30 ok**, median **9,050.42 ms**,
  p95 **19,980.07 ms**, max **36,118.37 ms**, total **346.77 s**, median **20.0 sections**, median **41.0 refs**,
  `metadata_providers_seen=["parsed"]`, **1,800** citation markers all `b<id>`, provisional P **0.5956** / R **0.7391** /
  F1 **0.6686**; residual: 1/30 reference leak (`2604.22861.pdf`), paragraphs carry page numbers but no bbox coords.
- **Batch C (heading gold):** rebuilt 21-paper human-review pack after final parser run
  (`phase2/heading_review_{sheet.csv,summary.csv,pack.json}`, `HEADING_REVIEW_README.md`): 647 review rows, expected
  headings with PDF evidence, parser predictions, blank reviewer decision/approval/signature fields; `human_verified=false`,
  validated metrics `null`; provisional metrics kept separate. Human approval still required.
- **Batch D (Papermage, M2-031):** `src/csmc07/parsing/papermage_parser.py` implements a VILA adapter (official
  `allenai/ivila-row-layoutlm-finetuned-s2vl-v2`) in an isolated pinned env; 8 unit tests pass. Documented deviation:
  stock `CoreRecipe` remains unusable (dead PubLayNet URL + Windows iopath bug), so a deterministic heuristic row-grouping
  `blocks` layer substitutes for PubLayNet; only the 4 reference PDFs (86 pages) were run, with PyMuPDF/GROBID compared on
  the exact same PDFs/metrics in `phase2/parser_comparison.json` (`subset_comparison`) and
  `phase2/papermage_vila_results.json`. Final subset run: **4/4 `ok`**, schema valid 4/4, 0 missing metadata,
  169/169 citation markers `b<id>`, 0 reference leaks, median **136,058.87 ms**, median **25.0 sections** / **36.5 refs**;
  provisional accuracy 0.9074 over the 2 subset papers with PDF outlines (Attention 0.8947, PEGASUS 0.92). Not stock
  CoreRecipe; full 30-PDF run not performed. See remediation report for per-paper numbers.
- **Batch E (retrieval, M2-040–046):** `src/csmc07/retrieval/` implemented (client, normaliser, dedup, OA PDF fetch with
  licence guard, S2 graph refs/citations, links) with 80 unit tests passing; evidence under `results/M2-040…M2-046` and
  `docs/M2_RETRIEVAL_REPORT.md`. Dedup P=R=1.0 on 50 pairs; PDF fetch 10/10 OK; S2 refs live 200 / citations 16 on 9 OK
  papers, 333/435 parsed refs matched (76.6%); live `/paper/search` HTTP 429, no API key, manual P@10 blank; `PaperLinks.errors`
  additive schema change. No live integration is claimed from mocks.
- **Contract supersession:** canonical `DATA_AND_API_CONTRACTS.md` is implemented: `metadata.provider="parsed"`;
  `Paragraph.citation_markers` are resolved `Reference.ref_id` tokens (`b<n>`); `CitationContext.marker` holds raw display
  marker and `ref_id` holds resolution. This supersedes the M2-021 task-doc sentence describing raw markers; delta recorded
  in `CHANGELOG.md`.

---

## 1. Environment and baseline

| Item | Value |
|---|---|
| OS / Python | Windows 11, Python 3.10.7, `csmc07 0.1.0` editable install |
| CPU / RAM | Intel i7-1355U (10C/12T), 16.86 GB RAM |
| GPU | none (`nvidia-smi` absent; `torch 2.5.1+cpu`, `torch.cuda.is_available()=False`) |
| Docker | 29.1.3, daemon running |
| Ollama | 0.40.22, `qwen3:8b`, `qwen2.5-coder:7b` |
| Key packages | transformers 4.46.3, tokenizers 0.20.3, torch 2.5.1+cpu, PyMuPDF 1.28.2, lxml 6.2.1, httpx 0.28.1, fastapi 0.115.6, SQLAlchemy 2.0.36, pydantic 2.x, rouge-score 0.1.2, psutil 7.2.1 |
| Missing at baseline | `papermage`, `semanticscholar`, `bert-score`; `SEMANTIC_SCHOLAR_API_KEY`; `HF_TOKEN` |
| Git tags | `protocol-m1-v1` only (**no** `protocol-v1`) |
| Baseline tests (`python -m pytest -o addopts="" -q --tb=no`) | **313 passed, 5 skipped** in 164.28s (`phase1/test_baseline.txt`); the 5 skips are the live GROBID tests in `tests/integration/test_grobid_live.py` |
| M2 unit subset | **166 passed** in 5.70s (`phase1/m2_unit_tests.txt`) |

Input corpus for parser measurements is identical across parsers: **4 reference PDFs** in `Pavan/` and **26 M1 corpus PDFs** in `data/corpus_pdfs/` (30 PDFs total; SHA-256 recorded per paper).

## 2. What was executed (by batch)

### Batch 2A — existing tests
- Full suite: 313 passed, 5 skipped (see baseline above).
- M2-focused unit tests (config, schemas, ingestion, headings, PyMuPDF parser, text_clean, GROBID client, TEI, router): 166 passed.

### Batch 2B — PDF ingestion & validation robustness
Script: `run_m2_ingestion_robustness.py` → `phase2/ingestion_robustness.json`

- **15/15 synthetic edge cases passed**:
  - valid PDF path → ok; uppercase `.PDF` → ok; valid bytes upload → ok; valid PDF with wrong extension (`.txt`) → accepted by magic bytes; PDF magic at offset within first 1024 bytes → accepted.
  - garbage `.pdf` → `NOT_PDF`; renamed plain-text `.pdf` → `NOT_PDF`; empty file → `NOT_PDF`; truncated PDF → `CORRUPT`; encrypted PDF → `ENCRYPTED`; missing file → `NOT_FOUND`; over small size limit → `TOO_LARGE`.
  - scanned/no-text-layer PDF is **accepted** at ingestion (validation does not require text; text-layer failure surfaces at parse time as `NO_TEXT_LAYER`).
  - duplicate upload is idempotent (same content-addressed `paper_id` + SHA-256); two distinct PDFs → distinct IDs.
- **Corpus batch: 26/26 ingested**, success rate 1.0, total 88,089,313 bytes; median 55.02 ms, p95 153.16 ms.

### Batch 2C — real-PDF PyMuPDF extraction + robustness
Script: `run_m2_realpdfs.py` → `phase2/realpdf_pymupdf.json`, `phase2/provisional_heading_gold.json`, console `phase2/realpdf_pymupdf_console.txt`

**Operational success (does not imply quality):**
- 30/30 real PDFs returned `parser.status="ok"`: extraction success rate **1.0**, error rate 0.0.
- Latency: median **1,529.39 ms**, p95 **5,270.59 ms**, max **9,158.26 ms**, total 62.49 s.
- Python allocation peak (`tracemalloc`): median **2,222.8 KB**, max **11,488.0 KB**.
- Schema validation: **30/30 valid**; page numbers in range 30/30; unique section/paragraph IDs 30/30; paragraph coords coverage 1.0; titles present 30/30; 0/30 references leaked into `full_text`.
- Counts: median 251 paragraphs, **median 132.5 sections**, **median 2 references**.
- Citation markers: 1,545 total, **all 1,545 are non-`b<id>` format** (e.g. `"[13]"`, `"(Lewis et al., 2020)"`).

**Quality defects found (operational success hides severe structural errors):**
- **Massive section over-segmentation / false headings:** 28/30 papers have >50 sections; PEGASUS 1,358 sections, VILLA-like 452, BART 139, Attention 84. Examples: BART splits numbering and title into separate `sections` (`"1"` then `"Introduction"`; `"2"` then `"Model"`; `"Token Masking"` / `"Token Deletion"` repeated); PEGASUS treats lines of the abstract and author line as headings (`"Jingqing Zhang * 1 ..."`, `"Recent work pre-training Transformers with"` …).
- **Provisional heading accuracy vs PDF-outline gold (human_verified=false; M2-011 gold absent):**
  - 21/30 papers have a PDF outline usable as a provisional reference.
  - Section-split accuracy mean **0.8349** (min 0.0 on `2609.22248.pdf` [1 gold heading vs 227 predicted], max 1.0); heading precision mean **0.1036**, recall mean **0.8349**. The apparently high recall/accuracy is inflated by predicting hundreds of headings.
- **Reference under-extraction:** 25/30 papers have <10 references; median **2**. Examples: SciBERT 1 reference, PEGASUS 1 reference, `2601.04377` 3 references (its References section starts on page 11 but detector mostly fails), Attention 40.
- **Metadata gaps:** 9/30 have zero abstract chars; 4/30 have zero authors (e.g. Attention 0 authors, PEGASUS 0 authors, SciBERT abstract 0).
- **Contract deviations:** `metadata.provider` is always `"upload"` whereas the schema contract comment says `"parsed"`; citation markers are not `b<id>` reference IDs.

**Robustness cases (synthetic + repo fixtures, same parser):**

| Case | Status | Errors | Time (ms) | Notes |
|---|---|---|---|---|
| corrupt PDF | failed | `OPEN_FAILED` | 2.98 | isolated failure, no exception |
| missing file | failed | `OPEN_FAILED` | 1.90 | isolated failure |
| blank/no-text page | failed | `NO_TEXT_LAYER` | 5.71 | expected |
| image-only scanned page | failed | `NO_TEXT_LAYER` | 6.23 | expected; OCR not implemented |
| large 120-page synthetic | ok | — | 479.44 | 7 sections, 77,862 chars |
| same, `max_pages=10` | ok | — | 30.78 | max page seen = 2 (content only on page 2 in this synthetic) |
| complex layout (2-column + table-like lines) | ok | — | 10.91 | parsed; 4 sections |
| fixture synthetic_paper | ok | — | 26.65 | 4 sections, 2 refs |
| fixture two_column | ok | — | 9.19 | 1 section, title `"two_column"` (wrong) |
| fixture no_text | failed | `NO_TEXT_LAYER` | 4.83 | expected |

### Batch 2D — parser router / fallback / cache (GROBID down)
Script: `run_m2_router.py` → `phase2/router_live_down.json`, console `phase2/router_live_down_console.txt`
GROBID pointed at closed port `127.0.0.1:9`, timeout 2 s.

- `prefer="auto"` on 26 corpus PDFs: **26/26 fell back to PyMuPDF** (`status="fallback"`, `fallback_from="grobid"`), fallback frequency **1.0**; 26/26 schema valid; median **5,975.36 ms**, p95 **11,552.71 ms** (timeout + retry overhead before fallback).
- `prefer="grobid"` forced (3 papers): all returned `status="failed"` objects with parser `"grobid"` and no fallback/no exception; errors `"GROBID timeout after 2.0s: timed out"`.
- `prefer="pymupdf"` + cache: first **5,576.69 ms**, cached **531.69 ms** (10.5× speedup), cache file written; `force=True` bypassed cache (5,364.02 ms).
- `prefer="auto"` with existing PyMuPDF cache reused cached fallback (4,449.70 ms; still attempts GROBID first).
- Unknown `prefer="bogus"` → failed object `UNKNOWN_PREFER: bogus`; missing PDF → failed object `PDF_NOT_READABLE: ...`.

### Batch 2E — schema / contract validation
Script: `run_m2_schema_validation.py` → `phase2/schema_validation.json`, console `phase2/schema_validation_console.txt`

- 25 exported JSON Schemas are byte-identical to `docs/schemas/` (names equal, 0 mismatches).
- Negative enum/pattern cases pass (bad `ParserInfo.status`, bad `paper_id`, bad `Summary.model` rejected).
- `ParsedPaper` round-trip equal for synthetic fixture, `2601.04377.pdf`, and Attention reference.
- TEI fixture converter contract: 3/3 citation contexts linked to reference IDs (`linkage_resolution_rate=1.0`), markers are `b<id>`; `metadata.provider="upload"` again deviates from contract comment.
- `Summary` schema already includes enums `led`, `longt5`, `ollama` and strategy `sectionwise` (schema-only support; no M3 code exists).
- Deviations to flag for owner: `metadata.provider` should be `"parsed"` for parser output (code sets `"upload"` in `tei_to_parsed`/PyMuPDF); PyMuPDF citation markers must be reconciled with the `b<id>` contract.

### Batch 2F — papermage (M2-031, MANDATORY)
Evidence: `phase2/papermage_install.txt`, `phase2/papermage_install_dryrun.txt`, `phase2/papermage_blocker.json`, `phase2/m2_integration_and_absence.json`, `phase2/papermage_raw_pdfplumber.json`

- `papermage==0.20.0` core was installed into the approved global Python env (it added `Wand`, `grobid-client-python`, `ncls`, `necessary`, `pdf2image`, `pdfminer.six==20220524`, `pdfplumber==0.7.4`, `requirements-parser`). `pip check` reports only pre-existing unrelated conflicts (easyocr/opencv, waveneet/mediapipe numpy).
- **No papermage adapter exists in the repository** (`src/csmc07/parsing/papermage_parser.py` absent).
- `import papermage.recipes` / `CoreRecipe` fails: `ModuleNotFoundError: No module named 'smashed'`.
- `papermage[predictors]` extra pins `smashed==0.1.10`, `transformers==4.31.0`, `tokenizers==0.13.3`, `layoutparser==0.3.4`, `pytorch-lightning`, `springs`, etc.; this conflicts with the project environment (transformers 4.46.3, tokenizers 0.20.3) and was **not** installed to avoid downgrading the approved env.
- Supplementary raw probe (`papermage.parsers.pdfplumber_parser.PDFPlumberParser`) on the same 30 PDFs: **30/30 ok**, success rate 1.0, median **20,384.26 ms**, p95 **188,195.93 ms**, max **248,132.88 ms**, total **1,370.76 s** (`phase2/papermage_raw_pdfplumber.json`, console `phase2/papermage_raw_console.txt`). Output contains only `symbols`, `tokens`, `rows`, `pages`, `images`, `metadata`, `_layers` — **no sections/headings/references** (`sections_produced=null` for all 30). It is ~13× slower than PyMuPDF at the median and is **not** the mandatory comparison.

> **M2-031 verdict: NOT VALIDATED / BLOCKED.** Mandatory three-parser comparison on identical papers with papermage structure extraction cannot be performed: no adapter, no CoreRecipe, no headings/sections/refs output. Raw token extraction is not equivalent.

### Batch 2G — live GROBID (M2-022/023/024)
Evidence: `phase2/grobid_pytest_live.txt`, `phase2/realpdf_grobid.json`, `phase2/grobid_outputs/{tei,parsed}/`, `phase2/router_live_up.json`, `phase2/router_live_up_console.txt`, `phase2/parser_comparison.{json,md}`

**Service:** Docker container `csmc07-grobid` started from `docker/docker-compose.grobid.yml` (compose pins image `grobid/grobid:0.8.1`, port 8070, `JAVA_OPTS=-Xmx2g`). `/api/isalive` returned `true` ~120 s after container start. `/api/version` returned **`0.8.2-SNAPSHOT`** — the running image's internal version string differs from the `0.8.1` tag; recorded as-is, not hidden.

**Existing live integration tests:** `python -m pytest -o addopts="" -m grobid tests/integration/test_grobid_live.py -q` → **5 passed in 177.92 s** (service alive + 4 Pavan reference PDFs). These tests assert only shallow properties (service alive, title/sections/full_text present), so passing them does **not** establish structural quality.

**30-PDF live batch** (`run_m2_grobid_live.py`, same 30 real PDFs/SHA-256 as PyMuPDF; TEI and parsed JSON saved under `phase2/grobid_outputs/`):

| Metric | GROBID (live) | PyMuPDF (comparison) |
|---|---|---|
| Extraction success | **30/30 (1.0)** | 30/30 (1.0) |
| Error rate | 0.0 | 0.0 |
| Latency median / p95 / max | **9,455.08 / 20,870.16 / 39,409.08 ms** | 1,529.39 / 5,270.59 / 9,158.26 ms |
| Total time (30 PDFs) | 358.89 s | 62.49 s |
| Python allocation peak median / max | 2,681.3 / 18,018.4 KB | 2,222.8 / 11,488.0 KB |
| Schema valid | **30/30** | 30/30 |
| Page numbers in range / unique IDs | 30/30 / 30/30 | 30/30 / 30/30 |
| Median sections (max) | **20.0 (78)** | 132.5 (1,358) |
| Papers with >50 sections | **4/30** | 28/30 |
| Median references (min–max) | **41.0 (13–266)**, total 1,505 | 2.0 (1–76), total 272 |
| Papers with <10 references | **0/30** | 25/30 |
| Missing title / abstract / authors | **0 / 0 / 0** | 0 / 9 / 4 |
| Paragraph coords coverage | **0.0** (page numbers only, no bbox) | 1.0 |
| Citation markers total / non-`b<id>` | **1,805 / 10** (99.4% `b<id>`) | 1,545 / 1,545 (0% `b<id>`) |
| Citation-context→reference resolution mean | **0.8962** | n/a (non-`b<id>` markers) |
| Papers with reference text leaking into `full_text` | 1/30 (`2604.22861.pdf`, 2 fragments) | 0/30 |
| `metadata.provider` | `"upload"` (contract deviation) | `"upload"` (same deviation) |

**Provisional heading metrics vs PDF-outline gold (21/30 papers have an outline; `human_verified=false`):**

| Parser | Section-split acc mean (min–max) | Heading precision mean | Heading recall mean | Heading F1 mean* |
|---|---|---|---|---|
| PyMuPDF | 0.8349 (0.0–1.0) | 0.1036 | 0.8349 | **0.1890** |
| GROBID | 0.7306 (0.0–1.0) | **0.5877** | 0.7306 | **0.6604** |

\* F1 mean over the 20 papers with non-zero precision+recall; GROBID's worst paper `2609.22248.pdf` has 1 gold heading vs 32 predicted → accuracy 0.0 (F1 treated as 0 if included → mean 0.6290). Other GROBID low-accuracy papers: `2604.22861.pdf` acc 0.34 (gold 50 vs predicted 36 — under-segmentation), `2609.05505.pdf` 0.5882. PyMuPDF's recall/accuracy figure is inflated by predicting hundreds of headings (precision 0.10); GROBID is far better balanced (F1 0.66 vs 0.19) even though its raw section-split number is lower than PyMuPDF's inflated 0.835.

**Router with GROBID up** (`run_m2_router_live_up.py` → `router_live_up.json`): `prefer="auto", force=True` on the same 30 PDFs → **30/30 `status="ok"`, parser `grobid`, fallback frequency 0.0**, schema valid 30/30; median **10,202.8 ms**, p95 **22,995.98 ms**, max **47,120.52 ms**, total 368.85 s. Second pass `force=False` (first 5 PDFs) served from cache in median **18.32 ms**; 30 cache files written.

**GROBID verdict (M2-022/023/024):** live service and adapter **TESTED**; 30/30 operational success and clearly superior structure/reference extraction vs PyMuPDF. However: no human-verified gold exists (only provisional outline), 1 paper has reference leakage, 10/1,805 markers are non-`b<id>`, paragraph bounding-box coords are not populated, and `metadata.provider` remains `"upload"`. **Not `VALIDATED`** until human gold and acceptance thresholds exist.

### Batch 2H — Semantic Scholar retrieval (M2-040–046, 2.3)
Evidence: `phase2/m2_integration_and_absence.json`

- No `retrieval/` package exists (`semantic_scholar.py`, `normalize.py`, `dedup.py`, `pdf_fetch.py`, `semantic_scholar_graph.py`, `links.py` all absent); `semanticscholar` package not installed; no `SEMANTIC_SCHOLAR_API_KEY`.
- Live Graph API probes on 2026-12-20:
  - `GET /paper/search?query=research gap identification...` → **HTTP 429** (Too Many Requests; unauthenticated rate limit).
  - `GET /paper/DOI:10.48550/arXiv.1706.03762/references?limit=1...` → **HTTP 200** (references endpoint reachable at that moment).
- Verdict: **PLANNED / BLOCKED** — integration absent; live endpoint availability is partial/unstable without an API key, so no retrieval evaluation can be run.

### Batch 2I — M1→M2 flow + missing M2 components
Script: `run_m2_integration_checks.py` → `phase2/m2_integration_and_absence.json`

- On 26 M1 corpus PDFs: ingest **26/26 ok** (median 67.43 ms) → stored PDF parsed by PyMuPDF **26/26 ok** (median 2,860.41 ms), `paper_id` consistent 26/26, schema valid 26/26; router forced `pymupdf` on 3 stored copies ok and cache created.
- **32 expected M2/M3 paths are absent**, including: `parsing/papermage_parser.py`, `parsing/chunking.py`, `retrieval/`, `storage/`, `pipeline.py`, `api/`, `analysis/`, `evaluation/`, `scripts/run_parser_eval.py`, `tests/parser_testset/`, `tests/integration/test_m2_end_to_end.py`, `scripts/demo_m2.py`, `docs/M2_PARSER_COMPARISON_REPORT.md`, `docs/M2_COMPLETION_REPORT.md`, plus all M3 paths and configs.
- Therefore batch pipeline/per-paper isolation (M2-062), storage (M2-050), API (M2-063), chunking/embeddings (M2-047), retrieval evaluation (M2-044), parser evaluation harness/report (M2-030), parser test set (M2-011), end-to-end test/report (M2-070) are **NOT IMPLEMENTED / NOT RUN**.

## 3. Requirement-to-evidence and maturity

| Official M2 requirement / task | Status | Evidence / blocker |
|---|---|---|
| 2.1 GROBID sections + references (M2-022/023/024) | **TESTED (live rerun 2026-12-21)** | live GROBID 30/30 ok, median 20 sections/41 refs, provisional heading F1 0.6686; live pytest 5 passed; quality not human-gold-verified so not VALIDATED (Batch 2G baseline + Batch B) | 
| 2.2 papermage comparison (MANDATORY, M2-031) | **IMPLEMENTED / PARTIAL (subset)** | VILA adapter + 8 unit tests; 4-reference-PDF subset (86 pages) compared with PyMuPDF/GROBID on identical PDFs; stock CoreRecipe/full 30-PDF run still blocked (B-01) | 
| 2.3 Semantic Scholar citations + references (M2-045/046) | **IMPLEMENTED / TESTED (unit + live refs); live search blocked** | retrieval package + 80 unit tests; 9/10 papers OK, 333/435 refs matched; `/paper/search` HTTP 429 + no key; manual P@10 blank (B-02) | 
| Deliverable: parsed papers with related-paper links | **IMPLEMENTED / PARTIAL** | `results/M2-046/paper_links.json` (9 OK / 1 ERROR); SQLite persistence pending M2-050 (B-04) | 
| Metric: section-split accuracy (M2-011/030) | **PROVISIONAL ONLY / NOT VALIDATED** | no human gold/test set; no official harness; provisional PDF-outline reference (`human_verified=false`) with 21-paper review sheet/pack built (unsigned) | 
| Integration with M1 | **TESTED (partial)** | 26/26 corpus ingest→PyMuPDF parse ok; links produced but pipeline/storage/API absent | 
| M2-001 scaffold/config/schemas/CI | TESTED | baseline tests; 25 schema export byte-identical (+ additive `PaperLinks.errors` re-export) | 
| M2-002 legacy snapshot + characterisation | TESTED | 6 characterization tests in baseline | 
| M2-010 PDF intake & validation | TESTED | 13 unit tests + 15/15 robustness + 26/26 corpus ingest | 
| M2-020 heading normaliser | TESTED | 51 parametrised cases + remediation cases in `tests/unit/test_headings.py` | 
| M2-021 PyMuPDF parser | **TESTED (remediated 2026-12-21; provisional)** | 30/30 ok; median 23.5 sections / 41 refs; 0 refs<10; 0 missing metadata; 1,340/1,340 `b<id>` markers; P 0.6808 / R 0.9285 / F1 0.7697 provisional; 29 parser tests pass; not VALIDATED (B-03) | 
| M2-030 parser eval harness/report | PLANNED | absent (`scripts/run_parser_eval.py`); validator comparison script exists but is not official harness | 
| M2-031 papermage adapter/comparison | **IMPLEMENTED / PARTIAL (subset)** | adapter + tests + 4-PDF subset comparison; heuristic-blocks deviation documented; stock CoreRecipe/full run blocked (B-01) | 
| M2-040-046 retrieval/graph/links | **IMPLEMENTED / TESTED (unit + live refs); M2-044 partial** | `src/csmc07/retrieval/`, 80 tests, evidence `results/M2-040…046`, `docs/M2_RETRIEVAL_REPORT.md`; live search/manual P@10 blocked (B-02) | 
| M2-047 chunk store/embeddings | PLANNED | absent | 
| M2-050 storage | PLANNED | absent | 
| M2-060/061 optional gap-engine bridge | PLANNED (optional) | absent; not official M2 | 
| M2-062 batch pipeline | PLANNED | absent | 
| M2-063 API | PLANNED | absent | 
| M2-070 integration test/completion report | PLANNED | absent | 
| M2-080/081 optional OpenAlex/rerankers | PLANNED (optional) | absent | 

**M2 overall: NOT VALIDATED / NOT ACCEPTED.** Batch A/B fixed parser quality/contract issues and Batch E implemented retrieval,
but M2-011 human gold, M2-030 official harness, stock/full M2-031 papermage comparison, live M2-044 evaluation, M2-050,
M2-062, M2-063 and M2-070 remain missing or blocked. No quality claim is human-validated.

## 4. Evidence index

- `results/VALIDATION/phase1/{env.json,PHASE1_READINESS.md,requirement_to_test_matrix.json,test_baseline.txt,m2_unit_tests.txt}`
- `results/VALIDATION/phase2/ingestion_robustness.json`
- `results/VALIDATION/phase2/realpdf_pymupdf.json`, `realpdf_pymupdf_console.txt`, `provisional_heading_gold.json`
- `results/VALIDATION/phase2/router_live_down.json`, `router_live_down_console.txt`
- `results/VALIDATION/phase2/schema_validation.json`, `schema_validation_console.txt`
- `results/VALIDATION/phase2/papermage_install.txt`, `papermage_install_dryrun.txt`, `papermage_blocker.json`, `papermage_raw_pdfplumber.json` (if completed)
- `results/VALIDATION/phase2/m2_integration_and_absence.json`, `m2_integration_and_absence_console.txt`
- `results/VALIDATION/phase2/grobid_outputs/` (TEI + parsed JSON for 30 PDFs), `realpdf_grobid.json`, `grobid_pytest_live.txt`, `grobid_live_console.txt`, `router_live_up.json`, `router_live_up_console.txt`
- `results/VALIDATION/phase2/parser_comparison.{json,md}`
- Scripts: `results/VALIDATION/scripts/{collect_env.py,run_m2_ingestion_robustness.py,run_m2_realpdfs.py,run_m2_router.py,run_m2_schema_validation.py,run_m2_integration_checks.py,run_m2_papermage_raw.py,run_m2_grobid_live.py,run_m2_router_live_up.py,make_parser_comparison.py}`

## 5. Fixed-format report (2026-12-21 remediation update; supersedes baseline block below)

**DONE:** Batch A PyMuPDF/heading/reference/contract fixes + regression tests (30-PDF final rerun: 30/30 ok, P 0.6808 / R 0.9285 / F1 0.7697 provisional, 0 missing metadata, 0 refs<10, 1,340/1,340 `b<id>` markers, 0 leaks, provider `parsed`); Batch B GROBID version evidence + digest pin + live pytest 5 passed and 30-PDF rerun 30/30 ok (P 0.5956 / R 0.7391 / F1 0.6686 provisional, 1,800/1,800 `b<id>`, 1 leak); Batch C 21-paper heading human-review pack rebuilt (`human_verified=false`, validated metrics null); Batch D VILA papermage adapter + 8 unit tests + documented 4-reference-PDF subset comparison (heuristic-blocks deviation, not stock CoreRecipe); Batch E retrieval package + 80 unit tests + live refs/links evidence (`M2-040…046`) with blockers preserved.  
**EVIDENCE:** `results/VALIDATION/phase2/` (final `realpdf_pymupdf.json`, `realpdf_grobid.json`, `papermage_vila_results.json`, `parser_comparison.{json,md}`, `heading_review_*`), `results/M2-022/`, `results/M2-040…046/`, `docs/M2_RETRIEVAL_REPORT.md`, `reports/M2_REMEDIATION_REPORT.md`, unit logs under `phase2/pytest_*.txt`.  
**TESTS EXECUTED:** 29 PyMuPDF parser tests; 8 Papermage adapter tests; 80 retrieval tests; heading/TEI/router tests; live GROBID pytest (5) + 30-PDF batch; 30-PDF PyMuPDF batch; 4-PDF VILA subset; retrieval live smoke/dedup/PDF-fetch/links runs; full unit suite (see final remediation log).  
**TESTS PASSED:** targeted suites 29 + 8 + 80 passed; GROBID live pytest 5 passed; PyMuPDF 30/30 ok + schema valid; GROBID 30/30 ok + schema valid; dedup 25 TP / 0 FP / 0 FN / 25 TN (P=R=1.0); PDF fetch 10/10; S2 refs live 200, 9/10 link papers OK; Papermage VILA subset results in report (status per paper in JSON).  
**TESTS FAILED:** no targeted test failures; residual quality: GROBID 1/30 reference leak + no paragraph bbox coords; provisional/unsigned heading gold; stock CoreRecipe unusable + full 30-PDF VILA not run; live S2 search HTTP 429 / 1 link paper ERROR.  
**TESTS NOT RUN:** M2-011 human gold / validated P/R/F1; M2-030 official harness; stock CoreRecipe + full 30-PDF papermage; M2-044 live search metrics + human P@10; M2-047 chunking; M2-050 storage; M2-060/061 optional; M2-062 batch pipeline; M2-063 API; M2-070 e2e; all M3 tasks.  
**MATURITY:** Batch A/B/E `TESTED`; Batch C `PENDING-EXTERNAL` (human review); Batch D `IMPLEMENTED / PARTIAL (subset)`; M2 overall **NOT VALIDATED / NOT ACCEPTED**.  
**BLOCKED:** B-01 (narrowed: stock CoreRecipe/full papermage run), B-02 (narrowed: S2 API key/429, manual P@10), B-03 (human gold + M2-030), B-04 (M2-047/050/062/063/070), B-13 (acceptance); B-05/B-06/B-14 resolved 2026-12-21; M3 blockers B-07…B-12 unchanged.  
**NEXT:** human review/sign-off of heading gold + review pack; S2 API key and manual P@10; decide papermage isolated-env/heuristic-blocks deviation and whether full 30-PDF VILA run is required; implement remaining M2 pipeline/storage/API/e2e; no M3 implementation before approvals.  
**QUESTIONS:** (a) approve isolated pinned VILA env + documented heuristic-blocks deviation, or require stock CoreRecipe/full 30-PDF run? (b) provide Semantic Scholar API key / accept 429-limited live evidence? (c) review and sign 21-paper heading pack to obtain validated gold? (d) priority for remaining M2-047/050/062/063/070 vs M3 prerequisites?

## 6. Fixed-format report (2026-12-20 baseline, historical)

**DONE:** Independent Phase 1 baseline (313 passed / 5 skipped; M2 unit 166 passed); ingestion robustness 15/15 + corpus 26/26; PyMuPDF real-PDF batch 30/30 with latency/memory/schema and provisional heading/section metrics; router fallback/cache measurements with GROBID down; schema/contract validation; papermage install + blocker analysis + raw PDFPlumber probe 30/30 (supplementary only); M1→M2 ingest→parse flow; absence audit for 32 expected paths; **live GROBID 30/30 with TEI/parsed saved, live pytest 5 passed, router with GROBID up 30/30, parser comparison table**.  
**EVIDENCE:** `results/VALIDATION/phase1/` and `results/VALIDATION/phase2/` (files listed in §4).  
**TESTS EXECUTED:** baseline pytest (313 passed, 5 skipped), M2 unit subset (166 passed), ingestion robustness cases (15), corpus ingest (26), PyMuPDF real PDFs (30) + robustness (10), router live-down (26 auto + forced/cache/edge cases), schema checks, M1→M2 ingest→parse (26), papermage raw probe (30), **live GROBID pytest (5 passed), live GROBID batch (30), router live-up (30)**.  
**TESTS PASSED:** 313 pytest (5 skipped at baseline, now superseded by 5 live GROBID passed); 166 M2 unit tests; 15/15 ingestion robustness; 26/26 corpus ingest; 30/30 PyMuPDF parse status ok (quality FAILED - see defects); 26/26 fallback/schema; schema export/round-trip/TEI fixture checks; **5/5 live GROBID tests; 30/30 live GROBID parse ok + schema valid; 30/30 router-auto via GROBID (0 fallback); cache second pass 18.32 ms**.  
**TESTS FAILED:** PyMuPDF structural quality (heading precision 0.1036, median 132.5 sections, 25/30 papers <10 refs, 9/30 missing abstract, 4/30 missing authors, 1545/1545 citation markers non-`b<id>`); GROBID residual quality issues (provisional heading F1 0.6604, precision 0.5877, recall 0.7306; 1/30 reference leak; 10/1,805 non-`b<id>` markers; coords coverage 0.0; `metadata.provider="upload"`); M2-031 mandatory papermage comparison not runnable (adapter absent, CoreRecipe import fails, env conflict).  
**TESTS NOT RUN:** M2-011 human gold/section accuracy against human labels; M2-030 harness; M2-031 papermage comparison; M2-040-046 semantic scholar/links; M2-044 retrieval eval; M2-047 chunking; M2-050 storage; M2-060/061 optional analysis; M2-062 batch pipeline; M2-063 API; M2-070 integration; all M3 tasks.  
**MATURITY:** M2-001/002/010/020 `TESTED`; M2-021 `TESTED` with severe quality defects (not VALIDATED); **M2-022/023/024 `TESTED` live (not VALIDATED - no human gold)**; M2-011/030/031/040-070 `PLANNED` or `PLANNED/BLOCKED`; no `VALIDATED`/`ACCEPTED` at requirement level; M2 overall **NOT VALIDATED / NOT ACCEPTED**.  
**BLOCKED:** (1) M2-031 papermage adapter absent + `smashed`/predictors conflict; (2) M2-040-046 retrieval code absent + S2 search HTTP 429 unauthenticated + no API key; (3) M2-011 parser gold/test set absent and M2-030 harness absent; (4) M2-050/062/063/070/047 absent. (Live GROBID blocker cleared; residual note: image tag `0.8.1` reports version `0.8.2-SNAPSHOT`.)  
**NEXT:** M2 findings reported (this document). Phases 3-5 artifacts: `M3_READINESS_REPORT.md`, `MODEL_COMPARISON_REPORT.md`, `BLOCKER_REGISTER.md`, `FAILED_TEST_REPORT.md`, `LATENCY_RESOURCE_REPORT.md`, `TRACEABILITY_MATRIX.md`, `REPRODUCTION_COMMANDS.md`; Phase 4 review pack regenerated with GROBID columns; human owner/guide review and M3 approvals remain external.
**QUESTIONS:** For the owner/guide: (a) confirm whether papermage may run in a separate isolated environment with its pinned `transformers==4.31.0`/`tokenizers==0.13.3`/`smashed==0.1.10` predictors or provide an approved alternative; (b) confirm access to a Semantic Scholar API key (otherwise search endpoint remains 429); (c) provide or approve the M2-011 parser test set and human-verified headings; (d) confirm whether the `metadata.provider="upload"` vs contract `"parsed"` deviation and PyMuPDF non-`b<id>` citation markers should be fixed by implementation before validation.
