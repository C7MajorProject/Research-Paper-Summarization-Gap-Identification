# Research Paper Summarization and Gap Identification Using Transformers

> **C7 Major Project — Backend Engineering & Research Implementation README**

## 1. Project Overview

**Project Title:** Research Paper Summarization and Gap Identification Using Transformers

**Project Category:** Research-oriented

The C7 project addresses the difficulty of reviewing the rapidly increasing volume of research literature. Researchers often need to read multiple papers to understand existing approaches, limitations, research gaps, and future research directions.

The project proposes an intelligent research-assistance system that goes beyond ordinary single-paper summarization. Its intended capabilities are:

- Structured research-paper summarization
- Research-gap identification
- Limitation extraction
- Future-work analysis
- Multi-paper comparative analysis
- Evaluation of transformer-based summarization models
- Support for literature-review workflows

The C7 abstract specifically identifies **T5, BART, and PEGASUS** as the transformer models to be evaluated.

---

## 2. Source Basis for This README

This README is structured primarily from the project materials supplied for C7, including:

1. **C7-Abstract.pdf**
2. **Final Project Abstract PDFs**
3. **C7 literature-review / project-review PPT**
4. The project's cited research papers, including:
   - A Comparative Study of PEGASUS, BART, and T5 for Text Summarization Across Diverse Datasets
   - Multi-Document Text Summarization Using Ensemble of Attention-Based Transformer Models
   - Evaluating LLMs and Pre-trained Models for Text Summarization Across Diverse Datasets
   - Summarization from Leaderboards to Practice: Choosing a Representation Backbone and Ensuring Robustness
   - An Analysis of Abstractive Text Summarization Using Pre-trained Models

The C7 documents describe the central gap as the difference between **automatic summary generation** and **comprehensive research analysis**.

> **Important:** Technologies such as FastAPI, PostgreSQL, Redis, Celery, vector databases, embeddings, hybrid retrieval, and observability are implementation recommendations for building a scalable backend. They are not claimed here as technologies mandated by the C7 reference papers.

---

# 3. Problem Statement

Research publications are increasing rapidly, making it difficult for researchers, students, academicians, and industry researchers to efficiently review large volumes of literature.

Existing approaches often provide:

- Single-paper summaries
- General abstractive summaries
- Document understanding
- Information extraction

However, the C7 project identifies several areas that remain insufficiently supported:

- Automatic research-gap identification
- Limitation extraction
- Future-work analysis
- Comparison of multiple papers addressing the same topic
- Reduction of the manual effort required for literature review

Therefore, the proposed system extends summarization toward structured research analysis.

---

# 4. Research Question

The C7 project asks whether transformer-based models such as **T5, BART, and PEGASUS** can be used to generate structured research-paper summaries while also supporting:

- Research-gap identification
- Limitation extraction
- Future research-direction analysis
- Multi-paper comparative analysis

---

# 5. Working Hypothesis

A transformer-based research-analysis system can combine abstractive summarization with structured research analysis to reduce literature-review effort and provide meaningful insights into future research opportunities.

---

# 6. Project Objectives

## Primary Objectives

1. Process English-language research papers.
2. Generate structured summaries.
3. Evaluate T5, BART, and PEGASUS.
4. Extract limitations from research papers.
5. Extract or identify future research directions.
6. Compare multiple research papers on a common topic.
7. Identify possible research gaps from the collected evidence.
8. Reduce the amount of manual effort required during literature review.

## Backend-Specific Objectives

My backend contribution focuses on turning the research objectives into a reliable and scalable software pipeline.

The backend should:

1. Accept research questions and paper inputs.
2. Retrieve or ingest research papers.
3. Process PDFs and convert them into structured text.
4. Preserve paper structure such as sections and source locations.
5. Split documents into manageable units.
6. Orchestrate T5/BART/PEGASUS or other configured models.
7. Store structured analysis results.
8. Connect generated information to source papers/chunks.
9. Support multi-paper comparison.
10. Support research-gap analysis.
11. Execute expensive tasks asynchronously.
12. Provide stable APIs to the frontend.
13. Support model/provider replacement without rewriting the whole backend.
14. Provide testing, monitoring, logging, and reproducibility.

---

# 7. Scope of the Backend Role

## Backend owns

- REST APIs
- Request validation
- Research-job orchestration
- Paper ingestion
- PDF/document processing
- Metadata normalization
- Text extraction
- Section detection
- Chunking
- Retrieval
- Ranking/context construction
- Transformer/LLM integration
- Structured output generation
- Research-information extraction
- Citation/provenance tracking
- Multi-paper comparison services
- Research-gap analysis services
- Database persistence
- Background workers
- Caching
- Rate limiting
- Error handling
- Testing
- Logging
- Metrics
- Deployment configuration

## Frontend owns

- User interface
- Forms
- Search screens
- Upload screens
- Result presentation
- Charts/visualizations
- Client-side state
- User interaction
- Display of summaries and comparisons

The frontend should consume backend APIs rather than duplicate the research pipeline.

---

# 8. High-Level System Architecture

```text
                         USER
                          |
                          v
                +--------------------+
                |     Frontend       |
                +---------+----------+
                          |
                       REST API
                          |
                          v
                +--------------------+
                |    API Layer       |
                | FastAPI / Schema   |
                +---------+----------+
                          |
                          v
                +--------------------+
                | Research Service   |
                | Orchestration      |
                +---------+----------+
                          |
          +---------------+----------------+
          |               |                |
          v               v                v
     Retrieval       Document          Analysis
      Service        Processing         Service
          |               |                |
          |               |                |
          v               v                v
   Scholarly APIs      PDF Parser     Transformer
   Search Sources     Text Extract    T5/BART/
                      Chunking        PEGASUS
          |               |                |
          +---------------+----------------+
                          |
                          v
                +--------------------+
                | Structured Research|
                | Representation     |
                +---------+----------+
                          |
             +------------+------------+
             |            |             |
             v            v             v
        Comparison    Gap Analysis   Provenance
          Engine         Engine        Service
             |            |             |
             +------------+-------------+
                          |
                          v
                +--------------------+
                | PostgreSQL / Cache  |
                | Vector Layer        |
                +--------------------+
                          |
                          v
                +--------------------+
                | Job / Worker System |
                +--------------------+
```

---

# 9. Core Research Pipeline

The complete backend pipeline is:

```text
Research Question
       |
       v
Query Validation / Normalization
       |
       v
Paper Retrieval or Paper Upload
       |
       v
Metadata Normalization
       |
       v
PDF / Document Acquisition
       |
       v
Scientific Document Parsing
       |
       v
Text Cleaning
       |
       v
Section Detection
       |
       v
Section-Aware Chunking
       |
       v
Relevant Context Retrieval
       |
       v
Transformer Summarization
       |
       v
Structured Research Information
       |
       +----> Summary
       |
       +----> Method
       |
       +----> Findings
       |
       +----> Limitations
       |
       +----> Future Work
       |
       v
Multi-Paper Comparison
       |
       v
Research-Gap Identification
       |
       v
Evidence / Citation Mapping
       |
       v
Evaluation
       |
       v
API Response
```

---

# 10. Structured Paper Representation

A major backend design decision is to avoid storing only a plain summary.

Each paper should be represented as structured research information.

Example:

```json
{
  "paper_id": "paper_001",
  "title": "Example Research Paper",
  "authors": [],
  "year": 2025,
  "doi": "...",
  "abstract": "...",
  "problem": "...",
  "method": "...",
  "dataset": "...",
  "results": "...",
  "contributions": [],
  "limitations": [],
  "future_work": [],
  "summary": "...",
  "sections": [],
  "evidence": []
}
```

This representation becomes the foundation for comparison and gap analysis.

---

# 11. Multi-Paper Analysis

The project should move beyond treating every paper independently.

```text
Paper A ----\
Paper B -----\
Paper C ------> Structured representations
Paper D -----/
Paper E ----/
                    |
                    v
             Comparison Engine
                    |
       +------------+------------+
       |            |            |
       v            v            v
    Methods      Findings    Limitations
       |            |            |
       +------------+------------+
                    |
                    v
             Gap Candidates
                    |
                    v
          Future Research Areas
```

The C7 literature review specifically identifies multi-document summarization as relevant to the proposed comparative analysis.

The reviewed multi-document transformer paper supports processing information distributed across multiple documents, but the C7 review also notes that summarization alone does not completely address research-gap identification, limitations, and future work.

---

# 12. Research-Gap Identification

Research-gap identification should not simply be a free-form LLM statement.

The backend should build evidence from multiple papers.

Potential gap signals include:

- Repeatedly stated limitations
- Explicit future-work suggestions
- Unaddressed aspects of a research problem
- Differences in methods
- Conflicting findings
- Missing datasets or evaluation settings
- Areas discussed as limitations across several papers
- Research directions proposed by multiple authors but not yet addressed

A conceptual pipeline is:

```text
Paper 1 limitations ----\
Paper 2 limitations -----\
Paper 3 future work ------> Evidence aggregation
Paper 4 findings --------/
Paper 5 limitations ----/
                              |
                              v
                       Gap candidates
                              |
                              v
                      Evidence validation
                              |
                              v
                     Research-gap output
```

The backend should preserve the evidence used for each gap candidate.

---

# 13. Transformer Model Layer

The C7 project explicitly focuses on:

- T5
- BART
- PEGASUS

The model layer should therefore be designed as an abstraction rather than hard-coding one model into the API.

```text
                 Summarization Interface
                         |
        +----------------+----------------+
        |                |                |
        v                v                v
       T5              BART           PEGASUS
```

Example conceptual interface:

```python
class SummarizationProvider:
    def summarize(self, text, config):
        ...
```

Possible implementations:

```text
T5Summarizer
BARTSummarizer
PEGASUSSummarizer
FutureLLMSummarizer
```

This allows the project to evaluate models without changing the rest of the backend.

---

# 14. Model Evaluation

The C7 project explicitly requires evaluation of T5, BART, and PEGASUS.

The backend should therefore record:

- Model name
- Model version
- Configuration
- Input document/paper
- Input length
- Output length
- Processing time
- Generated output
- Evaluation metrics
- Errors
- Hardware/runtime information when relevant

Example:

```json
{
  "model": "T5",
  "model_version": "...",
  "paper_id": "paper_001",
  "input_tokens": 12000,
  "output_tokens": 900,
  "latency_ms": 5400,
  "metrics": {},
  "output_id": "summary_001"
}
```

This allows reproducible comparison.

---

# 15. Long-Document Processing

A complete research paper can be too large to process as a single model input.

Therefore, use a staged approach.

```text
Research Paper
      |
      v
Section Detection
      |
      v
Section Chunks
      |
      v
Chunk / Section Summaries
      |
      v
Section-Level Representation
      |
      v
Paper-Level Summary
      |
      v
Multi-Paper Synthesis
```

This can be implemented as:

- Section-aware processing
- Hierarchical summarization
- Map-reduce summarization
- Long-context model evaluation

The exact approach should remain configurable so the project can experimentally compare alternatives.

---

# 16. Document Processing

## Recommended processing stages

1. Accept or download the paper.
2. Validate file type and size.
3. Store the original document.
4. Parse the PDF.
5. Extract metadata.
6. Extract structured text.
7. Detect sections.
8. Normalize text.
9. Remove irrelevant artifacts.
10. Create chunks.
11. Store source-location metadata.
12. Generate embeddings if retrieval is enabled.

## Chunk metadata

Each chunk should ideally contain:

```json
{
  "chunk_id": "...",
  "paper_id": "...",
  "document_version": 1,
  "section": "Methods",
  "page": 5,
  "sequence": 21,
  "text": "...",
  "token_count": 420,
  "embedding_id": "..."
}
```

Preserving section/page/source information is important for provenance.

---

# 17. Scientific PDF Parsing

A scientific-paper parser such as **GROBID** can be evaluated because it is designed for scientific and technical documents.

The backend should use an adapter:

```text
DocumentParser
      |
      +---- GROBIDParser
      |
      +---- GenericPDFParser
      |
      +---- FutureParser
```

This keeps the parser replaceable.

If GROBID fails for a document, the worker should record the failure and use an available fallback where appropriate instead of crashing the entire research job.

---

# 18. Retrieval Layer

Retrieval is an implementation enhancement that can make the backend more efficient when the input contains multiple papers or a large document corpus.

A possible architecture is:

```text
Query
  |
  +--------> Keyword Retrieval / BM25
  |
  +--------> Dense Semantic Retrieval
                 |
                 v
            Candidate Set
                 |
                 v
          Result Fusion / RRF
                 |
                 v
          Optional Reranking
                 |
                 v
          Context Selection
```

## BM25

Useful for:

- Exact scientific terms
- Named entities
- Dataset names
- Acronyms
- DOI/title terminology
- Keyword-heavy queries

## Dense retrieval

Useful for:

- Semantic similarity
- Paraphrased queries
- Conceptual relationships

## Hybrid retrieval

Combines both approaches.

## Reranking

A Cross-Encoder or similar relevance model can be used after initial retrieval to rerank a smaller candidate set.

These methods are **recommended implementation/research extensions**, not requirements explicitly stated by the C7 abstract.

---

# 19. Scholarly Paper Retrieval

A multi-source adapter architecture is preferable.

Potential sources to evaluate:

```text
ScholarlySource
      |
      +---- OpenAlex
      |
      +---- Semantic Scholar
      |
      +---- Crossref
      |
      +---- Future source
```

The backend should normalize metadata into a common internal model.

Example:

```text
External Paper
      |
      v
Metadata Adapter
      |
      v
Normalized Paper
      |
      v
Identifier Resolution
      |
      v
Deduplication
      |
      v
Database
```

Stable identifiers such as DOI should be used whenever available.

---

# 20. Database Design

## Recommended initial database

**PostgreSQL**

Suggested entities:

```text
users
research_requests
research_jobs
papers
paper_authors
documents
document_versions
sections
chunks
retrieval_runs
retrieval_results
summaries
summary_sections
limitations
future_work
comparisons
research_gaps
citations
evidence_links
model_runs
evaluations
errors
```

## Important relationships

```text
ResearchRequest
      |
      +---- ResearchJob
      |
      +---- Papers
                |
                +---- Documents
                       |
                       +---- Sections
                              |
                              +---- Chunks
                                     |
                                     +---- Evidence
                                            |
                                            +---- Summary
```

---

# 21. Provenance and Evidence

Provenance should be treated as first-class backend data.

The desired relationship is:

```text
Research Gap
     |
     v
Evidence / Claim
     |
     v
Chunk
     |
     v
Section
     |
     v
Document
     |
     v
Paper
     |
     v
DOI / External Source
```

For generated content, store:

- Source paper
- Source document
- Source chunk
- Section
- Page when available
- Model used
- Generation configuration
- Timestamp
- Research-job ID

This makes the output easier to inspect and reproduce.

---

# 22. API Design

Use versioned APIs:

```text
/api/v1/
```

Possible endpoints:

```text
POST   /api/v1/research
GET    /api/v1/research/{research_id}
GET    /api/v1/research/{research_id}/status

POST   /api/v1/papers
GET    /api/v1/papers/{paper_id}

POST   /api/v1/papers/search

POST   /api/v1/summarize
GET    /api/v1/summaries/{summary_id}

GET    /api/v1/research/{research_id}/comparison
GET    /api/v1/research/{research_id}/gaps

GET    /api/v1/jobs/{job_id}

GET    /health
GET    /ready
```

API responses should have consistent schemas.

Example:

```json
{
  "success": true,
  "data": {},
  "error": null,
  "request_id": "..."
}
```

For errors:

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "INVALID_DOCUMENT",
    "message": "The uploaded document could not be processed."
  },
  "request_id": "..."
}
```

---

# 23. Asynchronous Processing

PDF parsing, embedding, retrieval, and transformer inference can be expensive.

Therefore:

```text
Client
  |
  | POST research
  v
API
  |
  | create job
  v
Database
  |
  | queue task
  v
Worker
  |
  +--> Retrieve
  +--> Parse
  +--> Chunk
  +--> Summarize
  +--> Compare
  +--> Identify gaps
  |
  v
Database
  |
  v
Client checks job status
```

Suggested job states:

```text
QUEUED
  ↓
RUNNING
  ↓
COMPLETED
```

Failure path:

```text
RUNNING
   ↓
FAILED
   ↓
RETRY
   ↓
RUNNING
```

Retries must be bounded.

---

# 24. Caching

Caching can reduce repeated work.

Potential cache targets:

- Scholarly metadata
- Paper downloads
- PDF processing results
- Embeddings
- Retrieval results
- Model outputs where reproducibility conditions permit

A cache key should consider relevant configuration.

For example:

```text
hash(
    normalized_query
    + corpus_version
    + retrieval_config
    + model_config
)
```

Do not cache sensitive information unintentionally.

---

# 25. Scalability Strategy

The architecture should scale components independently.

```text
                    Load Balancer
                         |
              +----------+----------+
              |                     |
          API Server             API Server
              |                     |
              +----------+----------+
                         |
                    PostgreSQL
                         |
                    Job Queue
                         |
          +--------------+--------------+
          |              |              |
       Worker 1       Worker 2       Worker 3
          |              |              |
      Retrieval       Parsing       Models
```

Important techniques:

- Asynchronous processing
- Worker scaling
- Connection pooling
- Caching
- Pagination
- Batch processing
- Rate limiting
- Bounded concurrency
- Database indexing
- Idempotent jobs
- Retry policies
- Model batching

---

# 26. Recommended Technology Stack

## Initial implementation

| Layer | Proposed technology |
|---|---|
| Language | Python |
| API | FastAPI |
| Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Cache | Redis |
| Worker queue | Celery |
| PDF processing | GROBID + fallback parser |
| Embeddings | Sentence Transformers-compatible provider |
| Vector search | pgvector initially |
| Retrieval | BM25 + dense retrieval |
| Fusion | RRF |
| Reranking | Cross-Encoder |
| Transformer models | T5 / BART / PEGASUS |
| Scholarly metadata | OpenAlex / Semantic Scholar / Crossref adapters |
| Containerization | Docker |
| Testing | pytest |
| API contract | OpenAPI |
| Observability | Structured logging + metrics + traces |

## Important architectural rule

These are **replaceable components**.

Do not write the business logic so tightly that changing:

- T5 → BART
- BART → PEGASUS
- one LLM → another
- pgvector → Qdrant
- OpenAlex → another source
- GROBID → another parser

requires rewriting the whole application.

---

# 27. Mutable / Changeable Architecture

The architecture should follow interfaces/adapters.

```text
                    DOMAIN LOGIC
                         |
       +-----------------+-----------------+
       |                 |                 |
 RetrievalInterface  ModelInterface  ParserInterface
       |                 |                 |
   OpenAlex          T5Adapter       GROBIDAdapter
   SemanticScholar   BARTAdapter     PDFAdapter
   Crossref          PEGASUSAdapter  FutureAdapter
```

This is one of the most important backend design principles for the project.

---

# 28. Suggested Backend Folder Structure

```text
backend/
│
├── app/
│   ├── api/
│   │   ├── v1/
│   │   └── dependencies.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── security.py
│   │   └── exceptions.py
│   │
│   ├── models/
│   │
│   ├── schemas/
│   │
│   ├── research/
│   │   ├── service.py
│   │   └── orchestrator.py
│   │
│   ├── papers/
│   │   ├── service.py
│   │   └── repository.py
│   │
│   ├── retrieval/
│   │   ├── interfaces.py
│   │   ├── scholarly/
│   │   ├── lexical/
│   │   ├── semantic/
│   │   └── reranking/
│   │
│   ├── processing/
│   │   ├── parsers/
│   │   ├── cleaning/
│   │   ├── sections/
│   │   └── chunking/
│   │
│   ├── summarization/
│   │   ├── interfaces.py
│   │   ├── t5.py
│   │   ├── bart.py
│   │   └── pegasus.py
│   │
│   ├── analysis/
│   │   ├── limitations.py
│   │   ├── future_work.py
│   │   ├── comparison.py
│   │   └── gaps.py
│   │
│   ├── provenance/
│   │
│   ├── jobs/
│   │
│   ├── evaluation/
│   │
│   ├── storage/
│   │
│   └── observability/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   └── e2e/
│
├── migrations/
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

---

# 29. Core Backend Tasks

## TASK-1 — Backend Foundation

Implement:

- Project structure
- Configuration
- Environment management
- API versioning
- Logging
- Exception handling
- Health checks
- Dependency injection

### Acceptance Criteria

- Service starts from environment configuration.
- `/health` works.
- `/ready` works.
- Errors have consistent JSON format.
- Secrets are not hard-coded.

---

## TASK-2 — Database

Implement:

- Research request tables
- Paper tables
- Document tables
- Chunk tables
- Summary tables
- Comparison tables
- Gap tables
- Citation/evidence tables
- Job tables
- Evaluation tables

### Acceptance Criteria

- Multiple papers can belong to one research request.
- A summary can be traced to source papers/chunks.
- Database migrations are version-controlled.
- Appropriate indexes exist.

---

## TASK-3 — Research Query API

Input:

```json
{
  "question": "Research question...",
  "topic": "topic",
  "max_papers": 10
}
```

Output:

```json
{
  "research_id": "...",
  "job_id": "...",
  "status": "QUEUED"
}
```

The request should not remain blocked while the complete research pipeline executes.

---

## TASK-4 — Paper Retrieval

Implement provider adapters.

### Requirements

- Search papers
- Normalize metadata
- Resolve identifiers
- Deduplicate
- Store retrieval provenance
- Handle provider failures

---

## TASK-5 — Document Processing

Implement:

- PDF validation
- PDF storage
- Scientific parsing
- Text extraction
- Section detection
- Cleaning
- Chunking
- Metadata preservation

---

## TASK-6 — Context Retrieval

Implement:

- Keyword retrieval
- Dense retrieval
- Optional hybrid retrieval
- Candidate fusion
- Optional reranking
- Context-size control

---

## TASK-7 — Transformer Summarization

Implement a common interface:

```python
class Summarizer:
    def summarize(self, text, config):
        ...
```

Implement:

- T5
- BART
- PEGASUS

Record model metadata and runtime information.

---

## TASK-8 — Structured Research Analysis

Extract:

- Problem
- Objective
- Method
- Dataset
- Results
- Contributions
- Limitations
- Future work
- Summary

---

## TASK-9 — Multi-Paper Comparison

Compare:

- Problem addressed
- Methods
- Datasets
- Evaluation metrics
- Results
- Strengths/limitations
- Future work

Output a normalized comparison object.

---

## TASK-10 — Research-Gap Analysis

Aggregate evidence from multiple papers.

The backend should retain:

```text
Gap
 ├── Description
 ├── Supporting papers
 ├── Supporting chunks
 ├── Related limitations
 ├── Related future work
 └── Confidence/evidence metadata
```

Avoid presenting an unsupported generated statement as an established research fact.

---

## TASK-11 — Provenance

Every generated research insight should be associated with source evidence wherever technically possible.

---

## TASK-12 — Async Jobs

Use a queue/worker architecture for:

- Paper retrieval
- PDF processing
- Embedding
- Summarization
- Comparison
- Gap analysis

---

## TASK-13 — Evaluation

Build an evaluation pipeline for:

- Retrieval
- Summarization
- Structured extraction
- Research-gap analysis
- Citation/provenance
- System performance

---

## TASK-14 — Deployment

Implement:

- Docker
- Environment configuration
- CI/CD
- Database migrations
- Health checks
- Logging
- Metrics
- Worker deployment

---

# 30. Evaluation Strategy

## Model evaluation

Compare:

```text
T5
BART
PEGASUS
```

Possible evaluation dimensions:

- Summary quality
- Relevance
- Coherence
- Factual consistency
- Processing time
- Input/output length
- Resource usage

The C7 reference study directly motivates comparative evaluation of these three transformer models.

---

# 31. Retrieval Evaluation

If retrieval is implemented, evaluate:

- Recall@K
- Precision@K
- MRR
- nDCG@K

Experiments:

```text
BM25
   vs
Dense
   vs
Hybrid
   vs
Hybrid + Reranking
```

---

# 32. Summary Evaluation

ROUGE may be used as one metric, but should not be the only measure.

Also consider:

- Semantic similarity
- Factual consistency
- Relevance
- Coverage
- Human evaluation
- Evidence support

The project's supplied literature itself emphasizes evaluation and robustness of summarization models, so the backend should preserve enough metadata to reproduce model comparisons.

---

# 33. System Evaluation

Measure:

```text
API
├── Response latency
├── Error rate
└── Throughput

Workers
├── Job latency
├── Queue waiting time
├── Retry rate
└── Failure rate

Models
├── Inference latency
├── Token/input size
├── Output size
└── Resource usage

Retrieval
├── Candidate count
├── Top-K latency
└── Retrieval quality

Database
├── Query latency
├── Connection usage
└── Storage growth
```

---

# 34. Testing Strategy

## Unit Tests

Test:

- Chunking
- Metadata normalization
- Deduplication
- Ranking
- Model adapters
- Gap aggregation
- Citation mapping

## Integration Tests

Test:

- API + database
- Retrieval + database
- Worker + queue
- Parser + storage
- Model + analysis pipeline

## Contract Tests

Verify:

- Request schemas
- Response schemas
- Error structures
- API version compatibility

## Failure Tests

Test:

- Invalid PDF
- Corrupted PDF
- API timeout
- Model timeout
- Rate limit
- Duplicate job
- Database failure
- Empty retrieval
- Missing metadata
- Model failure

---

# 35. Security and Reliability

The backend should:

- Validate all uploaded files.
- Restrict file sizes.
- Validate file types.
- Treat external metadata as untrusted.
- Protect API keys.
- Use parameterized database queries.
- Apply authentication if required.
- Apply rate limiting.
- Avoid exposing internal errors.
- Isolate document processing where appropriate.
- Maintain audit/job identifiers.
- Avoid storing sensitive information unnecessarily.

---

# 36. Observability

Every research request should have a correlation identifier.

Example:

```text
request_id
    |
    +---- research_id
              |
              +---- job_id
                     |
                     +---- retrieval_id
                     |
                     +---- processing_id
                     |
                     +---- model_run_id
```

Log:

- Request ID
- Research ID
- Job ID
- Model
- Provider
- Processing time
- Retrieval count
- Number of chunks
- Retry count
- Errors
- Token/input size when available

---

# 37. Recommended Development Order

## Phase 1 — Foundation

```text
FastAPI
PostgreSQL
SQLAlchemy
Pydantic
Configuration
Logging
```

## Phase 2 — Paper Processing

```text
PDF upload
PDF parser
Metadata
Sections
Chunks
```

## Phase 3 — Transformer Layer

```text
T5
BART
PEGASUS
Common model interface
```

## Phase 4 — Structured Analysis

```text
Summary
Method
Results
Limitations
Future Work
```

## Phase 5 — Multi-Paper Analysis

```text
Paper normalization
Comparison
Cross-paper synthesis
Gap candidates
```

## Phase 6 — Retrieval Enhancement

```text
BM25
Embeddings
Vector search
Hybrid retrieval
Reranking
```

## Phase 7 — Async Scalability

```text
Redis
Celery
Workers
Retries
Caching
```

## Phase 8 — Evaluation

```text
Model evaluation
Retrieval evaluation
Faithfulness
Latency
Throughput
```

## Phase 9 — Deployment

```text
Docker
CI/CD
Monitoring
Production configuration
```

---

# 38. Research Experiments for the Backend

The backend contribution can be demonstrated through experiments rather than only implementation.

## Experiment 1 — Transformer comparison

```text
T5 vs BART vs PEGASUS
```

Measure:

- Summary quality
- Processing time
- Resource usage
- Factual consistency

## Experiment 2 — Chunking

```text
Fixed-size chunking
        vs
Section-aware chunking
```

## Experiment 3 — Retrieval

```text
BM25
vs
Dense
vs
Hybrid
```

## Experiment 4 — Reranking

```text
Hybrid retrieval
vs
Hybrid + Cross-Encoder
```

## Experiment 5 — Summarization architecture

```text
Single-pass
vs
Hierarchical
```

## Experiment 6 — Multi-paper analysis

Evaluate whether normalized paper representations improve:

- Comparison
- Limitation aggregation
- Future-work aggregation
- Gap identification

## Experiment 7 — Provenance

Measure:

- Evidence coverage
- Unsupported-claim rate
- Citation completeness

## Experiment 8 — Scalability

Measure:

- Number of papers
- Number of chunks
- Concurrent jobs
- Queue latency
- Worker throughput
- API latency

---

# 39. Technology Decision Principles

## Principle 1 — Research alignment

A technology should have a clear role in the C7 research problem.

## Principle 2 — Replaceability

External services must be replaceable.

## Principle 3 — Evidence before complexity

Do not introduce a distributed vector database or complex infrastructure before benchmarking the simpler architecture.

## Principle 4 — Async by design

Long-running model/document tasks should not block API requests.

## Principle 5 — Provenance first

Research outputs must remain traceable to source material.

## Principle 6 — Reproducibility

Store model/configuration/version information required to reproduce results.

## Principle 7 — Failure tolerance

One failed paper or provider should not terminate the entire research request.

---

# 40. Proposed MVP

The first working version should NOT attempt every advanced feature.

### MVP

```text
User Question
      ↓
Paper Input / Basic Retrieval
      ↓
PDF Processing
      ↓
Section-Aware Chunking
      ↓
T5 / BART / PEGASUS
      ↓
Structured Summary
      ↓
Limitations
      ↓
Future Work
      ↓
Multi-Paper Comparison
      ↓
Basic Gap Identification
      ↓
API Response
```

### Then add

```text
Hybrid Retrieval
      ↓
Embeddings
      ↓
Reranking
      ↓
Provenance
      ↓
Async Workers
      ↓
Caching
      ↓
Evaluation
      ↓
Scalability
```

---

# 41. Definition of Done

The backend can be considered complete for the project when:

- [ ] Research questions can be submitted through an API.
- [ ] Multiple papers can be associated with a research request.
- [ ] PDFs can be processed reliably.
- [ ] Paper sections can be preserved.
- [ ] Documents can be chunked.
- [ ] T5, BART, and PEGASUS can be evaluated through a common interface.
- [ ] Structured summaries can be generated.
- [ ] Limitations can be extracted.
- [ ] Future work can be extracted.
- [ ] Multiple papers can be compared.
- [ ] Research-gap candidates can be generated from evidence.
- [ ] Source evidence can be traced.
- [ ] Long-running work executes asynchronously.
- [ ] Jobs can be retried safely.
- [ ] Database migrations are version-controlled.
- [ ] API contracts are documented.
- [ ] Unit/integration/failure tests exist.
- [ ] Model evaluation results are persisted.
- [ ] Logging and monitoring exist.
- [ ] Backend can be deployed reproducibly.
- [ ] Major providers/models can be changed without rewriting the core pipeline.

---

# 42. Backend Contribution Statement

The backend contribution to the C7 project can be described as:

> **Design and implementation of a modular and scalable backend pipeline for scientific research-paper ingestion, document processing, transformer-based summarization, structured research-information extraction, multi-paper comparison, evidence/provenance management, and research-gap identification.**

The backend is responsible for converting the C7 research objectives into a reproducible software system while keeping the model, retrieval, parser, storage, and external-provider components replaceable.

---

# 43. Final Architecture Summary

```text
                    ┌───────────────────┐
                    │   Research User   │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │    Frontend       │
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │   FastAPI API     │
                    └─────────┬─────────┘
                              │
                              ▼
                 ┌────────────────────────┐
                 │ Research Orchestrator  │
                 └───────────┬────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
        ▼                    ▼                    ▼
   Retrieval            Processing           Summarization
   Service              Service              Service
        │                    │                    │
        ▼                    ▼                    ▼
 Scholarly APIs        PDF/GROBID           T5/BART/
 BM25/Dense            Sections              PEGASUS
 Embeddings            Chunks
        │                    │                    │
        └────────────────────┼────────────────────┘
                             ▼
                  ┌──────────────────────┐
                  │ Structured Analysis  │
                  └──────────┬───────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
          Comparison    Limitations     Future Work
              │              │              │
              └──────────────┼──────────────┘
                             ▼
                    Research Gap Analysis
                             │
                             ▼
                    Evidence / Provenance
                             │
                             ▼
                  ┌──────────────────────┐
                  │ PostgreSQL + Cache   │
                  │ + Vector Layer       │
                  └──────────┬───────────┘
                             │
                             ▼
                       Async Workers
                             │
                             ▼
                      Evaluation Layer
```

---

# 44. C7 Reference Papers

The supplied C7 project materials list the following core references:

1. **Daraghmi, E., Atwe, L., & Jaber, A. (2025).**  
   *A Comparative Study of PEGASUS, BART, and T5 for Text Summarization Across Diverse Datasets.* Future Internet, 17(9), 389.  
   DOI: `10.3390/fi17090389`

2. **Sharmila, P., Nethikonda, P. S., Srikanth, G. N., Nihal, B. N. S., & Begum, S. K. (2025).**  
   *Multi-Document Text Summarization Using Ensemble of Attention-Based Transformer Models.* IMACSI 2025, pp. 756–761.  
   DOI: `10.5220/0014207300004932`

3. **Rehman, T., Ghosh, S., Das, K., Bhattacharjee, S., Sanyal, D. K., & Chattopadhyay, S. (2025).**  
   *Evaluating LLMs and Pre-trained Models for Text Summarization Across Diverse Datasets.*  
   arXiv: `2502.19339`

4. **Demeter, D., Agarwal, O., Igeri, S. B., Sterbentz, M., Molino, N., Conroy, J. M., & Nenkova, A. (2023).**  
   *Summarization from Leaderboards to Practice: Choosing a Representation Backbone and Ensuring Robustness.*  
   arXiv: `2306.10555`

5. **Rehman, T., Das, S., Sanyal, D. K., & Chattopadhyay, S. (2023).**  
   *An Analysis of Abstractive Text Summarization Using Pre-trained Models.*  
   arXiv: `2303.12796`

---

# 45. Important Distinction for the Project Report

Use the following distinction when writing the thesis, PPT, or viva documentation.

### Directly supported by C7 project materials

- Research-paper summarization
- Transformer-based summarization
- T5
- BART
- PEGASUS
- Multi-document summarization
- Research-gap identification
- Limitation extraction
- Future-work analysis
- Multi-paper comparison
- Model evaluation

### Backend implementation decisions

- FastAPI
- PostgreSQL
- SQLAlchemy
- Redis
- Celery
- GROBID
- pgvector
- Qdrant
- BM25
- Dense embeddings
- RRF
- Cross-Encoder
- Docker
- OpenTelemetry
- API versioning
- Caching
- Async workers

The second category should be presented as **engineering choices made to implement and scale the research system**, not as claims that the C7 papers require those technologies.

---

# 46. Final Backend Goal

The final backend should transform:

```text
A collection of research papers
```

into:

```text
Structured paper knowledge
        +
Transformer-generated summaries
        +
Limitations
        +
Future research directions
        +
Cross-paper comparison
        +
Evidence-backed research-gap candidates
        +
Evaluation results
```

while remaining:

**Modular → Scalable → Testable → Reproducible → Observable → Replaceable**

