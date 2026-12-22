# Research-Paper-Summarization-Gap-Identification

CSM-C07 is a Python project for summarizing scientific research papers and identifying evidence-supported research gaps. It is being developed as a modular pipeline: PDF ingestion, structured parsing, summarization, limitation/future-work extraction, cross-paper comparison, and gap synthesis.

This repository is not a complete end-to-end summarization application yet. The current branch contains implemented and tested M0-M2 foundations, M1 dataset and protocol work, and a preserved legacy gap prototype. M3 model training and experiments have not been run or claimed.

## Current implementation

### Implemented and tested

- **PDF ingestion and storage**
  - Validates PDF magic bytes, file size, page count, encryption, and corruption.
  - Assigns a SHA-256-based content ID and stores files atomically.
  - Uses stable error codes such as `NOT_PDF`, `TOO_LARGE`, `ENCRYPTED`, `CORRUPT`, and `NOT_FOUND`.
  - Concurrent identical ingests are serialized per destination and use `os.replace` retry protection.
- **PDF parsing**
  - PyMuPDF extracts title, authors, abstract, sections, paragraphs, references, boxes, and citation contexts.
  - GROBID/TEI parsing converts structured TEI XML to the repository's `ParsedPaper` contract.
  - `ParserRouter` tries GROBID first, applies a quality gate, and falls back to PyMuPDF.
  - Parsed output is cached by paper SHA-256 and parser version.
- **Chunking and embeddings**
  - Section-bounded paragraph packing creates provenance-preserving chunks.
  - Oversize paragraphs fall back to sentence, word, and character/token splits.
  - Real `sentence-transformers/all-MiniLM-L6-v2` 384-dimensional embeddings are cached by text SHA-1 and model name.
- **Retrieval and links**
  - Semantic Scholar HTTP access implements retry/backoff, pagination, caching, and optional API-key authentication.
  - Normalization and union-find deduplication use DOI, arXiv, Semantic Scholar IDs, and constrained weak title matching.
  - Open-access PDF fetching applies the M1 licence registry/manifest guard and cross-checks references/citations.
- **Storage and pipeline**
  - SQLAlchemy persistence supports SQLite by default and URL overrides through `CSMC07_DATABASE_URL`.
  - `run_batch` performs ordered, per-paper isolated stages and records stage timings and run/config state.
  - FastAPI exposes paper, search, batch, links, export, and explicit unavailable-analysis endpoints.
- **Structured contracts**
  - Pydantic models and exported JSON Schemas cover paper records, ingestion, parsing, summaries, evidence, gap analysis, comparisons, and batch results.
- **Dataset and licence controls**
  - A licence registry records known licences and fail-closes unknown datasets.
  - LimitGen can be loaded and split deterministically for external limitation-gap evaluation.
  - BAGELS is represented only by an ID-only fail-closed manifest while its licence remains unresolved.
- **Contamination control**
  - The recent-test set contains 50 per-paper-cleared arXiv papers.
  - Identity and 8-gram overlap checks, model cutoff metadata, and a contamination gate are implemented.
- **Frozen evaluation protocol**
  - `config/m3/targets.yaml` defines the pre-registered M1-v1 dataset sizes, metrics, seeds, and hypotheses.
  - The protocol is frozen and tagged as `protocol-m1-v1`; no M3 run results are claimed.
- **Legacy gap prototype**
  - The original Pavan scripts are preserved verbatim under `legacy/`.
  - Their characterization outputs are tested against golden JSON fixtures.

### Not implemented or not yet validated

- Transformer fine-tuning and M3 summarization experiments.
- Production-grade cross-paper gap synthesis and evidence-grounded summarizer output.
- The optional legacy gap-engine/legacy analyzer bridge; unavailable endpoints return explicit 501 responses.
- Frontend/UI.
- Stock Papermage `CoreRecipe`, full Papermage comparison, and human-approved parser/gap gold.
- PostgreSQL smoke testing and production deployment.
- Owner acceptance and several external dataset/licence approvals.
- Human approval for numeric targets, dataset licences, shortlist decisions, and several protocol items.
- Full contamination validity until all model cutoffs, including the Ollama cutoff, are resolved.

## Project workflow

```text
PDF or research-paper metadata
          |
          v
Licence / input validation
          |
          v
SHA-256 ID + atomic PDF storage
          |
          v
GROBID parsing -> quality gate
          |             |
          |             +--> PyMuPDF fallback
          v
Structured ParsedPaper
  (metadata, sections, paragraphs,
   references, boxes, citation contexts)
          |
          v
SHA-256/parser-version cache
          |
          v
Section-bounded chunks
          |
          v
Optional MiniLM embeddings + SQLite cache
          |
          v
Optional Semantic Scholar search / graph / PDF fetch
          |
          v
Dedup + related-paper cross-check
          |
          v
Batch pipeline, stage timings, JSON/Markdown exports
          |
          v
Summarization + gap synthesis (not implemented; explicit 501/unavailable responses)
```

For a live or uploaded PDF, the parser router:

1. Checks the parsed cache using PDF SHA-256 and parser version.
2. Tries GROBID through the local REST service.
3. Accepts GROBID output only when it has a title, at least three sections, and at least 3,000 characters of body text.
4. Falls back to PyMuPDF when GROBID is unavailable or fails the quality gate.
5. Returns a typed failed result rather than crashing the batch.

## Technologies

| Area | Technology |
|---|---|
| Language | Python 3.10+ |
| Data contracts | Pydantic 2, JSON Schema |
| PDF parsing | PyMuPDF |
| XML/TEI parsing | GROBID 0.8.1, lxml |
| HTTP | httpx, respx for mocked tests |
| Text utilities | NFKD normalization, regex heading normalization, RapidFuzz |
| Retrieval | httpx/respx, Semantic Scholar REST API |
| Embeddings | Sentence Transformers / `all-MiniLM-L6-v2` |
| Storage | SQLAlchemy 2, SQLite by default |
| API | FastAPI, Uvicorn |
| Transformer models (planned/researched) | T5, BART, PEGASUS, LED, LongT5, local LLM/Ollama |
| Metrics | ROUGE, BERTScore |
| Testing | pytest |
| Linting | Ruff |
| CI | GitHub Actions |
| Environment | Docker Compose for GROBID |

Dependency details are in `pyproject.toml` and `requirements.lock`.

## Methods and algorithms

### PDF and text processing

- SHA-256 is used for content IDs, caches, and evidence integrity.
- PyMuPDF is used for text, layout coordinates, page sections, and reference cutting.
- Heading normalization removes numbering and maps variants to canonical labels such as `abstract`, `introduction`, `method`, `results`, `discussion`, `limitations`, `future_work`, and `references`.
- The text-cleaning pipeline performs Unicode NFKD normalization, cross-line de-hyphenation, punctuation normalization, and whitespace collapsing.

### Parser quality and fallback

- GROBID is the primary parser.
- The router uses configurable thresholds for title presence, section count, and body-character count.
- PyMuPDF is the fallback parser.
- Cache keys combine paper SHA-256, parser name, and parser version.

### Chunking and embeddings

- The chunker packs whole paragraphs within a section, never across section boundaries.
- Oversize paragraphs use sentence splitting, word splitting, and then tokenizer-sized character pieces.
- Chunk IDs are deterministic (`{paper_id}:{parser}:{sequence}`) and preserve paragraph/page/box provenance.
- Embeddings use lazy `all-MiniLM-L6-v2` loading and a cache keyed by text SHA-1 plus model name.

### Retrieval and deduplication

- Semantic Scholar responses are normalized to DOI, arXiv, S2 ID, title, authors, year, and canonical paper keys.
- Deduplication uses union-find: strong merges use DOI/arXiv/S2 equality; weak merges require year distance at most 1, title token-set similarity at least 95, matching first-author surname or missing authors, and never merge explicit Part I/II variants.
- OA PDF fetching is deny-by-default and permits only explicit registry/manifest-cleared licences.
- Reference and citation links use DOI exact matching, title fuzzy matching with year constraints, and raw-text fallback.

### Legacy gap prototype

The preserved prototype uses:

- spaCy-style sentence parsing and cleaning.
- Sentence embeddings from `all-MiniLM-L6-v2` in `Pavan/gap_engine.py`.
- Cosine similarity between sentence embeddings and category anchor embeddings.
- Top-N discourse and gap selection.
- A five-category gap taxonomy:
  `Dataset Gap`, `Methodological Gap`, `Evaluation Gap`, `Application Gap`, and `Future Scope Gap`.

The legacy implementation is not evidence of SciBERT usage: the audited runtime embedding model is MiniLM. Its output is a characterization baseline only and should not be treated as a production gap classifier.

### Dataset preparation

- Deterministic splits use SHA-256 ranking of `seed:dataset:item_id`, with alternating dev/test assignment.
- Seed 42 is the default for dataset splits.
- LimitGen items are mapped to the three available project gap categories; unmapped or ambiguous items remain `null`.
- The recent-test set uses reference 8-gram and identity overlap checks to reduce contamination.
- Paired bootstrap evaluation is pre-registered with 1,000 seed-42 resamples and 95% confidence intervals.

### Planned M3 summarization

The frozen protocol proposes equal-budget fine-tuning for T5, BART, and PEGASUS, section-wise summarization for long documents, and additional LED/LongT5 and local-LLM comparisons. Planned metrics include ROUGE-1/2/L F1, BERTScore F1 with `roberta-large`, training time, parameter count, latency, and peak memory.

These are proposal documents and hypotheses, not completed experiments.

## Repository layout

```text
src/csmc07/       Core Python package
  ingestion/      PDF validation and atomic storage
  parsing/        GROBID, PyMuPDF, TEI, routing, and text utilities
  chunking.py     Section-bounded, provenance-preserving chunks
  analysis/       MiniLM embedding service and cache
  retrieval/      Semantic Scholar client, dedup, PDF fetch, graph, and links
  storage/        SQLAlchemy models and repository
  pipeline.py     Isolated batch pipeline and stage timings
  api/            FastAPI papers, search, batch, and legacy routes
  data/           Dataset loaders, label mapping, licence gates, and splits
  licences.py     Licence registry controls
  manifest.py     Corpus manifest helpers
  schemas.py      Pydantic contracts
  targets.py      M3 protocol and target validation

tests/            Unit, characterization, and integration tests
m0/               Research basis, gap definition, mathematical notes
m1/               Dataset audits, split manifests, protocol, and data cards
docs/             Schemas and implementation/architecture documents
project-plan/     Planning and module execution documents
config/           Runtime settings and frozen M3 targets
scripts/          GROBID and schema utilities
legacy/           Verbatim legacy implementation
Pavan/             Original prototype and source papers
Gnana Prasuna/    Legacy dataset-investigation artifacts
results/          Task evidence, test logs, and generated reports
docker/           GROBID Docker Compose configuration
.github/workflows/CI workflow
```

## Tests and verification evidence

The branch distinguishes automated execution, provisional quality scores, human validation, and owner acceptance.

| Check | Recorded result | Evidence |
|---|---|---|
| Full M2 suite | **498 passed**; offline e2e 5 passed; live-GROBID e2e 2 passed | `results/M2-070/full_test_log.txt`, `integration_offline_test_log.txt`, `integration_grobid_test_log.txt` |
| PDF ingestion | 15/15 robustness cases passed; 26/26 corpus PDFs ingested | `results/VALIDATION/phase2/ingestion_robustness.json` |
| PyMuPDF | 30/30 real-PDF parses and 30/30 schema-valid; parser quality is provisional until human heading review | `results/VALIDATION/phase2/realpdf_pymupdf.json` |
| GROBID | 30/30 live parses and 30/30 schema-valid; 1 residual reference leak and missing paragraph boxes | `results/VALIDATION/phase2/realpdf_grobid.json`, `results/M2-022/` |
| Papermage/VILA | 4/4 reference-PDF subset passed; stock CoreRecipe and the full 30-PDF run remain blocked | `results/VALIDATION/phase2/papermage_vila_results.json`, `papermage` docs in the remediation report |
| Retrieval | 80 unit tests passed; 50-pair dedup P=R=1.0; 10/10 OA PDF fetches; 333/435 parsed references matched across 9 OK papers | `docs/M2_RETRIEVAL_REPORT.md`, `results/M2-040/` through `results/M2-046/` |
| Storage, chunks, pipeline, API | 12 storage, 18 chunk/embedding, 11 pipeline, and 20 API tests passed | `results/M2-047/test_log.txt`, `results/M2-050/test_log.txt`, `results/M2-062/test_log.txt`, `results/M2-063/test_log.txt` |

Primary verification reports:

- `docs/M2_COMPLETION_REPORT.md` — M2 implementation and end-to-end evidence.
- `results/VALIDATION/reports/M2_REMEDIATION_REPORT.md` — parser, GROBID, Papermage, and retrieval remediation.
- `results/VALIDATION/reports/M2_TEST_REPORT.md` and `M2_VALIDATION_AUDIT.md` — independent test and validation findings.
- `results/VALIDATION/reports/TRACEABILITY_MATRIX.md` — requirement-to-evidence traceability.
- `results/VALIDATION/reports/LATENCY_RESOURCE_REPORT.md` — parser latency and resource measurements.
- `results/VALIDATION/reports/FAILED_TEST_REPORT.md` and `BLOCKER_REGISTER.md` — failures and open blockers.
- `results/VALIDATION/reports/M3_READINESS_REPORT.md` — M3 is not implemented or runnable in the current branch.

## Getting started

### Requirements

- Python 3.10 or later
- A virtual environment
- Optional Docker for live GROBID parsing
- Optional GPU/transformer dependencies for future M3 work

### Install

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

For metrics and training dependencies:

```bash
pip install -e ".[metrics]"
pip install -e ".[train]"
```

### Run tests

```bash
pytest -q -m "not slow and not network and not grobid"
```

Run Ruff:

```bash
ruff check src tests scripts
```

Run the M1 closure verification:

```bash
python m1/scripts/check_m1_closure.py
```

Check deterministic dataset cards:

```bash
python m1/scripts/make_data_cards.py --check \
  --summary results/M1-011/cards_summary.json
```

### Start GROBID

```bash
bash scripts/start_grobid.sh
python scripts/run_grobid_fixtures.py
```

Live GROBID tests are marked with the `grobid` pytest marker and are not enabled in the standard CI test command.

## Evidence and project status

- `STATUS.md` is the task-level implementation and test status register.
- `CHANGELOG.md` summarizes completed branch changes.
- `m1/reports/M1_CLOSURE.md` provides M1 requirement closure evidence.
- `config/m3/targets.yaml` contains the frozen M1-v1 protocol targets.
- `results/` contains machine-readable evidence, logs, and verification reports.

The branch currently has:

- M2 ingestion, parsing, chunking/embeddings, retrieval/links, SQLite storage, batch pipeline, API, and e2e foundations implemented and tested.
- 498 full-suite tests recorded in the M2 completion evidence; parser human-gold and owner acceptance remain pending.
- M1 dataset licences, protocols, cards, splits, and contamination controls that are implemented and tested.
- Several external and human approvals still pending.
- No implemented M3 summarization/long-context/local-LLM training or evaluation; no validated M3 comparison results.

## License

No project-wide software licence is declared in the repository at this time. Dataset and paper licences are tracked separately in `m1/data/licence_registry.yaml`; unknown or unapproved licences are fail-closed and must not be assumed.
