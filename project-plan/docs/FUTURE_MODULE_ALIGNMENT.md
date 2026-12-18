# FUTURE_MODULE_ALIGNMENT.md

How M0–M3 (built now) must be shaped so M4–M10 can be added **without rewriting them**. Source: `docs/OFFICIAL_MODULE_PLAN.md`. Written 2026-12-18.

**Evidence limit:** M4–M10 are known only from the official table (one line of sub-modules each); there is no detailed spec. Where a requirement below is an inference about what a future module will need, it is marked *(inferred)*. Future agents must re-check against their own module text.

**Status vocabulary (use everywhere, incl. `STATUS.md`):**
`IMPLEMENTED` (code exists) → `TESTED` (automated tests pass) → `VALIDATED` (experiment/evaluation run, evidence in `results/`) ; `PENDING-EXTERNAL` (needs GPU, network key, human annotation/approval). Never skip a level in a claim.

---
## 1. The final system (official abstract + table)

```
 papers (PDF / topic query)
   │  M2  parse (GROBID | papermage | PyMuPDF) → sections, references, pages        ──┐
   │  M2  Semantic Scholar: citations + references → related-paper links              │ ParsedPaper + PaperLinks + chunks
   ▼                                                                                  │ (persisted, provenance-rich)
 M4 structured summary  (section mapping → template filling with BEST model → TLDR)  ◄┘
 M5 limitations         (explicit extraction + citation-aware RAG generation; BAGELS/LimitGen eval)
 M6 future work + gap map (extraction, FutureGen refinement, BERTopic clusters, gap = cluster not addressed by later citing papers)
 M7 multi-paper comparison (column-wise retrieval → tables with evidence links; Multi-XScience; PaperQA2 comparison)
 M8 evaluation          (ROUGE/BERTScore, AlignScore/SummaC, coverage F1, human study + κ, bootstrap CIs)
 M9 web app             (FastAPI + GROBID service; React views with evidence links; Streamlit; Docker)
 M10 manuscript/release (corrected references, results vs BAGELS/ref[1], limitations, release code+splits)
 Foundations built now:  M0 definitions/math · M1 protocol+datasets+recent test set · M2 parsing+retrieval · M3 models compared → BEST model
```

## 2. What M1–M3 contribute to the final system (one line each)
- **M0:** the operational gap definition (used by M5/M6/M8), base-paper protocol, math for reviews.
- **M1:** every dataset/split used later (arXiv/PubMed, SciTLDR, Multi-XScience, BAGELS, LimitGen), licences, data cards, contamination-controlled recent set, pre-registered numeric targets.
- **M2:** the *only* path from a PDF/topic to structured, provenance-carrying paper objects and related-paper links; persistent storage; chunking.
- **M3:** fine-tuned summarisers (per dataset), long-input baselines, LLM client, section-wise summarisation, evaluation harness, the **best-model decision** that M4 consumes.

---
## 3. Per-module requirements: what M1–M3 must provide vs what stays in the future module

### M4 — Structured Summary (4.1 section mapping problem/method/data/results · 4.2 template filling with best model · 4.3 TLDR line (SciTLDR))
| M1–M3 must provide | Task | Stays in M4 |
|---|---|---|
| `Section.heading_norm` (shared normaliser) + per-paragraph page + `ParsedPaper.full_text` | M2-020/023/021 | mapping heading_norm → {problem, method, data, results} rules + fallback classifier; template design; per-field metrics |
| Section-wise summaries with `per_section` text kept | M3-108/114 | template filling prompts/logic |
| `config/summarizers.yaml` registry with names `best`, `best_tldr` (not hard-coded model ids) | M3-113/114 | choosing fields-specific models if desired |
| A **SciTLDR-fine-tuned adapter saved** (every fine-tuned run keeps its adapter + config) | M3-105/106/107 | TLDR line generation + evaluation |
| `Summarizer` interface independent of model family | M3-114 | — |
| Saved per-document metrics format (for "per-field ROUGE") | M3-111 | per-field ROUGE and factuality (M8 tools) |
**Do not** build: structured-summary templates, field extractors.

### M5 — Limitation Extraction & Generation (5.1 explicit extraction · 5.2 citation-aware RAG generation · 5.3 BAGELS coverage-F1, LimitGen-Syn eval)
| Must provide | Task | Stays in M5 |
|---|---|---|
| **BAGELS and LimitGen loaders + splits** (official M1 1.3), licence status, data cards | M1-007 (now MAND), M1-011 | BAGELS code integration, coverage-F1 evaluation, LimitGen-Syn runs |
| Sections with `heading_norm == "limitations"/"discussion"/"conclusion"` and paragraph text | M2-020/023 | explicit limitation extraction rules |
| In-text citation markers → `Reference` links, and **citation contexts** (from GROBID + S2 `contexts`) | M2-023/045/046 | citation-aware RAG retrieval and prompts |
| `PaperLinks` (references/citations with abstracts, years) persisted | M2-046/050 | RAG corpus building |
| Generic **`LLMClient`** (Ollama) with fixed-prompt versioning, seed, retries; separate from summarisation code | M3-110 | limitation-generation prompts |
| Chunk store + embedding service/cache | M2-047 | retrieval policy |
| M0 gap/limitation definition | M0-002 | judge protocol, κ |
**Do not** build: limitation extractors/generators, RAG pipeline. The prototype `gap_engine.py` is a candidate seed for 5.1/6.1 (kept in `legacy/`, optional bridge M2-060).

### M6 — Future Work & Cross-Paper Gap Map (6.1 extraction · 6.2 FutureGen-style refinement · 6.3 BERTopic clusters · 6.4 gap = cluster not addressed by later citing papers)
| Must provide | Task | Stays in M6 |
|---|---|---|
| Citing-paper lists with **publication year/date, title, abstract, ids**, paginated beyond 100 (config limit) | M2-045/046 (+ `publication_date`) | "not addressed by later citing papers" test |
| Sentence/paragraph provenance (`paper_id, section_id, para_id, page, char offsets`) so clusters cite evidence | M2-023/047 | clustering, labelling |
| Embedding service + cache keyed by (text hash, model) | M2-047 | BERTopic configuration, coherence metrics |
| LLM client + FutureGen-style iteration hooks (prompt versioning) | M3-110 | refinement loop |
| M0 operational definition of "research gap" | M0-002 | gap-map construction |
**Do not** build: topic modelling, gap maps.

### M7 — Multi-Paper Comparison (7.1 column-wise retrieval task/method/data/metric/result/limitation · 7.2 tables with evidence links · 7.3 Multi-XScience evaluation; PaperQA2 comparison)
| Must provide | Task | Stays in M7 |
|---|---|---|
| Persisted **chunk store** (`Chunk` schema: chunk_id, paper_id, section_id, heading_norm, page, seq, text, token_count, coords) | M2-047 | FlagEmbedding/FAISS index, column-wise retrieval |
| Multi-paper batch API: `run_batch` returns per-paper isolation results + stable paper ids | M2-062 | table generation |
| Multi-XScience loaded, split and **fine-tuned adapter kept** | M1-006, M3-102/105–107 | Multi-XScience evaluation protocol for tables |
| Evidence coordinates (page + TEI coords/bbox) | M2-023 | evidence-link rendering |
| Pluggable embedding/rerank interface (no FAISS now) | M2-047 | FAISS, PaperQA2 comparison |
**Do not** build: comparison tables, FAISS, PaperQA2 integration. M2-081 (BM25/dense/RRF) stays optional.

### M8 — Evaluation (8.1 ROUGE/BERTScore · 8.2 AlignScore/SummaC · 8.3 coverage F1 · 8.4 human study)
| Must provide | Task | Stays in M8 |
|---|---|---|
| Evaluation harness with a **metric registry** (`register_metric(name, fn)`), per-document score files, bootstrap CI / paired tests utilities | M3-111 | AlignScore, SummaC, coverage F1, LLM judge, κ tooling, human-study sheets |
| All predictions stored (`preds_*.jsonl`) with ids so new metrics can be recomputed without regenerating | M3-105–110 | — |
| Frozen splits + protocol + seeds | M1-010, M3-104 | final full-scale runs |
| Recent-paper contamination set | M1-009 | final contamination analysis |
**Do not** build: factuality metrics, human study.

### M9 — Web Application (9.1 FastAPI + GROBID service · 9.2 React views with evidence links · 9.3 Streamlit prototype; Docker; latency per paper)
| Must provide | Task | Stays in M9 |
|---|---|---|
| **Core library with no web-framework imports**; `api/` is a thin optional layer; `import-linter`-style test enforces | M2-063, INT-043 | final API surface, auth, UI |
| OpenAPI-exported contracts, error envelope | M2-063 | extra endpoints for M4–M8 |
| `docker/docker-compose` with GROBID, volume layout, healthcheck | M2-022, M3-115 | frontend container, deployment |
| **Stage timing persisted** per paper (parse, links, summarise) → "latency per paper" | M2-062 | latency dashboards |
| Evidence objects (`Evidence` + coords) for UI linking | M2-023 | React rendering |
| Background-job-safe functions (pure, idempotent, cache by sha256) | M2-024/062 | queue (Celery) if needed |
**Do not** build: React/Streamlit UI.

### M10 — Manuscript & Release (10.1 refs · 10.2 results vs base paper/ref [1] · 10.3 limitations · 10.4 release code+splits)
| Must provide | Task | Stays in M10 |
|---|---|---|
| `m0/REFERENCES.bib` corrected | M0-004 | manuscript text |
| Publishable splits (ids + build scripts, licence-aware), data cards | M1-010/011 | release packaging |
| Results as CSV/MD regenerated by scripts; run summaries; env/seed logs | M3-111/113/115 | figures, LaTeX tables |
| Contamination + limitations statements | M1-009, M3-113 | write-up |
| BAGELS/ref[1] comparison notes (like-with-like) | M0-001, M3-113 | final comparison |

---
## 4. Future Module Readiness Matrix

"Readiness" = **target status at end of M3** and the check that proves it. Current state of the repo is "not started" unless noted (the existing prototype is in `Pavan/`, per handover, unverified).

| Current component | M1–M3 responsibility | Future dependent modules | Required interface / data | Readiness (target @ M3 end → verified by) |
|---|---|---|---|---|
| Licence registry (`m1/data/licence_registry.yaml`, `licences.py`) | One machine-readable licence answer per dataset/paper | M5, M7, M9, M10 | `is_use_permitted(id, use)`; evidence URLs | VALIDATED (tests + registry completeness) → INT-040 |
| Dataset loaders + frozen splits: arXiv/PubMed, SciTLDR, Multi-XScience | Deterministic subsets, sizes from `targets.yaml`, leakage checks | M4 (TLDR), M7 (Multi-XScience), M8, M10 | `data/m3/{ds}/{split}.jsonl` schema `{id,source,target,meta}`; split manifests | VALIDATED → INT-040 |
| BAGELS + LimitGen loaders/splits | Load, map labels, record licence, data cards (official 1.3) | M5, M6, M8 | `data/m1/bagels/*.jsonl` (+ label schema doc); or documented "not usable" | IMPLEMENTED+TESTED (PENDING-EXTERNAL if licence/data download blocked) → INT-040 |
| Recent-paper test set | Contamination-controlled list + overlap guard | M8, M10 | `recent_test_set.csv`; cutoff doc | VALIDATED (date + overlap tests) → INT-040 |
| Protocol, numeric targets, data cards | Pre-registered design | M8, M10 | `PROTOCOL.md`, `targets.yaml`, cards (script-generated) | VALIDATED; human approval PENDING-EXTERNAL → INT-040 |
| PDF intake + store | Validate, hash, store, stable `paper_id` | M4–M9 | `IngestResult`, `data/pdfs/{paper_id}.pdf`, sha256 | TESTED → INT-041 |
| `ParsedPaper` (+ router, GROBID/papermage/PyMuPDF adapters) | Sections, paragraphs w/ page+coords, refs, parser info | M4, M5, M6, M7, M9 | schema v1 + `Paragraph.coords`, `Section.heading_norm`, `ParserInfo` | VALIDATED (section-split accuracy on gold set) → INT-041 |
| Heading normaliser | Single mapping to canonical section labels | M4 (section mapping), M5/M6 (limitation sections) | `normalize_heading()` + tested list | TESTED → INT-041 |
| Reference + citation-marker extraction | `Reference`, marker→ref linking, citation context sentences | M5 (RAG), M6 (6.4) | `Paragraph.citation_markers`, `Reference.doi/title/year` | TESTED (+ marker-link rate reported) → INT-041 |
| Parser comparison (PyMuPDF/GROBID/papermage) | Evidence for router policy; failure statistics | M9 (service choice), M10 | `results/M2-030`, report | VALIDATED → INT-041 |
| Semantic Scholar client + `PaperLinks` | Search, citations, references, resolution, caching | M5 (RAG corpus), M6 (6.4), M7 | `PaperLinks`, `LinkedPaper`, `PaperRecord.publication_date`, pagination | VALIDATED (live smoke) / PENDING-EXTERNAL if no API access → INT-041 |
| Normaliser + dedup + `paper_id` rule | Canonical ids across providers/uploads | M5–M7, M9 | `canonical_key()`, merge log | TESTED → INT-041 |
| Chunk store + embedding service/cache (M2-047) | Deterministic provenance-preserving chunks; embedding interface + cache table | M5 (RAG), M6 (BERTopic), M7 (retrieval) | `Chunk` schema; `get_embedder(name)`; cache keyed `(sha1(text), model)` | TESTED → INT-042 |
| Storage layer (SQLite/SQLAlchemy `Repo`) | Persist papers, parsed JSON, links, chunks, runs, timings | M4–M9 | `Repo` methods; schema migrations notes; PostgreSQL-compatible | TESTED → INT-042 |
| Pipeline/batch (`run_batch`) | Per-paper isolation, stage timings, idempotent caching | M7, M9 | `BatchResult`, `StageTiming` persisted | TESTED → INT-042 |
| Training infra + equal-budget protocol | Reproducible fine-tuning, logs, params/time | M4 (best model), M8 | `runner`, `protocol.yaml` hash, `RunSummary` | IMPLEMENTED+TESTED (smoke); VALIDATED only where runs exist; PENDING-EXTERNAL (GPU) → INT-044 |
| Fine-tuned adapters per (model, dataset) | Keep every adapter + config + tokenizer | M4 (best, TLDR), M7 (Multi-XScience) | `models/{model}/{dataset}/adapter/` + `run_summary.json`; registry entry | PENDING-EXTERNAL until GPU runs complete → INT-044 |
| `Summarizer` interface + registry (`summarizers.yaml`; `best`, `best_tldr`) | Model-agnostic summarisation incl. LED/LongT5/LLM | M4, M7, M9 | `summarize(ParsedPaper)->Summary`; `per_section` | TESTED (tiny model) → INT-044 |
| Section-wise summarise-then-combine | Strategy implementation + evaluation | M4 (4.2) | `per_section` dict + section ids | VALIDATED where evaluated → INT-044 |
| Long-input adapters (LED, LongT5) | Baselines with equal budget | M4/M5 (long inputs, optional) | same `Summarizer` interface | TESTED; VALIDATED if run → INT-044 |
| `LLMClient` (Ollama) + prompts versioning | Local LLM baseline; reusable client | M5, M6 (6.2), M7 | `generate(prompt, params)`, prompt files `prompts/*.txt` with version | TESTED (mock) / VALIDATED on subsample → INT-044 |
| Evaluation harness + metric registry | ROUGE/BERTScore, bootstrap, paired tests, table generator | M4, M5, M8 | `register_metric`, per-doc score files, `preds_*.jsonl` | TESTED; VALIDATED when runs exist → INT-044 |
| Legacy gap engine (`legacy/`, optional M2-060 bridge) | Preserved, characterised, not extended | M5 (5.1), M6 (6.1) as seed | `GapAnalysis`-style output w/ provenance (only if bridge done) | Preserved/IMPLEMENTED (bridge OPTIONAL) → INT-045 |
| Core-vs-API layering | `src/csmc07/` free of FastAPI/UI imports; API thin | M9 | import-lint test; OpenAPI json | TESTED → INT-043 |
| Docker/GROBID compose | Reproducible services | M9, M10 | `docker/*.yml`, healthchecks | IMPLEMENTED (TESTED if Docker available) → INT-043 |
| Config + run registry + logging | Everything driven by YAML, seeds, env dumps | M8, M10 | `config/*.yaml`, `results/*/env.json` | TESTED → INT-040..044 |
| Reproducibility pack | Commands, versions, hashes | M8, M10 | `docs/M3_REPRODUCE.md`, `run_m3_all.sh` | IMPLEMENTED; non-GPU stages VALIDATED → FIN-005 |

---
## 5. Data that must be preserved (do not discard after M3)
1. Original PDFs (local only) + sha256; parsed JSON **per parser** with parser version; raw GROBID TEI XML (cheap; enables re-parsing and coordinates).
2. Paragraph-level page numbers + TEI `coords` (bbox) + char offsets; section ids/headings (raw and normalised); reference list; in-text citation markers; citation context sentences.
3. S2 paper ids, references/citations lists with year/publication date/abstract/influence flag/contexts; retrieval timestamps; raw API JSON cache.
4. Chunk records (deterministic) and embedding cache (not mandatory for all chunks).
5. Every fine-tuned adapter/tokenizer/generation config; `run_summary.json`; training logs; protocol hash; seeds; environment.
6. All generated predictions and per-document metrics (so M8 can add metrics without regeneration).
7. Frozen splits (ids), data-prep scripts and hashes; licence registry; data cards; contamination cut-off record.
8. Prompt files and LLM tags/digests used; Ollama generation params.
9. Stage timings per paper (parse, links, summarise), GPU/CPU info.

## 6. Deliberately deferred (do NOT build in M0–M3)
Structured-summary templates (M4) · limitation extraction/generation, RAG, LimitGen-Syn evaluation (M5) · future-work extraction, FutureGen loop, BERTopic, gap maps (M6) · column-wise retrieval, FAISS/FlagEmbedding, comparison tables, PaperQA2 (M7) · AlignScore/SummaC, human study, coverage-F1 (M8) · React/Streamlit UI, auth, deployment (M9) · manuscript (M10) · hybrid retrieval (M2-081 optional) · PostgreSQL/Celery (optional).

## 7. Integration constraints to respect now
- **One schema source** (`schemas.py`), versioned; future modules add models, never silently change v1 fields (use `schema_version` + CHANGELOG).
- **No hidden global state**: models loaded lazily via registries; configs via YAML.
- **Idempotent, cache-keyed stages** (sha256 + parser version + config hash) so M9 can call them from a queue.
- **Core library ≠ API**: no FastAPI/Streamlit imports under `src/csmc07/` except `api/`.
- **Licences**: registry consulted before any fetch/redistribution; releases (M10) rely on it.
- **GPU artefacts are outside git** (`models/` gitignored, tracked by registry with hashes/HF Hub ids).
- **Prompts are files**, versioned; never inline strings in code.
- **Do not hard-code model names**; use `config/summarizers.yaml` names.

## 8. Anti-"temporary implementation" rules
1. No script-only logic: anything reusable lives in `src/csmc07/` with tests; scripts are thin CLIs.
2. No ad-hoc JSON shapes: every persisted artefact validates against a Pydantic model or a documented JSONL schema.
3. No copy-pasted parsing/cleaning code: single `text_clean.py`, `headings.py`, `normalize.py`.
4. No result without a run record (`run_summary.json`/`env.json`).
5. No silent protocol deviation: flagged `PROTOCOL-DEVIATION`.
6. The legacy gap engine is **preserved**, not replaced; wrappers only.

## 9. Compatibility checks (tasks `INT-040 … INT-045`, see `tasks/INTEGRATION_TASKS.md`)
Run at checkpoints; outputs in `results/INT-04x/readiness.json` with per-requirement status {PASS, FAIL, PENDING-EXTERNAL}. They test that **artefacts and fields required by M4–M9 exist and are populated**, not that M4–M9 are built.
