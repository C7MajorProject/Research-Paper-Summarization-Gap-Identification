# TECHNOLOGY_DECISIONS.md

Legend: **[MANDATORY]** required by project sources; **[REC]** planner recommendation; **[OPT]** optional enhancement.

| # | Decision | Selected | Why | Alternatives | Pros / Cons of selected | Complexity | Expected limitations |
|---|---|---|---|---|---|---|---|
| D1 | Scientific PDF parser [MANDATORY direction per handover] | **GROBID** (Docker, REST `/api/processFulltextDocument`, TEI XML) | Purpose-built for scholarly PDFs; yields header, body divs, references, citation markers with coordinates | PaperMage (conditional Q-01), Nougat, pdfplumber, Docling, Science-parse | + structured refs/sections, mature, CPU OK; − needs Docker/Java service, ~1–5 s/paper, weaker on scanned/unusual layouts | Medium | Fails on scans; section heading normalisation imperfect |
| D2 | Fallback parser | **PyMuPDF** (existing) with block-level extraction + heading heuristics | Already in codebase; fast; no service | pdfminer.six, pypdf | + page numbers trivial; − no references structure, column-order issues | Low | Heuristic sections |
| D3 | Retrieval provider [MANDATORY first provider per handover] | **Semantic Scholar Graph API** `/graph/v1/paper/search` | Chosen by team; fields: title, abstract, year, venue, externalIds(DOI, ArXiv), openAccessPdf, citationCount | OpenAlex, Crossref, arXiv API | + rich metadata; − rate limits without key, `openAccessPdf` often null | Low | 429s; incomplete abstracts. Interface allows OpenAlex later [OPT] |
| D4 | Dedup | Canonical IDs (DOI lower/stripped, arXiv ID version-stripped, S2 paperId) → fallback normalised-title + year + first-author surname with `rapidfuzz` ratio ≥ 95 | Deterministic, explainable | Embedding-based dedup | + cheap, testable; − misses heavily retitled versions | Low | False merges for generic titles (guard with year+author) |
| D5 | Backend framework | **FastAPI + Pydantic v2** | Typed contracts → OpenAPI automatically; matches Python ML stack | Flask, Django | + auto docs, async IO; − more boilerplate than scripts | Low | — |
| D6 | DB | **SQLite + SQLAlchemy 2** default; PostgreSQL [OPT] | Zero-setup for demo; same ORM | PostgreSQL first | + simple; − no concurrency | Low | Swap if multi-user |
| D7 | Job queue | FastAPI BackgroundTasks [REC]; Redis+Celery [OPT] | Scale is a student project; avoid infra | Celery | + simplicity | Low | No durable retries |
| D8 | Sentence embeddings (gap engine) | Keep **all-MiniLM-L6-v2** [existing]; ablate **SciBERT-based sentence embeddings / `allenai-specter`** [REC experiment] | Preserve work; test if domain model helps | SciBERT mean-pool (raw), SPECTER2 | + fast CPU; − general-domain | Low | Evaluate on labelled set (M3) |
| D9 | Summarisation models [MANDATORY: T5, BART, PEGASUS] | HF checkpoints: `t5-base` (or `google/flan-t5-base`), `facebook/bart-large-cnn` (and `facebook/bart-large-xsum` optional), `google/pegasus-arxiv` (scientific) / `google/pegasus-large` | Scientific-domain checkpoint for PEGASUS exists; BART-large-cnn is the README choice | LED/Longformer, LLM API | + comparable pretrained baselines, CPU-feasible with short inputs; − 512–1024 token limits → needs chunking | Medium | CPU latency; hallucination |
| D10 | Long input handling | Section-aware chunking (≤ model max tokens − margin) + hierarchical summarisation (chunk summaries → final) | Papers ≫ 1024 tokens | Truncation | + covers paper; − error accumulation | Medium | Quality loss; evaluate vs truncation baseline |
| D11 | Summ. metrics | ROUGE-1/2/L (`rouge-score`), BERTScore, [OPT] SummaC/NLI factuality | Standard; handover paper uses ROUGE/METEOR/BERTScore | METEOR, LLM-judge | + comparable to literature; − ROUGE weak for abstractive | Low | Metrics ≠ factuality → add human eval |
| D12 | Cross-paper gap synthesis | Embed limitation/future-work sentences → agglomerative clustering (cosine) → rank clusters by number of distinct papers + mean similarity; each cluster cites evidence | Evidence-grounded, explainable, no extra training | BERTopic (README), LLM generation | + traceable; − cluster labels need templates/extractive medoid | Medium | Quality dependent on extraction |
| D13 | Vector index | In-memory NumPy/`scikit-learn` for ≤ few hundred sentences; FAISS/pgvector [OPT] | Scale small | FAISS | simpler | Low | — |
| D14 | Retrieval enhancements (BM25, dense, RRF, cross-encoder) | [OPT] only after M2 acceptance | Handover Decision 7 | — | — | High | — |
| D15 | Frontend | Decide per Q-04. Default [REC]: React/Next.js app consuming the REST API, **or** Streamlit if the frontend member already uses it | Existing README/Skills | Streamlit | — | Medium | — |
| D16 | Testing | pytest, `responses`/`respx` for HTTP mocks, fixtures of 5–10 small PDFs | Repeatable | — | — | Low | — |
| D17 | Packaging | Docker Compose: `grobid` + `api` (+ `frontend`) | Reproducible | Conda | — | Low | GROBID image ~ GBs |
| D18 | Config/reproducibility | YAML settings, pinned `requirements.lock`, seeds, env dump | Research reproducibility | — | — | Low | — |

## GROBID specifics
Image: `lfoppiano/grobid:<pinned-version>` (CRF-only image is lighter for CPU; deep-learning image heavier) — pick the lightweight one; record version from `GET /api/version`. Endpoint params: `consolidateHeader=0` (offline), `consolidateCitations=0`, `teiCoordinates=head,s,biblStruct,ref` (for page numbers), `segmentSentences=1`.

## Semantic Scholar specifics
Base `https://api.graph.semanticscholar.org/graph/v1`. Search fields: `paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,citationCount,url`. Optional header `x-api-key`. Verify current rate limits and field names against the live docs at implementation time (task M2-040 step 1) — do not rely on this table.


---
## Update 2026-12-18 (official plan)
| # | Decision | Change |
|---|---|---|
| D1 | Parsers | GROBID + PyMuPDF fallback **+ papermage (mandatory comparison, official 2.2)** |
| D3 | Retrieval | Semantic Scholar via the named `semanticscholar` library (wrap behind our interface) incl. **citations & references (2.3)** |
| D9 | Summarisation | **Fine-tune** BART/T5/PEGASUS with `transformers` + **PEFT (LoRA)** on Colab/Kaggle GPU; equal-budget protocol (M3-104); LED (`allenai/led-base-16384`) and LongT5 (`google/long-t5-tglobal-base`) baselines ⚠verify; local LLM via **Ollama** |
| D15 | Frontend | Official **M9**; out of scope through M3 |
| D19 | Training stack | HF `Seq2SeqTrainer` + `peft` + `accelerate`; resumable; fp16 on T4; gradient checkpointing; CSV logging (W&B optional) |
| D20 | Metrics | `rouge-score`/`evaluate`, `bert-score`, bootstrap CIs |
