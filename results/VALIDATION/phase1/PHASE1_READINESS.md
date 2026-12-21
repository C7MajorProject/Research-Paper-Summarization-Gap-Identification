# Phase 1 — Test Readiness & Requirement-to-Test Matrix

**Captured:** 2026-12-20 (UTC)
**Repository:** `agent/m0-m3` @ `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`
**Role:** independent testing/validation engineer (no product code or frozen-protocol changes)
**Evidence:** `results/VALIDATION/phase1/env.json`, `results/VALIDATION/phase1/test_baseline.txt`,
`results/VALIDATION/phase1/requirement_to_test_matrix.json`

## 1. What exists at the start of validation

### 1.1 Source and task implementation inventory (inspection only)

| Area | Present in `src/csmc07/` | Absent |
|---|---|---|
| Scaffold/config/schemas | `config.py`, `schemas.py`, `protocols.py`, `licences.py`, `manifest.py`, `targets.py` | — |
| M2 ingestion | `ingestion/validate.py`, `ingestion/store.py` | — |
| M2 parsing | `parsing/{base,headings,text_clean,pymupdf_parser,grobid,grobid_parser,tei,router}.py` | `parsing/papermage_parser.py`, `parsing/chunking.py` |
| M2 retrieval | — | `retrieval/{base,http,semantic_scholar,normalize,dedup,pdf_fetch,semantic_scholar_graph,links}.py` |
| M2 storage / API / batch | — | `storage/{models,repo}.py`, `api/`, `pipeline.py` |
| M2 analysis (optional bridge) | — | `analysis/{taxonomy,embeddings,gap_engine,legacy_adapter}.py` |
| M2 evaluation | — | `evaluation/parser_eval.py`, `scripts/run_parser_eval.py`, `scripts/run_retrieval_eval.py`, `scripts/demo_m2.py` |
| M3 training/infra | — | `train/*`, `notebooks/colab_finetune.ipynb`, `config/m3/base.yaml`, `config/m3/protocol.yaml`, `Makefile` |
| M3 data loading | — | `data/summ_datasets.py`, `scripts/prepare_m3_data.py` |
| M3 models/summarisation | — | `summarization/*`, `llm/client.py`, `prompts/`, `config/m3/{bart,t5,pegasus,led,longt5,llm}.yaml` |
| M3 evaluation | — | `evaluation/{summ_metrics,compare}.py`, `scripts/make_comparison_table.py`, `scripts/run_baselines.py`, `scripts/run_llm_baseline.py`, `config/summarizers.yaml` |

### 1.2 Existing test baseline (re-run by validator)

- Command: `python -m pytest -o addopts="" -q --tb=no`
- Result: **313 passed, 5 skipped** (saved `results/VALIDATION/phase1/test_baseline.txt`).
- The 5 skipped are the live GROBID tests (`tests/integration/test_grobid_live.py`), skipped because no GROBID service was running at baseline time.
- Existing passing unit tests cover: config, schemas (11), ingestion (13), headings (51 param cases),
  text_clean (15), PyMuPDF parser (15), GROBID client mocked (10), TEI converter on synthetic
  fixture (18), router mocked (16), legacy characterisation (6), M1/M0 data/targets/closure tests.
- No existing tests for: papermage, parser evaluation metrics, section-split accuracy,
  Semantic Scholar, normalisation/dedup/PDF fetch/links, storage, API, batch pipeline,
  chunking/embeddings, any M3 training/inference/evaluation/Ollama/summarisation code.

### 1.3 Environment and hardware (from `env.json`)

| Item | Value |
|---|---|
| OS / Python | Windows 11, Python 3.10.7 (global); project editable-installed `csmc07 0.1.0` |
| CPU / RAM | 13th Gen Intel i7-1355U, 10 cores / 12 threads, 16.86 GB RAM |
| GPU | **none**: `nvidia-smi` absent; `torch 2.5.1+cpu`, `torch.cuda.is_available() == False` |
| Docker | Docker 29.1.3 daemon running (upstream containers present) |
| Ollama | 0.40.22 installed; models present: `qwen3:8b` (5.2 GB), `qwen2.5-coder:7b` (4.7 GB) |
| Key packages | transformers 4.46.3, peft 0.13.2, accelerate 1.0.1, datasets 3.0.1, sentencepiece 0.2.0, torch 2.5.1+cpu, PyMuPDF 1.28.2, lxml 6.2.1, rapidfuzz, httpx 0.28.1, fastapi 0.115.6, SQLAlchemy 2.0.36, rouge-score 0.1.2 |
| Missing packages | `bert-score` (PyPI 0.3.13 available), `papermage` (PyPI 0.20.0 available), `semanticscholar` (PyPI 0.12.0 available) |
| Secrets | `SEMANTIC_SCHOLAR_API_KEY` absent; `HF_TOKEN` absent |
| Git tags | `protocol-m1-v1` only; **no `protocol-v1` tag** (M3-104 not started) |
| Data available locally | 4 reference PDFs in `Pavan/`; 26 corpus PDFs in `data/corpus_pdfs/`; 63 PDFs in `data/recent_pdfs/`; LimitGen cache in `data/limitgen/` |
| Network probes | PyPI reachable; Semantic Scholar live Graph API `GET /paper/search` → **HTTP 429** without API key (re-confirmed 2026-12-20); Docker Hub `grobid/grobid:0.8.1` manifest reachable |

## 2. Task classification (Phase 1 pre-validation)

Status vocabulary: `PLANNED` (no code) · `IMPLEMENTED` (code, not verified by tests here) ·
`TESTED` (automated tests pass with saved log) · `VALIDATED` (real-data evaluation with evidence) ·
`ACCEPTED` (owner/guide sign-off; none exists). `BLOCKED` is noted with the exact blocker.

### 2.1 M2 tasks

| Task | Requirement | Status at Phase 1 | Evidence / blocker |
|---|---|---|---|
| M2-001 | scaffold, config, schemas, CI | TESTED | `results/M2-001/`, 25 schemas in `docs/schemas/`, CI workflow present; baseline tests pass |
| M2-002 | legacy snapshot + characterisation | TESTED | `results/M2-002/`, 6 characterization tests pass |
| M2-010 | PDF intake & validation | TESTED | `results/M2-010/`, 13 unit tests pass |
| M2-011 | representative parser test set with manual ground truth | **PLANNED** | no `tests/parser_testset/`; no gold JSON; no human-verified headings |
| M2-020 | heading normaliser | TESTED | `results/M2-020/`, 51 parametrised cases pass |
| M2-021 | PyMuPDF structured parser | TESTED | `results/M2-021/`, unit tests + 4 reference PDFs summary; independent real-PDF validation pending |
| M2-022 | GROBID service (Docker) + client | **IMPLEMENTED** (mocked TESTED; live pending) | client + compose + 10 mocked tests; live TEI not yet run (Docker daemon now running; validator starting container) |
| M2-023 | TEI → ParsedPaper converter | **IMPLEMENTED** (synthetic TESTED; live pending) | 18 tests pass on synthetic TEI; live GROBID TEI pending |
| M2-024 | parser router with fallback + quality gate | **IMPLEMENTED** (mocked TESTED; live pending) | 16 mocked tests; live fallback not yet validated |
| M2-030 | parser evaluation harness and report; section-split accuracy | **PLANNED** | no `evaluation/parser_eval.py`, `scripts/run_parser_eval.py`, `results/M2-030/`, `docs/M2_PARSER_COMPARISON_REPORT.md` |
| M2-031 | papermage adapter + comparison (**MANDATORY**) | **PLANNED / BLOCKED** | no `parsing/papermage_parser.py`; `papermage` not installed (PyPI 0.20.0 exists — install attempted in Phase 2) |
| M2-040 | Semantic Scholar client | **PLANNED / BLOCKED** | no `retrieval/` module; `semanticscholar` not installed; live S2 API HTTP 429 unauthenticated, no API key configured |
| M2-041 | metadata normaliser | **PLANNED** | module absent |
| M2-042 | deduplicator | **PLANNED** | module absent |
| M2-043 | OA PDF fetcher with licence guard | **PLANNED** | module absent |
| M2-044 | retrieval evaluation | **PLANNED** | script/report absent |
| M2-045 | S2 citations + references | **PLANNED / BLOCKED** | module absent; live S2 429 / no key |
| M2-046 | related-paper links (`PaperLinks`) | **PLANNED / BLOCKED** | module/table absent; depends on M2-045 |
| M2-047 | chunk store + embedding service | **PLANNED** | `parsing/chunking.py`, embedding cache, chunks table absent |
| M2-050 | storage layer | **PLANNED** | `storage/` absent |
| M2-060/061 | gap-engine adapter + legacy converter (OPTIONAL, not official M2) | **PLANNED** | modules absent (optional; out of mandatory critical path) |
| M2-062 | batch pipeline with isolation | **PLANNED** | `pipeline.py` absent |
| M2-063 | API endpoints | **PLANNED** | `api/` absent |
| M2-070 | M2 integration test + completion report | **PLANNED** | `tests/integration/test_m2_end_to_end.py` absent; no `docs/M2_COMPLETION_REPORT.md` |
| M2-080/081 | OpenAlex / rerankers (OPTIONAL, gated) | **PLANNED** | gated after M2-070; absent |

### 2.2 M2 official requirements (OFFICIAL_REQUIREMENTS §4)

| Official item | Required evidence | Status at Phase 1 | Blocker / planned test |
|---|---|---|---|
| 2.1 GROBID sections + references | live service + TEI→ParsedPaper tested; ≥10-paper gold; section-split accuracy reported (VALIDATED) | **IMPLEMENTED / partially TESTED** (mocked); live pending | No gold set (M2-011); live GROBID testable now (Docker running) |
| 2.2 papermage comparison (MANDATORY) | adapter on same gold set, same metrics in report, or exact installer blocker | **PLANNED / BLOCKED** | adapter missing; install attempted in Phase 2; no gold set |
| 2.3 Semantic Scholar citations + references | client TESTED (mocks) + live smoke run, or PENDING-EXTERNAL (API access) | **PLANNED / BLOCKED** | no client code; S2 API 429 unauthenticated; no API key |
| Deliverable: parsed papers with related-paper links | `PaperLinks` for test set; match rate vs GROBID refs | **PLANNED / BLOCKED** | depends on M2-045/046; absent |
| Metric: section-split accuracy | per parser on human-verified gold | **PLANNED** | no gold (M2-011) and no harness (M2-030) |
| Integration with M1 | manifest PDFs → parse → links without manual steps | **PARTIAL** (ingest/parse inputs exist) | M1 corpus PDFs and manifest exist; links/pipeline absent; ingest+parse flow testable |

### 2.3 M3 tasks

| Task | Requirement | Status at Phase 1 | Evidence / blocker |
|---|---|---|---|
| M3-101 | experiment infrastructure + compute plan | **PLANNED** | no `train/`, notebook, `config/m3/base.yaml`, `docs/M3_COMPUTE_PLAN.md`, `Makefile` |
| M3-102 | data loading/preprocessing for fine-tuning | **PLANNED / BLOCKED** | no `data/summ_datasets.py`; active dataset only `limitgen` (gap-eval); arXiv/PubMed/SciTLDR/Multi-XScience licence UNKNOWN (use=none) |
| M3-103 | non-fine-tuned + extractive baselines | **PLANNED** | no `evaluation/baselines.py` |
| M3-104 | equal-budget fine-tuning protocol (pre-registered) | **PLANNED / BLOCKED** | `config/m3/protocol.yaml` absent; tag `protocol-v1` absent; Q-06b (mode/checkpoints) unresolved; Q-09/Q-10 unapproved |
| M3-105/106/107 | fine-tune BART / T5 / PEGASUS | **PLANNED / BLOCKED** | configs/scripts/models absent; no GPU; protocol not frozen; dataset licences blocked |
| M3-108 | section-wise summarise-then-combine | **PLANNED** | `summarization/sectionwise.py` absent; depends on missing M2-047 chunking |
| M3-109 | LED + LongT5 long-input baselines | **PLANNED / BLOCKED** | configs/adapters absent; no GPU |
| M3-110 | local LLM baseline via Ollama | **PLANNED** | no `summarization/ollama_llm.py`, `llm/client.py`, prompt file, config or script; Ollama runtime running with `qwen3:8b`/`qwen2.5-coder:7b`; Q-07 tag/cutoff unresolved |
| M3-111 | evaluation harness (ROUGE, BERTScore, time, params) | **PLANNED** | no `evaluation/summ_metrics.py`; `rouge-score` installed, `bert-score` not installed |
| M3-112 | recent-paper contamination-controlled evaluation | **PLANNED / BLOCKED** | recent CSV + PDFs exist; contamination gate `PARTIAL` (Q-07); M2 router pipeline + M3 models absent |
| M3-113 | comparison table, analysis, model selection | **PLANNED** | report/results absent |
| M3-114 | trained models into application CLI/registry | **PLANNED** | absent |
| M3-115 | M3 reproducibility package | **PLANNED** | `docs/M3_REPRODUCE.md`, `scripts/run_m3_all.sh`, `requirements-train.txt` absent |

### 2.4 M3 official requirements (OFFICIAL_REQUIREMENTS §5)

| Official item | Required evidence | Status at Phase 1 | Blocker |
|---|---|---|---|
| 3.1 fine-tune T5/BART/PEGASUS equal budgets | frozen protocol hash → `RunSummary`, preds, metrics per cell | **PLANNED / BLOCKED** | no code; protocol-v1 missing; Q-06b/Q-09/Q-10 pending; no GPU; dataset licences |
| 3.2 section-wise summarise-then-combine | implemented + tested; evaluated vs flat/truncation | **PLANNED / BLOCKED** | no code; needs M2 chunking and a fine-tuned model |
| 3.3 LED + LongT5 baselines | same protocol; VALIDATED where run | **PLANNED / BLOCKED** | no configs/adapters; no GPU |
| 3.4 local LLM baseline (Ollama) | client TESTED; subsample run VALIDATED or PENDING-EXTERNAL | **PLANNED / BLOCKED** | no client code; Q-07 model selection/cutoff unresolved (runtime and 2 models exist) |
| Metrics: ROUGE, BERTScore, training time, params | in every run summary + comparison table | **PLANNED** | no harness; BERTScore package missing |
| Deliverable: comparison table (Review II) | regenerated by one command; unrun cells explicit | **PLANNED** | no data/runs/models |
| Integration with M1/M2 | uses M1 splits/targets + M2 parsed sections | **PARTIAL inputs only** | frozen targets + M1 manifests exist; M2 section pipeline incomplete; M3 absent |

## 3. Existing blockers confirmed at Phase 1

1. **No papermage adapter / package** (M2-031 mandatory) — no `parsing/papermage_parser.py`; package not installed.
2. **No Semantic Scholar retrieval layer** (M2-040–046) — no `retrieval/` module; live S2 API returns HTTP 429 unauthenticated; no `SEMANTIC_SCHOLAR_API_KEY`.
3. **No parser test set / gold headings** (M2-011) and **no parser evaluation harness** (M2-030) — section-split accuracy against human-verified references cannot be validated from existing artifacts.
4. **No storage/API/batch/integration pipeline** (M2-050, 062, 063, 070, 047).
5. **No M3 implementation at all** (M3-101–115), **no `protocol-v1` tag**, **no `config/m3/protocol.yaml`**.
6. **No GPU** — `torch.cuda.is_available()==False`; all fine-tuning cells are `PENDING-GPU-RUN` by design.
7. **Human approvals pending**: Q-06b (fine-tune mode/checkpoints), Q-07 (Ollama tag/cutoff; contamination gate `PARTIAL`, `m3_112_full_claim_permitted=false`), Q-09 (numeric targets approval), Q-10 (GPU budget; active 0.0 GPU-h vs proposed 61.0 unapproved); dataset licences UNKNOWN for `arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels` (only `limitgen` cleared, gap-eval).
8. **Live GROBID was not running at baseline** — Docker daemon is now running; validator attempts `docker compose -f docker/docker-compose.grobid.yml up -d`.

## 4. Phase 2 execution plan (small batches)

1. **Batch 2A — existing tests + code review spot checks**: run M2 unit/integration tests with logs; check M2-001 schema export consistency; verify test coverage of ingestion/PyMuPDF/headings/TEI/router.
2. **Batch 2B — independent ingestion & robustness**: build malformed/scanned/large/complex synthetic PDFs and run `ingest_pdf`, `PyMuPdfParser`, `ParserRouter`; measure success rate, time, peak memory, error rate against real reference + corpus PDFs.
3. **Batch 2C — live GROBID**: start container, run live integration tests + `scripts/run_grobid_fixtures.py`; parse 4 reference PDFs and 16 parser-testset corpus PDFs; measure success/time/memory/sections/references; save TEI and parsed JSON.
4. **Batch 2D — parser routing/fallback (live)**: measure fallback frequency & latency with GROBID up/down, forced modes, cache.
5. **Batch 2E — section/heading accuracy**: build a validator-provisional heading reference from actual PDFs (marked `human_verified=false`, needs human review because M2-011 gold does not exist); compute heading P/R/F1 and section-split accuracy for PyMuPDF vs GROBID (and papermage if installable); same input papers.
6. **Batch 2F — schema validation**: validate every parser output against `ParsedPaper`; check contract conformance (provider, citation markers, section ids) and note discrepancies.
7. **Batch 2G — papermage**: attempt install in approved environment (time-boxed), document exact result/blocker; if installable, test raw extraction on same papers and note missing adapter; if adapter remains missing mark mandatory comparison FAIL/NOT VALIDATED.
8. **Batch 2H — Semantic Scholar / storage / API / batch / M1→M2**: verify absence and live 429; mark NOT RUN/NOT IMPLEMENTED with exact blocker; test M1 corpus PDFs flow through ingest→parse (the portion that exists).
9. **Report M2 findings** before any M3-dependent integration.

## 5. Phase 3 execution plan (after M2 findings reported)

1. Verify M3 prerequisites (live): `protocol-m1-v1` tag/targets hash, approval fields null, `protocol-v1` absent, licence registry active datasets.
2. Verify implementation absence for M3-101…115 (file/dir checks) and confirm environment readiness (torch CPU, transformers/peft, rouge-score; try `bert-score` install; Ollama runtime smoke with fixed prompt).
3. Mark every unrun GPU cell `PENDING-GPU-RUN` with exact reproducible commands (once/where code exists — currently code does not exist, so also record `NOT IMPLEMENTED`).
4. Save environment/readiness evidence; prepare Phase 4 manual review pack; produce Phase 5 reports.
