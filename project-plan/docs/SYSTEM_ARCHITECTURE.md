# SYSTEM_ARCHITECTURE.md

## 1. Principles
Modular, replaceable adapters; preserve existing gap engine; provenance first; CPU-feasible; simplest thing that satisfies the requirement (R-01…R-09).

## 2. Repository layout (target; created by implementation tasks)

```
repo/
├── config/settings.yaml
├── data/                      # gitignored: pdfs/, cache/, db
├── results/                   # evidence of runs, per task id
├── src/csmc07/
│   ├── schemas.py             # Pydantic contracts (DATA_AND_API_CONTRACTS.md)
│   ├── config.py
│   ├── ingestion/             # M2-A: validate.py, store.py
│   ├── parsing/               # M2-B: base.py, grobid.py, pymupdf_parser.py, router.py, tei.py
│   ├── retrieval/             # M2-D: base.py, semantic_scholar.py, normalize.py, dedup.py
│   ├── analysis/
│   │   ├── taxonomy.py        # anchors + 5 gap categories (moved from gap_engine)
│   │   ├── gap_engine.py      # M2-E/M3: wrapped legacy logic accepting ParsedPaper
│   │   └── extraction.py
│   ├── summarization/         # M3-A: base.py, t5.py, bart.py, pegasus.py, chunking.py
│   ├── comparison/            # M3-C/D: matrix.py, synthesis.py
│   ├── evaluation/            # metrics, runners, human-eval sheets
│   ├── pipeline.py            # orchestration with per-paper isolation
│   ├── storage/               # SQLAlchemy models (SQLite default)
│   └── api/                   # FastAPI app
├── legacy/                    # untouched copy of Pavan/*.py for reference
├── frontend/                  # M3-E
├── tests/
├── docker/ (grobid compose)
└── scripts/
```
Legacy folders (`Gnana Prasuna/`, `Pavan/`) are NOT deleted or edited; new code imports logic by copy with attribution, and tests compare outputs to legacy.

## 3. Flow

```
Topic ─► RetrievalProvider(SemanticScholar) ─► normalize ─► dedup ─► PaperRecord[]
PDF upload / OA PDF URL ─► validate ─► store ─► ParserRouter
        ParserRouter: GROBID ──fail/low-quality──► PyMuPDF fallback
        ─► ParsedPaper (metadata, sections[page], references, parser info)
ParsedPaper ─► GapEngine(extract + classify, provenance)  ─┐
            ─► Summarizer(T5|BART|PEGASUS, chunked)       ─┼► PaperAnalysis
            ─► Extraction (contrib/method/limit/future)   ─┘
PaperAnalysis[] ─► ComparisonMatrix ─► GapSynthesis (cross-paper, evidence-linked) ─► Report/UI
```

## 4. Components and responsibilities

| Component | Responsibility | Key interface |
|---|---|---|
| Ingestion | Validate (extension, `%PDF` magic, size ≤ 50 MB, openable), hash (SHA-256), assign `paper_id`, store original | `ingest_pdf(path|bytes)->IngestResult` |
| Parser adapters | Convert PDF → `ParsedPaper` | `PdfParser.parse(path)->ParsedPaper` |
| Router | Try GROBID, apply quality gate, fall back, record `parser_info` and errors | `parse_with_fallback()` |
| Retrieval provider | Search + fetch metadata | `PaperSearchProvider.search(query,limit)->list[PaperRecord]` |
| Normaliser/Dedup | Canonical DOI/arXiv/S2 IDs, title key; merge records | `deduplicate(records)` |
| Gap engine | Sentence-level discourse extraction + gap taxonomy, now **with provenance and min-threshold** | `GapEngine.analyze(ParsedPaper)->GapAnalysis` |
| Summariser | Chunk → summarise → merge | `Summarizer.summarize(ParsedPaper)->Summary` |
| Comparison | Aligned table by dimension (problem, method, dataset, metric, result, limitation) | `build_matrix(list[PaperAnalysis])` |
| Gap synthesis | Cluster limitation/future-work statements across papers; rank by support count | `synthesize_gaps(...)` |
| Pipeline | Orchestrate; per-paper try/except; produce `BatchResult` | `run_batch()` |
| API | REST for frontend | see contracts |
| Storage | Persist records for reproducibility | SQLAlchemy |

## 5. Error handling and fallback
- Parser: GROBID unreachable/timeout/HTTP 5xx/empty body → fallback PyMuPDF; mark `parse_status="fallback"`; both errors listed.
- Quality gate: GROBID result accepted only if title non-empty AND ≥ 3 body sections AND body chars ≥ 3000, else fallback (thresholds configurable).
- Retrieval: retry with exponential backoff on 429/5xx (max 5), respect `Retry-After`; cache responses; return partial results with `errors[]`.
- Batch: every stage returns `Result{ok,value,error}`; failures logged and surfaced per paper.

## 6. Storage
SQLite via SQLAlchemy for dev (zero setup); schema compatible with PostgreSQL (OPTIONAL swap). Original PDFs on disk under `data/pdfs/<paper_id>.pdf`. Parsed JSON cached under `data/cache/parsed/<paper_id>.<parser>.json`.

## 7. Background jobs
Not required. Use FastAPI `BackgroundTasks` + job table for long runs. Redis/Celery is OPTIONAL (see TECHNOLOGY_DECISIONS).

## 8. Frontend
Minimal UI (decision pending Q-04): consume REST; screens: Search, Paper list/select, Upload, Paper analysis (summary, extracted elements, gaps w/ evidence), Comparison matrix, Cross-paper gaps, Export (Markdown/JSON; PDF/DOCX OPTIONAL).

## 9. Security/privacy
Uploaded PDFs are local; no PDFs sent to third-party services except the user's own GROBID container. Semantic Scholar queries send only query text. API keys from env.


## 10. Extensibility to M4–M10 (2026-12-18)
Layers (dependencies point downward only): `api/` (thin, optional) → `pipeline/` (orchestration) → domain services (`parsing`, `retrieval`, `summarization`, `llm`, `evaluation`, `data`) → `schemas`, `config`, `storage`. Future modules plug in as new domain packages (`structured/` M4, `limitations/` M5, `gaps/` M6, `comparison/` M7, extra metrics M8) using only `schemas`, `Repo`, the `Summarizer`/`LLMClient`/embedding registries and the persisted artefacts listed in `docs/FUTURE_MODULE_ALIGNMENT.md` §5. Not building now: templates, RAG, clustering, FAISS, UI. Every layer boundary is covered by contract tests and the import-lint test (INT-043).
