# TODO — Database Architecture for C7 Research Paper Summarization & Gap Identification

## Context

- **Project:** C7 — Research Paper Summarization and Gap Identification Using Transformers.
- **Backend focus:** scalable persistence, provenance, job state, paper/document storage metadata, structured research analysis, comparison, research-gap evidence, model evaluation, and operational performance.
- **C7 scope:** the supplied abstract specifies structured summaries, research-gap identification, limitation extraction, future-work analysis, comparative analysis of multiple papers, and evaluation of T5, BART, and PEGASUS. 
- **Primary project evidence:** the C7 abstract states that the system should analyze multiple English-language research papers and generate structured research insights. fileciteturn8file0L20-L56
- **Research review evidence:** the project review identifies the need to combine summarization with gap identification, limitation extraction, future-work analysis, and multi-paper comparison. fileciteturn8file4L235-L245
- **Database engine currently in use:** **TBD — verify from the backend repository/configuration before implementation.**
- **Recommended relational engine:** PostgreSQL.
- **Recommended ORM/migration layer:** SQLAlchemy 2.x + Alembic if the backend is Python/FastAPI.
- **Recommended cache/job infrastructure:** Redis, used for transient cache and queue/broker duties where required; PostgreSQL remains the source of truth.
- **Expected workload:** read/write mixed; relatively write-heavy during paper ingestion and processing, read-heavy when users inspect summaries, comparisons, evidence, and job status.
- **Data growth:** potentially large because paper chunks, model runs, evidence links, and evaluation results grow with every processed paper/job.
- **Multi-tenancy:** not required by the C7 abstract; keep a `user_id`/tenant boundary possible without forcing a multi-tenant design prematurely.
- **Retention:** raw uploaded documents and generated artifacts should have an explicit retention policy; metadata and provenance should be retained longer than temporary processing artifacts.

---

# Database Plan

## Schema Architecture

- [ ] **DB-PLAN-1.1 [Core relational model]**
  - **Tables Affected:** `users`, `research_requests`, `research_jobs`, `papers`, `paper_authors`, `documents`, `document_versions`, `sections`, `chunks`
  - **Migration Strategy:** Standard Alembic migrations for initial schema; create tables before dependent foreign keys where necessary.
  - **Rollback Plan:** Drop dependent tables/constraints in reverse dependency order; retain migration history.
  - **Performance Impact:** Normalized 3NF design reduces update anomalies and keeps metadata reusable across jobs.

- [ ] **DB-PLAN-1.2 [Research-analysis model]**
  - **Tables Affected:** `summaries`, `limitations`, `future_work_items`, `comparisons`, `comparison_items`, `research_gaps`, `gap_evidence`
  - **Migration Strategy:** Add after the ingestion/job schema so analysis records always reference stable paper/document IDs.
  - **Rollback Plan:** Remove analysis tables only after dependent API versions are no longer deployed.
  - **Performance Impact:** Structured rows make filtering and comparison queries efficient; large generated text should be stored separately from high-frequency status data.

- [ ] **DB-PLAN-1.3 [Evidence/provenance model]**
  - **Tables Affected:** `evidence_spans`, `evidence_links`, `citations`, `model_runs`
  - **Migration Strategy:** Add foreign keys to source chunks, papers, jobs, and model runs.
  - **Rollback Plan:** Remove dependent evidence links before source entities.
  - **Performance Impact:** Evidence lookups should use composite indexes on the source and target IDs.

- [ ] **DB-PLAN-1.4 [Evaluation model]**
  - **Tables Affected:** `evaluation_runs`, `evaluation_metrics`, `evaluation_samples`
  - **Migration Strategy:** Independent migration after model-run tables.
  - **Rollback Plan:** Drop evaluation child tables before evaluation runs.
  - **Performance Impact:** Append-oriented evaluation tables should be indexed primarily by experiment/run identifiers rather than every metric column.

- [ ] **DB-PLAN-1.5 [Operational data]**
  - **Tables Affected:** `job_events`, optional `api_request_audit`, optional `error_events`
  - **Migration Strategy:** Add only if application observability cannot be satisfied by external logs.
  - **Rollback Plan:** Drop operational tables after exporting required audit records.
  - **Performance Impact:** High-write tables should avoid excessive secondary indexes and may require partitioning at scale.

---

# Database Items

## 1. Core Tables

- [ ] **DB-ITEM-1.1 [users]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);
```
  - **Rationale:** Provides a stable owner boundary for research requests without coupling research records directly to authentication implementation.
  - **Testing:** Verify unique email enforcement, soft-delete behavior, and foreign-key ownership.

- [ ] **DB-ITEM-1.2 [research_requests]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE research_requests (
    id UUID PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE RESTRICT,
    research_question TEXT NOT NULL,
    topic TEXT,
    language_code VARCHAR(10) NOT NULL DEFAULT 'en',
    status TEXT NOT NULL CHECK (
        status IN ('draft','queued','running','completed','failed','cancelled')
    ),
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_research_requests_user_created
    ON research_requests(user_id, created_at DESC);

CREATE INDEX idx_research_requests_status
    ON research_requests(status, created_at DESC);
```
  - **Rationale:** A research request is the top-level unit connecting a question to a collection of papers and analysis results.
  - **Testing:** Test status transitions and JSONB configuration validation at the application/database boundary.

- [ ] **DB-ITEM-1.3 [research_jobs]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE research_jobs (
    id UUID PRIMARY KEY,
    research_request_id UUID NOT NULL
        REFERENCES research_requests(id) ON DELETE CASCADE,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('queued','running','completed','failed','retrying','cancelled')
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    progress_percent NUMERIC(5,2)
        CHECK (progress_percent IS NULL OR progress_percent BETWEEN 0 AND 100),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    error_code TEXT,
    error_message TEXT,
    worker_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_jobs_request_created
    ON research_jobs(research_request_id, created_at DESC);

CREATE INDEX idx_jobs_status_created
    ON research_jobs(status, created_at);
```
  - **Rationale:** Long-running paper processing and transformer inference should be asynchronous.
  - **Testing:** Verify atomic state changes and safe retries.

- [ ] **DB-ITEM-1.4 [papers]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE papers (
    id UUID PRIMARY KEY,
    doi TEXT UNIQUE,
    title TEXT NOT NULL,
    abstract TEXT,
    publication_year SMALLINT,
    venue TEXT,
    source_url TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_papers_title
    ON papers USING GIN (to_tsvector('english', title));

CREATE INDEX idx_papers_year
    ON papers(publication_year);
```
  - **Rationale:** Canonical paper metadata should be reusable across multiple research requests.
  - **Testing:** Test DOI uniqueness, duplicate ingestion, and full-text title search.

- [ ] **DB-ITEM-1.5 [research_request_papers]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE research_request_papers (
    research_request_id UUID NOT NULL
        REFERENCES research_requests(id) ON DELETE CASCADE,
    paper_id UUID NOT NULL
        REFERENCES papers(id) ON DELETE RESTRICT,
    relevance_score NUMERIC(8,5),
    source_type TEXT,
    selected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (research_request_id, paper_id)
);

CREATE INDEX idx_request_papers_paper
    ON research_request_papers(paper_id, research_request_id);
```
  - **Rationale:** One paper can participate in many research requests, and one request can contain many papers.
  - **Testing:** Verify duplicate pair prevention and cascade behavior.

---

## 2. Document Processing Tables

- [ ] **DB-ITEM-2.1 [documents]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    paper_id UUID REFERENCES papers(id) ON DELETE CASCADE,
    document_type TEXT NOT NULL CHECK (
        document_type IN ('pdf','text','html','other')
    ),
    storage_uri TEXT NOT NULL,
    checksum_sha256 CHAR(64) NOT NULL,
    mime_type TEXT,
    file_size_bytes BIGINT CHECK (file_size_bytes >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX uq_documents_checksum
    ON documents(checksum_sha256);
```
  - **Rationale:** Keep large binary files outside PostgreSQL while storing immutable identity and storage metadata in PostgreSQL.
  - **Testing:** Verify checksum deduplication and metadata consistency.

- [ ] **DB-ITEM-2.2 [document_versions]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE document_versions (
    id UUID PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    parser_name TEXT NOT NULL,
    parser_version TEXT,
    extraction_status TEXT NOT NULL,
    extracted_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_document_versions_document
    ON document_versions(document_id, created_at DESC);
```
  - **Rationale:** Reproducibility requires knowing which parser/version generated the extracted representation.
  - **Testing:** Reprocess the same PDF with different parser versions and verify separate records.

- [ ] **DB-ITEM-2.3 [sections]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE sections (
    id UUID PRIMARY KEY,
    document_version_id UUID NOT NULL
        REFERENCES document_versions(id) ON DELETE CASCADE,
    parent_section_id UUID REFERENCES sections(id) ON DELETE SET NULL,
    section_type TEXT,
    heading TEXT,
    sequence_no INTEGER NOT NULL,
    page_start INTEGER,
    page_end INTEGER,
    text TEXT NOT NULL
);

CREATE INDEX idx_sections_document_sequence
    ON sections(document_version_id, sequence_no);

CREATE INDEX idx_sections_type
    ON sections(section_type);
```
  - **Rationale:** Section-aware processing is important for scientific papers because Methods, Results, Limitations, and Future Work have different analytical meaning.
  - **Testing:** Validate ordering, hierarchy, and source-page metadata.

- [ ] **DB-ITEM-2.4 [chunks]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE chunks (
    id UUID PRIMARY KEY,
    section_id UUID NOT NULL
        REFERENCES sections(id) ON DELETE CASCADE,
    sequence_no INTEGER NOT NULL,
    text TEXT NOT NULL,
    token_count INTEGER,
    page_start INTEGER,
    page_end INTEGER,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(section_id, sequence_no)
);

CREATE INDEX idx_chunks_section_sequence
    ON chunks(section_id, sequence_no);

CREATE INDEX idx_chunks_text_fts
    ON chunks USING GIN (to_tsvector('english', text));
```
  - **Rationale:** Chunks are the primary evidence/retrieval unit and need deterministic ordering.
  - **Testing:** Verify no duplicate sequence values within a section and compare FTS query plans.

---

## 3. Model and Summarization Tables

- [ ] **DB-ITEM-3.1 [model_runs]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE model_runs (
    id UUID PRIMARY KEY,
    research_job_id UUID REFERENCES research_jobs(id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    model_version TEXT,
    task_type TEXT NOT NULL,
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    input_token_count BIGINT,
    output_token_count BIGINT,
    latency_ms BIGINT,
    status TEXT NOT NULL CHECK (
        status IN ('queued','running','completed','failed')
    ),
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_model_runs_job
    ON model_runs(research_job_id, created_at DESC);

CREATE INDEX idx_model_runs_model_task
    ON model_runs(model_name, task_type, created_at DESC);
```
  - **Rationale:** The C7 project explicitly evaluates T5, BART, and PEGASUS. Persisting model-run metadata makes the comparison reproducible. fileciteturn8file0L35-L51
  - **Testing:** Verify that each model execution records configuration, timing, status, and errors.

- [ ] **DB-ITEM-3.2 [summaries]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE summaries (
    id UUID PRIMARY KEY,
    paper_id UUID REFERENCES papers(id) ON DELETE CASCADE,
    research_request_id UUID REFERENCES research_requests(id) ON DELETE CASCADE,
    model_run_id UUID REFERENCES model_runs(id) ON DELETE SET NULL,
    summary_type TEXT NOT NULL,
    summary_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_summaries_request
    ON summaries(research_request_id, created_at DESC);

CREATE INDEX idx_summaries_paper_type
    ON summaries(paper_id, summary_type, created_at DESC);
```
  - **Rationale:** Keep generated summaries versioned rather than overwriting previous model outputs.
  - **Testing:** Generate multiple model outputs for the same paper and verify independent records.

---

## 4. Structured Research Analysis Tables

- [ ] **DB-ITEM-4.1 [limitations]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE limitations (
    id UUID PRIMARY KEY,
    paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    research_request_id UUID REFERENCES research_requests(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    confidence NUMERIC(6,5),
    model_run_id UUID REFERENCES model_runs(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_limitations_paper_request
    ON limitations(paper_id, research_request_id);
```
  - **Rationale:** Limitation extraction is a core C7 capability rather than a free-form note. fileciteturn8file0L42-L49
  - **Testing:** Verify confidence range and evidence linkage.

- [ ] **DB-ITEM-4.2 [future_work_items]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE future_work_items (
    id UUID PRIMARY KEY,
    paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    research_request_id UUID REFERENCES research_requests(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    confidence NUMERIC(6,5),
    model_run_id UUID REFERENCES model_runs(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_future_work_paper_request
    ON future_work_items(paper_id, research_request_id);
```
  - **Rationale:** Future-work analysis is explicitly part of the C7 research objective. fileciteturn8file0L42-L49
  - **Testing:** Verify paper/request ownership and confidence constraints.

- [ ] **DB-ITEM-4.3 [comparisons]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE comparisons (
    id UUID PRIMARY KEY,
    research_request_id UUID NOT NULL
        REFERENCES research_requests(id) ON DELETE CASCADE,
    title TEXT,
    methodology TEXT,
    findings TEXT,
    limitations TEXT,
    future_work TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_comparisons_request
    ON comparisons(research_request_id, created_at DESC);
```
  - **Rationale:** C7 requires comparative analysis of multiple papers on the same topic. fileciteturn8file0L45-L49
  - **Testing:** Verify comparison belongs to the intended research request.

- [ ] **DB-ITEM-4.4 [research_gaps]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE research_gaps (
    id UUID PRIMARY KEY,
    research_request_id UUID NOT NULL
        REFERENCES research_requests(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    rationale TEXT,
    confidence NUMERIC(6,5),
    status TEXT NOT NULL DEFAULT 'candidate' CHECK (
        status IN ('candidate','reviewed','accepted','rejected')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_gaps_request_status
    ON research_gaps(research_request_id, status, created_at DESC);
```
  - **Rationale:** A gap is an analysis object, not simply text appended to a summary.
  - **Testing:** Verify status transitions and request ownership.

---

## 5. Evidence and Provenance

- [ ] **DB-ITEM-5.1 [evidence_spans]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE evidence_spans (
    id UUID PRIMARY KEY,
    chunk_id UUID NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
    start_offset INTEGER,
    end_offset INTEGER,
    quoted_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_evidence_spans_chunk
    ON evidence_spans(chunk_id);
```
  - **Rationale:** Generated insights should be traceable to source text whenever possible.
  - **Testing:** Validate offsets and ensure the quoted text corresponds to the source chunk.

- [ ] **DB-ITEM-5.2 [evidence_links]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE evidence_links (
    id UUID PRIMARY KEY,
    evidence_span_id UUID NOT NULL
        REFERENCES evidence_spans(id) ON DELETE CASCADE,
    target_type TEXT NOT NULL,
    target_id UUID NOT NULL,
    relation_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_evidence_links_target
    ON evidence_links(target_type, target_id);

CREATE INDEX idx_evidence_links_source
    ON evidence_links(evidence_span_id);
```
  - **Rationale:** Supports provenance from a gap, limitation, future-work item, or summary claim back to source evidence.
  - **Testing:** Verify source deletion behavior and target lookup performance.

- [ ] **DB-ITEM-5.3 [citations]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE citations (
    id UUID PRIMARY KEY,
    source_paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    cited_paper_id UUID REFERENCES papers(id) ON DELETE SET NULL,
    citation_text TEXT,
    context_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_citations_source
    ON citations(source_paper_id);

CREATE INDEX idx_citations_cited
    ON citations(cited_paper_id);
```
  - **Rationale:** Provides a foundation for future citation-network and literature-relationship features without making them mandatory for MVP.
  - **Testing:** Validate self-citation and missing cited-paper cases.

---

# Retrieval and Vector Data

- [ ] **DB-ITEM-6.1 [retrieval_runs]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE retrieval_runs (
    id UUID PRIMARY KEY,
    research_job_id UUID REFERENCES research_jobs(id) ON DELETE CASCADE,
    strategy TEXT NOT NULL,
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```
  - **Rationale:** Retrieval should be measurable and replaceable. Candidate strategies include BM25, dense retrieval, hybrid retrieval, and optional reranking.
  - **Testing:** Persist strategy/config and compare retrieval metrics across runs.

- [ ] **DB-ITEM-6.2 [retrieval_results]**
  - **Type:** Schema
  - **DDL/DML:**
```sql
CREATE TABLE retrieval_results (
    id UUID PRIMARY KEY,
    retrieval_run_id UUID NOT NULL
        REFERENCES retrieval_runs(id) ON DELETE CASCADE,
    chunk_id UUID NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
    rank INTEGER NOT NULL CHECK (rank > 0),
    score DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(retrieval_run_id, rank)
);

CREATE INDEX idx_retrieval_results_run_score
    ON retrieval_results(retrieval_run_id, score DESC);

CREATE INDEX idx_retrieval_results_chunk
    ON retrieval_results(chunk_id);
```
  - **Rationale:** Allows retrieval quality to be evaluated independently of summarization quality.
  - **Testing:** Check rank uniqueness and top-K retrieval query performance.

- [ ] **DB-ITEM-6.3 [embeddings — conditional]**
  - **Type:** Schema extension
  - **DDL/DML:**
```sql
-- Only if pgvector is selected after benchmarking.
CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE chunks
ADD COLUMN embedding vector(<EMBEDDING_DIMENSION>);
```
  - **Rationale:** Dense retrieval may be useful for semantic matching, but vector storage should be introduced based on measured requirements rather than speculation.
  - **Testing:** Benchmark insertion, ANN search latency, recall@K, and index build time before production adoption.

---

# Indexing Strategy

- [ ] **DB-INDEX-1.1 [foreign-key indexes]**
  - Add indexes to high-cardinality foreign keys used for request/job/paper lookups.
  - Verify each index is used through `EXPLAIN (ANALYZE, BUFFERS)`.

- [ ] **DB-INDEX-1.2 [job polling]**
  - Use `(status, created_at)` for queue/status queries.
  - Consider a partial index for active jobs only after workload measurement:
```sql
CREATE INDEX idx_jobs_active
ON research_jobs(created_at)
WHERE status IN ('queued','running','retrying');
```

- [ ] **DB-INDEX-1.3 [paper lookup]**
  - DOI unique index for exact identity.
  - B-tree year index for year filtering.
  - GIN full-text index for title/abstract/chunk search where required.

- [ ] **DB-INDEX-1.4 [provenance traversal]**
  - Index evidence links by `(target_type, target_id)`.
  - Index source evidence by `evidence_span_id`.

- [ ] **DB-INDEX-1.5 [avoid speculative indexes]**
  - Do not index every column.
  - Review `pg_stat_user_indexes` and query plans before retaining low-value indexes.

---

# Query Optimization Tasks

- [ ] **DB-QUERY-1.1 [research request status]**
  - Optimize the common query that returns request status and most recent job.
  - Expected access pattern:
```sql
SELECT r.id, r.status, j.id AS job_id, j.status AS job_status,
       j.progress_percent, j.updated_at
FROM research_requests r
LEFT JOIN LATERAL (
    SELECT id, status, progress_percent, updated_at
    FROM research_jobs
    WHERE research_request_id = r.id
    ORDER BY created_at DESC
    LIMIT 1
) j ON true
WHERE r.id = :research_request_id;
```
  - Verify with `EXPLAIN (ANALYZE, BUFFERS)`.

- [ ] **DB-QUERY-1.2 [paper evidence retrieval]**
  - Fetch only required columns from chunks/evidence instead of `SELECT *`.
  - Use indexed joins on `section_id`, `document_version_id`, and `paper_id`.

- [ ] **DB-QUERY-1.3 [comparison loading]**
  - Avoid N+1 queries when loading papers, summaries, limitations, and future-work items.
  - Use bounded batch queries or carefully designed joins.

- [ ] **DB-QUERY-1.4 [pagination]**
  - Prefer keyset pagination for large paper/chunk/result lists.
  - Avoid unbounded `OFFSET` for deep pages.

- [ ] **DB-QUERY-1.5 [large analysis result queries]**
  - Fetch analysis records by request and status with composite indexes.
  - Use projections rather than full large text payloads for list endpoints.

---

# Migration Plan

- [ ] **DB-MIGRATION-1.1 [initial schema]**
  - Create core entities in dependency order.
  - Add constraints after base tables exist where this simplifies deployment.

- [ ] **DB-MIGRATION-1.2 [backward compatibility]**
  - New application versions must tolerate new nullable columns before those columns become mandatory.
  - Use expand → migrate/backfill → contract for breaking changes.

- [ ] **DB-MIGRATION-1.3 [large backfills]**
  - Never backfill millions of chunks in one transaction.
  - Process in bounded batches.
  - Track progress separately.

- [ ] **DB-MIGRATION-1.4 [index creation]**
  - For production-scale tables, evaluate `CREATE INDEX CONCURRENTLY`.
  - Do not put concurrently-created indexes into a transaction that cannot support the command.

- [ ] **DB-MIGRATION-1.5 [rollback]**
  - Every schema migration must have a documented down/rollback procedure.
  - Data-destructive rollback must be explicitly flagged; prefer reversible schema changes.

---

# Performance and Scaling

- [ ] **DB-PERF-1.1 [connection pooling]**
  - Use SQLAlchemy connection pooling.
  - If deployment contains many API/worker processes, evaluate PgBouncer.
  - Measure active connections before selecting pool sizes.

- [ ] **DB-PERF-1.2 [slow query monitoring]**
  - Enable `pg_stat_statements`.
  - Define an initial slow-query threshold.
  - Review query latency, calls, shared blocks read/hit, and total execution time.

- [ ] **DB-PERF-1.3 [vacuum/autovacuum]**
  - Monitor dead tuples and table growth.
  - Tune autovacuum for high-write tables such as jobs, events, retrieval results, and model runs.

- [ ] **DB-PERF-1.4 [large tables]**
  - Monitor `chunks`, `retrieval_results`, `model_runs`, `job_events`, and `evaluation_metrics`.
  - Partition only after measured growth/query evidence justifies the added complexity.

- [ ] **DB-PERF-1.5 [caching]**
  - Redis may cache:
    - paper metadata,
    - repeated search results,
    - model metadata,
    - short-lived job/status information.
  - Do not cache authoritative analysis results without a clear invalidation/versioning strategy.

---

# Data Integrity and Concurrency

- [ ] **DB-INTEGRITY-1.1 [foreign keys]**
  - Use foreign keys for every ownership relationship that must remain consistent.

- [ ] **DB-INTEGRITY-1.2 [idempotency]**
  - Add an application-level idempotency key to research-job creation if duplicate client submissions are possible.

- [ ] **DB-INTEGRITY-1.3 [job claiming]**
  - Use a transaction with row locking/`FOR UPDATE SKIP LOCKED` if PostgreSQL is used for worker task claiming.
  - If Redis/Celery owns the queue, PostgreSQL should still enforce valid job state transitions.

- [ ] **DB-INTEGRITY-1.4 [state transitions]**
  - Define allowed job transitions:
    - `queued → running`
    - `running → completed`
    - `running → failed`
    - `failed → retrying`
    - `retrying → running`
    - `queued/running → cancelled` where supported.

- [ ] **DB-INTEGRITY-1.5 [duplicate paper ingestion]**
  - Use DOI where available.
  - Use SHA-256 checksum for document identity.
  - Do not rely on title matching alone for canonical identity.

---

# Security

- [ ] **DB-SEC-1.1 [SQL injection]**
  - Use parameterized queries/SQLAlchemy expressions.
  - Never concatenate user-supplied research questions into SQL.

- [ ] **DB-SEC-1.2 [authorization]**
  - Every request-scoped query must verify ownership/authorization before returning data.

- [ ] **DB-SEC-1.3 [uploaded files]**
  - Store PDFs outside the relational database.
  - Validate MIME type, size, checksum, and parser safety.
  - Do not execute uploaded content.

- [ ] **DB-SEC-1.4 [secrets]**
  - Database credentials must be supplied through environment/secret management, never committed to migrations or source code.

- [ ] **DB-SEC-1.5 [encryption]**
  - Use TLS for database connections where required by deployment.
  - Use encrypted disk/object storage for stored documents and backups.

---

# Evaluation Data Model

- [ ] **DB-EVAL-1.1 [evaluation_runs]**
  - Store model, dataset, configuration, date, code/model version, and run status.

- [ ] **DB-EVAL-1.2 [evaluation_metrics]**
  - Store metric name/value independently to support new metrics without schema redesign.

```sql
CREATE TABLE evaluation_runs (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT,
    dataset_name TEXT,
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE evaluation_metrics (
    id UUID PRIMARY KEY,
    evaluation_run_id UUID NOT NULL
        REFERENCES evaluation_runs(id) ON DELETE CASCADE,
    metric_name TEXT NOT NULL,
    metric_value DOUBLE PRECISION NOT NULL,
    split TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_eval_metrics_run
    ON evaluation_metrics(evaluation_run_id, metric_name);
```

- [ ] **DB-EVAL-1.3 [model comparison]**
  - Ensure T5/BART/PEGASUS runs can be compared using identical dataset/configuration metadata where the experiment requires it.
  - The C7 project specifically identifies these three models for evaluation. fileciteturn8file0L50-L52

---

# Proposed Repository Changes

- [ ] **DB-CODE-1.1 [database package]**
  - Add/confirm:
```text
backend/
  app/
    db/
      base.py
      session.py
      models/
      repositories/
      migrations/
    schemas/
    services/
```

- [ ] **DB-CODE-1.2 [Alembic]**
  - Add/confirm:
```text
alembic/
  versions/
  env.py
```

- [ ] **DB-CODE-1.3 [configuration]**
  - Required settings:
```text
DATABASE_URL
DB_POOL_SIZE
DB_MAX_OVERFLOW
DB_POOL_TIMEOUT
DB_POOL_RECYCLE
REDIS_URL
```

- [ ] **DB-CODE-1.4 [repository pattern]**
  - Keep SQL/data-access logic separate from research-domain services.
  - Repositories should not contain transformer or research-analysis business logic.

---

# Commands

- [ ] **DB-CMD-1.1 [local PostgreSQL]**
```bash
docker compose up -d postgres redis
```

- [ ] **DB-CMD-1.2 [Alembic migration]**
```bash
alembic upgrade head
```

- [ ] **DB-CMD-1.3 [create migration]**
```bash
alembic revision --autogenerate -m "create research pipeline schema"
```

- [ ] **DB-CMD-1.4 [rollback one migration]**
```bash
alembic downgrade -1
```

- [ ] **DB-CMD-1.5 [query analysis]**
```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...;
```

- [ ] **DB-CMD-1.6 [PostgreSQL statistics]**
```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

---

# Database Architecture Quality Checklist

- [ ] **DB-QA-1.1** All core tables have primary keys.
- [ ] **DB-QA-1.2** All required foreign keys have explicit `ON DELETE` behavior.
- [ ] **DB-QA-1.3** Required `NOT NULL`, `UNIQUE`, and `CHECK` constraints are enforced at database level.
- [ ] **DB-QA-1.4** No `VARCHAR(255)` defaults are used without a domain reason.
- [ ] **DB-QA-1.5** Naming follows `snake_case`.
- [ ] **DB-QA-1.6** Foreign-key indexes exist for high-frequency relationships.
- [ ] **DB-QA-1.7** Indexes are justified by actual query patterns.
- [ ] **DB-QA-1.8** No duplicate/redundant indexes remain after workload testing.
- [ ] **DB-QA-1.9** Critical queries are checked with `EXPLAIN ANALYZE`.
- [ ] **DB-QA-1.10** No N+1 query patterns exist in paper/comparison/evidence APIs.
- [ ] **DB-QA-1.11** Pagination is bounded and deterministic.
- [ ] **DB-QA-1.12** Every migration has a rollback plan.
- [ ] **DB-QA-1.13** Large backfills are batched.
- [ ] **DB-QA-1.14** Connection pooling is measured and tuned.
- [ ] **DB-QA-1.15** Slow-query monitoring is enabled.
- [ ] **DB-QA-1.16** Autovacuum/table-bloat behavior is monitored.
- [ ] **DB-QA-1.17** Research-job state transitions are concurrency-safe.
- [ ] **DB-QA-1.18** Generated insights retain source/provenance references.
- [ ] **DB-QA-1.19** Model-run configuration and version metadata are persisted.
- [ ] **DB-QA-1.20** T5/BART/PEGASUS evaluation records are reproducible.
- [ ] **DB-QA-1.21** User authorization is applied to request-scoped data.
- [ ] **DB-QA-1.22** Uploaded-document metadata is integrity checked.
- [ ] **DB-QA-1.23** Backups and restore procedures are tested.
- [ ] **DB-QA-1.24** Database load tests use realistic paper/chunk/job volumes.

---

# Recommended Initial ER Relationship

```text
users
  │
  └──< research_requests
          │
          ├──< research_jobs
          │       └──< model_runs
          │
          ├──< research_request_papers >── papers
          │                                  │
          │                                  ├──< documents
          │                                  │      └──< document_versions
          │                                  │             └──< sections
          │                                  │                    └──< chunks
          │                                  │                           └──< evidence_spans
          │                                  │
          │                                  └──< citations
          │
          ├──< summaries
          ├──< limitations
          ├──< future_work_items
          ├──< comparisons
          └──< research_gaps
                    │
                    └──< evidence_links >── evidence_spans
```

---

# Backend-Specific Database Decision Record

- [ ] **DB-DECISION-1.1 [PostgreSQL as source of truth]**
  - Use PostgreSQL for relational metadata, jobs, papers, structured analysis, provenance, and evaluation.
  - Do not split data across multiple databases until a measured requirement exists.

- [ ] **DB-DECISION-1.2 [Object storage for PDFs]**
  - Store uploaded PDFs/object artifacts in object storage or filesystem-backed storage.
  - Store URI/checksum/metadata in PostgreSQL.

- [ ] **DB-DECISION-1.3 [Redis as auxiliary infrastructure]**
  - Use Redis for transient cache and queue/broker integration.
  - Do not make Redis the authoritative store for research results.

- [ ] **DB-DECISION-1.4 [pgvector only when justified]**
  - Start with PostgreSQL-compatible retrieval where possible.
  - Add pgvector after benchmark evidence demonstrates semantic retrieval value.
  - Introduce a separate vector database only if scale/latency requirements justify operational complexity.

- [ ] **DB-DECISION-1.5 [JSONB boundaries]**
  - Use JSONB for model configuration, provider-specific metadata, and evolving metadata.
  - Do not place core relational entities such as papers, jobs, evidence, or gaps entirely inside JSONB.

---

# Implementation Order

- [ ] **DB-ROADMAP-1.1** Implement `users`, `research_requests`, `research_jobs`.
- [ ] **DB-ROADMAP-1.2** Implement `papers`, `research_request_papers`.
- [ ] **DB-ROADMAP-1.3** Implement `documents`, `document_versions`, `sections`, `chunks`.
- [ ] **DB-ROADMAP-1.4** Implement `model_runs`, `summaries`.
- [ ] **DB-ROADMAP-1.5** Implement `limitations`, `future_work_items`, `comparisons`.
- [ ] **DB-ROADMAP-1.6** Implement `research_gaps`, `evidence_spans`, `evidence_links`.
- [ ] **DB-ROADMAP-1.7** Add retrieval-run persistence.
- [ ] **DB-ROADMAP-1.8** Add evaluation tables.
- [ ] **DB-ROADMAP-1.9** Add indexes based on real API/query patterns.
- [ ] **DB-ROADMAP-1.10** Benchmark representative data volume.
- [ ] **DB-ROADMAP-1.11** Tune connection pooling and slow-query monitoring.
- [ ] **DB-ROADMAP-1.12** Decide whether pgvector is necessary after retrieval experiments.

---

# Final Database Architecture Checklist

- [ ] **DB-FINAL-1.1** Schema design reviewed against the C7 research workflow.
- [ ] **DB-FINAL-1.2** Paper → document → section → chunk provenance is complete.
- [ ] **DB-FINAL-1.3** Research request → jobs → model runs are traceable.
- [ ] **DB-FINAL-1.4** Summary → limitation → future work → comparison → gap relationships are queryable.
- [ ] **DB-FINAL-1.5** Research gaps can be traced back to evidence spans and source papers.
- [ ] **DB-FINAL-1.6** T5/BART/PEGASUS experiments can be reproduced from persisted model/configuration metadata.
- [ ] **DB-FINAL-1.7** Critical queries have measured execution plans.
- [ ] **DB-FINAL-1.8** Migration rollback has been tested.
- [ ] **DB-FINAL-1.9** Connection pooling, vacuum, locks, and slow queries are observable.
- [ ] **DB-FINAL-1.10** The database remains mutable: changing the parser, retriever, transformer, or provider does not require redesigning the core schema.

---

## Notes

This file is intentionally a **database-architecture task plan**, not a claim that every proposed table must be implemented in the MVP. The C7 abstract establishes the research capabilities; the schema decisions above translate those capabilities into backend persistence requirements. The project review specifically frames the desired system as multiple papers → transformers → structured output containing summaries and research insights. fileciteturn8file8L323-L330

**Before coding:** inspect the actual backend repository to replace every `TBD` with the real engine/version, current schema, existing migrations, and observed query patterns. Do not create speculative production indexes or tables without confirming their access patterns.
