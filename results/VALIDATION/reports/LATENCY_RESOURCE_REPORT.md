# Latency & Resource Consumption Report

**Captured:** 2026-12-20 (UTC)  
**Hardware:** Intel i7-1355U (10C/12T), 16.86 GB RAM, **no GPU** (`torch 2.5.1+cpu`)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`

All times are wall-clock around the project's own parser/ingestion calls (ms). Memory is Python
`tracemalloc` peak allocation (KB) per paper unless noted; RSS delta is reported separately where captured.
Same **30 real PDFs** (4 reference in `Pavan/` + 26 `data/corpus_pdfs/`, SHA-256 recorded) across parsers.

## 1. Parser / pipeline latency summary

| Stage / tool | N | Success | Median (ms) | p95 (ms) | Max (ms) | Total (s) | Median peak KB | Max peak KB | Source |
|---|---|---|---|---|---|---|---|---|---|
| PDF ingestion (`validate.ingest_pdf`) | 26 | 26/26 | 55.02 | 153.16 | — | — | — | — | `phase2/ingestion_robustness.json` |
| M1→M2 ingest | 26 | 26/26 | 67.43 | — | — | — | — | — | `phase2/m2_integration_and_absence.json` |
| M1→M2 parse (PyMuPDF) | 26 | 26/26 | 2,860.41 | — | — | — | — | — | `phase2/m2_integration_and_absence.json` |
| **PyMuPDF parser** (30 real PDFs) | 30 | 30/30 | **1,529.39** | **5,270.59** | **9,158.26** | **62.49** | **2,222.8** | **11,488.0** | `phase2/realpdf_pymupdf.json` |
| **GROBID parser** (30 real PDFs, live) | 30 | 30/30 | **9,455.08** | **20,870.16** | **39,409.08** | **358.89** | **2,681.3** | **18,018.4** | `phase2/realpdf_grobid.json` |
| papermage raw `PDFPlumberParser` (supplementary, token-only) | 30 | 30/30 | 20,384.26 | 188,195.93 | 248,132.88 | 1,370.76 | — | — | `phase2/papermage_raw_pdfplumber.json` |
| Router `prefer=auto` **GROBID down** (26 corpus) | 26 | 26/26 fallback | 5,975.36 | 11,552.71 | — | — | — | — | `phase2/router_live_down.json` |
| Router PyMuPDF forced first vs cached | 1 | ok | 5,576.69 → 531.69 (10.5×) | — | — | — | — | — | `phase2/router_live_down.json` |
| Router `prefer=auto` **GROBID up** (30 PDFs) | 30 | 30/30 ok (0 fallback) | 10,202.8 | 22,995.98 | 47,120.52 | 368.85 | — | — | `phase2/router_live_up.json` |
| Router `prefer=auto` **GROBID up**, 2nd pass cache (5 PDFs) | 5 | 5/5 ok | **18.32** | — | — | — | — | — | `phase2/router_live_up.json` |

**Interpretation:**
- PyMuPDF is fastest per paper (median ~1.5 s) but its outputs have severe structural quality defects (see
  `M2_TEST_REPORT.md` §2C and `FAILED_TEST_REPORT.md` F-01…F-06).
- GROBID is ~6.2× slower per paper at the median (9,455 ms vs 1,529 ms) but extracts far more usable structure:
  median 20 sections (vs 132.5), median 41 references (vs 2), provisional heading F1 0.66 (vs 0.19),
  and full metadata (0 missing title/abstract/authors vs 9 missing abstracts / 4 missing authors).
- papermage raw `PDFPlumberParser` is ~13× slower than PyMuPDF at the median and produces only tokens/pages
  (no sections/headings/references) — it is not a substitute for the mandatory M2-031 structure comparison.
- Router with GROBID up: 30/30 served by GROBID, 0 fallbacks, median 10.2 s; a cached second pass drops to
  18.32 ms. With GROBID down, auto falls back to PyMuPDF 26/26 (fallback frequency 1.0).

## 2. Robustness / edge-case latency (PyMuPDF)

| Case | Result | Time (ms) | Peak KB |
|---|---|---|---|
| corrupt PDF | failed `OPEN_FAILED` | 2.98 | 22.1 |
| missing file | failed `OPEN_FAILED` | 1.90 | 5.9 |
| blank/no-text | failed `NO_TEXT_LAYER` | 5.71 | 8.7 |
| image-only scanned | failed `NO_TEXT_LAYER` | 6.23 | 8.8 |
| large 120-page synthetic | ok | 479.44 | — |
| same, `max_pages=10` | ok | 30.78 | — |
| complex 2-column layout | ok | 10.91 | — |
| fixture synthetic_paper | ok | 26.65 | — |
| fixture two_column | ok | 9.19 | — |
| fixture no_text | failed `NO_TEXT_LAYER` | 4.83 | — |

Source: `phase2/realpdf_pymupdf.json` (`robustness`).

## 3. GROBID live service resource notes

- Docker container `csmc07-grobid`, image tag `grobid/grobid:0.8.1`, `JAVA_OPTS=-Xmx2g`, port 8070.
- Reported `/api/version`: **`0.8.2-SNAPSHOT`** (image tag vs internal version mismatch — recorded, not hidden).
- Startup time to `/api/isalive=true`: ~120 s after container start (recorded during live bring-up).
- Live pytest `-m grobid tests/integration/test_grobid_live.py`: **5 passed in 177.92 s**
  (`phase2/grobid_pytest_live.txt`).

## 4. Resource constraints affecting validation

- **No GPU**: `torch 2.5.1+cpu`, `torch.cuda.is_available()=False`, no `nvidia-smi`. All M3 GPU training cells
  are `PENDING-GPU-RUN` / `NOT IMPLEMENTED`.
- **RAM 16.86 GB**: large papermage raw parse peaked at 248 s wall time; no OOM observed, but total mass-parse
  time is high (1,370.76 s for 30 PDFs).
- **Disk/cache**: all validation runs used temporary cache directories; product `data/cache` untouched.

## 6. 2026-12-21 remediation update (supersedes §1 parser rows)

Final reruns after Batch A/B/D changes; baseline rows in §1 are retained for history.

| Stage / tool | N | Success | Median (ms) | p95 (ms) | Max (ms) | Total (s) | Median peak KB | Max peak KB | Source |
|---|---|---|---|---|---|---|---|---|---|
| **PyMuPDF parser** (30 real PDFs, final rerun) | 30 | 30/30 | **6,456.40** | **21,328.83** | **84,522.41** | **316.28** | **2,632.1** | **328,832.1** | `phase2/realpdf_pymupdf.json` (2026-12-21T04:17:26Z) |
| **GROBID parser** (30 real PDFs, live rerun) | 30 | 30/30 | **9,050.42** | **19,980.07** | **36,118.37** | **346.77** | **2,681.5** | **18,018.2** | `phase2/realpdf_grobid.json` (2026-12-21T03:37:53Z) |
| **Papermage VILA adapter** (4-reference-PDF subset, 86 pages) | 4 | 4/4 | **136,058.87** | **173,774.69** | **734,868.21** | **1,029.86** | **80,160.5** | **588,164.1** | `phase2/papermage_vila_results.json` |

- PyMuPDF final metrics: median 23.5 sections, median 41.0 refs, 0/30 papers <10 refs, citation markers 1,340 all `b<id>`, 0 leaks, schema valid 30/30.
- GROBID live rerun: median 20.0 sections, median 41.0 refs, citation markers 1,800 all `b<id>`, 1/30 reference leak, schema valid 30/30.
- Papermage VILA subset ran in an isolated pinned env (CPU, no GPU; predictor load 28,102.6 ms separately): 4/4 ok,
  schema valid, 0 missing metadata, 169/169 `b<id>` markers, 0 reference leaks; median 25.0 sections / 36.5 refs;
  provisional accuracy 0.9074 over the 2 subset papers with outlines. Exact per-paper timings/entity counts are in
  `phase2/papermage_vila_results.json` and the remediation report. This is not stock `CoreRecipe` (heuristic blocks)
  and does not cover the full 30 PDFs; baseline raw `PDFPlumberParser` and router GROBID-up rows in §1 were not rerun.
  Same-subset medians: PyMuPDF 2,627.7 ms, GROBID 6,951.13 ms, Papermage VILA 136,058.87 ms.

## 7. Fixed-format block (historical baseline; see §6 and remediation report)

**DONE:** Measured latency and peak memory for ingestion, M1→M2 flow, PyMuPDF (30 PDFs + robustness), router down/up, papermage raw probe, and live GROBID; recorded service resource notes.  
**EVIDENCE:** `phase2/ingestion_robustness.json`, `phase2/m2_integration_and_absence.json`, `phase2/realpdf_pymupdf.json`, `phase2/realpdf_grobid.json`, `phase2/papermage_raw_pdfplumber.json`, `phase2/router_live_down.json`, `phase2/router_live_up.json`, `phase2/grobid_pytest_live.txt`.  
**TESTS EXECUTED:** timing/memory capture alongside functional runs.  
**TESTS PASSED:** measurements completed for all executed stages.  
**TESTS FAILED:** none for measurement capture; quality failures are in `FAILED_TEST_REPORT.md`.  
**TESTS NOT RUN:** M3 training/inference latency (no M3 code/GPU).  
**MATURITY:** N/A (measurement report).  
**BLOCKED:** M3 resource measurements (no code/GPU).  
**NEXT:** once M3 exists, record GPU/CPU usage, wall time, peak memory, and per-paper inference time per model.  
**QUESTIONS:** none.
