# Research-Paper-Summarization-Gap-Identification

CSM-C07 is a Python project for summarizing scientific research papers and identifying evidence-supported research gaps. It is being developed as a modular pipeline: PDF ingestion, structured parsing, summarization, limitation/future-work extraction, cross-paper comparison, and gap synthesis.

This repository is not a complete end-to-end application yet. The current branch contains implemented and tested M0-M2 foundations, M1 dataset and protocol work, and a preserved legacy gap prototype. M3 model experiments have not been run or claimed.

## Current implementation

### Implemented and tested

- **PDF ingestion and storage**
  - Validates PDF magic bytes, file size, page count, encryption, and corruption.
  - Assigns a SHA-256-based content ID and stores files atomically.
  - Uses stable error codes such as `NOT_PDF`, `TOO_LARGE`, `ENCRYPTED`, `CORRUPT`, and `NOT_FOUND`.
- **PDF parsing**
  - PyMuPDF extracts title, authors, abstract, sections, paragraphs, references, boxes, and citation contexts.
  - GROBID/TEI parsing converts structured TEI XML to the repository's `ParsedPaper` contract.
  - `ParserRouter` tries GROBID first, applies a quality gate, and falls back to PyMuPDF.
  - Parsed output is cached by paper SHA-256 and parser version.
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
- Production retrieval, citation graph, and Semantic Scholar integration.
- Cross-paper comparison and gap synthesis modules.
- FastAPI service and frontend/UI.
- Live GROBID validation; Docker setup is present, but live execution remains environment-dependent.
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
Summarization + element extraction (planned M3/M5)
          |
          v
Cross-paper comparison (planned M6-M7)
          |
          v
Evidence-linked research-gap report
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
| Storage | SQLite-compatible SQLAlchemy (configured for local development) |
| API (planned) | FastAPI, Uvicorn |
| Text utilities | NFKD normalization, regex heading normalization, RapidFuzz |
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

- M2 PDF/ingestion/parsing foundations that are implemented and tested.
- M1 dataset licences, protocols, cards, splits, and contamination controls that are implemented and tested.
- Several external and human approvals still pending.
- No validated M3 summarization or gap-synthesis results.

## License

No project-wide software licence is declared in the repository at this time. Dataset and paper licences are tracked separately in `m1/data/licence_registry.yaml`; unknown or unapproved licences are fail-closed and must not be assumed.
