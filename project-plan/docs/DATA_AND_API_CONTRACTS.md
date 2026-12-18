# DATA_AND_API_CONTRACTS.md — single source of truth

All models live in `src/csmc07/schemas.py` (Pydantic v2). Fields marked `?` are optional. Any change here requires updating all dependent tasks.

## 1. Core schemas

```python
class Author(BaseModel):
    name: str
    affiliation: str | None = None

class PaperRecord(BaseModel):            # retrieval/normalised metadata
    paper_id: str                        # internal stable id: "p_" + first 12 hex of sha256(canonical_key)
    title: str
    authors: list[Author] = []
    abstract: str | None = None
    year: int | None = None
    venue: str | None = None
    doi: str | None = None               # lowercase, no URL prefix
    arxiv_id: str | None = None          # no version suffix
    s2_paper_id: str | None = None
    url: str | None = None
    pdf_url: str | None = None           # open-access location
    citation_count: int | None = None
    provider: str                        # "semantic_scholar" | "upload" | "arxiv" ...
    retrieved_at: datetime
    merged_from: list[str] = []          # provider ids merged by dedup

class IngestResult(BaseModel):
    paper_id: str
    sha256: str
    path: str
    size_bytes: int
    page_count: int
    ok: bool
    error: str | None = None             # "NOT_PDF" | "TOO_LARGE" | "ENCRYPTED" | "CORRUPT"

class ParserInfo(BaseModel):
    name: str                            # "grobid" | "pymupdf"
    version: str | None = None
    status: Literal["ok","fallback","failed"]
    duration_ms: int
    errors: list[str] = []
    fallback_from: str | None = None

class Section(BaseModel):
    section_id: str                      # "s1", "s2"...
    heading: str | None                  # raw heading
    heading_norm: str | None             # "introduction"|"related_work"|"method"|"experiments"|"results"|"discussion"|"limitations"|"conclusion"|"future_work"|"other"
    page_start: int | None
    page_end: int | None
    paragraphs: list[Paragraph]

class Paragraph(BaseModel):
    para_id: str                         # f"{section_id}.p{n}"
    page: int | None
    text: str
    citation_markers: list[str] = []     # e.g. ["b12","b13"] linking to References.ref_id

class Reference(BaseModel):
    ref_id: str                          # "b0"...
    raw: str | None
    title: str | None
    authors: list[str] = []
    year: int | None
    venue: str | None
    doi: str | None

class ParsedPaper(BaseModel):
    paper_id: str
    metadata: PaperRecord                # title/authors/abstract from parse (provider="parsed")
    sections: list[Section]
    references: list[Reference]
    full_text: str                       # body only, no references
    parser: ParserInfo
    pdf_path: str | None

class Evidence(BaseModel):
    paper_id: str
    section_id: str | None
    heading_norm: str | None
    page: int | None
    para_id: str | None
    sentence: str

class ExtractedStatement(BaseModel):
    kind: Literal["contribution","methodology","limitation","future_work"]
    evidence: Evidence
    similarity_score: float              # cosine, NOT probability

class GapItem(BaseModel):
    category: Literal["Methodological Gap","Dataset Gap","Evaluation Gap","Application Gap","Future Scope Gap"]
    statement: str
    evidence: Evidence
    similarity_score: float
    recommendation: str                  # template text, flagged as template
    below_threshold: bool = False        # True if kept but weak

class GapAnalysis(BaseModel):
    paper_id: str
    contributions: list[ExtractedStatement]
    methodology: list[ExtractedStatement]
    limitations: list[ExtractedStatement]
    future_work: list[ExtractedStatement]
    identified_gaps: list[GapItem]
    engine_version: str
    embedding_model: str

class Summary(BaseModel):
    paper_id: str
    model: Literal["t5","bart","pegasus"]
    checkpoint: str
    strategy: Literal["truncate","chunk_hier"]
    text: str
    per_section: dict[str,str] = {}
    duration_ms: int

class PaperAnalysis(BaseModel):
    paper: PaperRecord
    parsed_status: ParserInfo
    gap_analysis: GapAnalysis | None
    summaries: list[Summary] = []
    errors: list[str] = []

class CrossPaperGap(BaseModel):
    gap_id: str
    category: str
    label: str                           # medoid sentence (extractive)
    supporting: list[Evidence]           # ≥1; ≥2 distinct papers => "recurring"
    n_papers: int
    mean_similarity: float
    status: Literal["potential"] = "potential"

class BatchResult(BaseModel):
    run_id: str
    papers: list[PaperAnalysis]
    comparison: dict | None
    cross_paper_gaps: list[CrossPaperGap]
    failures: dict[str,str]              # paper_id -> error
    config_snapshot: dict
```

## 2. Legacy-compatible output (frontend v0)

`/api/v0/analyze` MUST still return the sample-JSON shape from `Pavan/Connections with members.txt` (contributions, methodology, limitations, future_work as lists of strings; identified_gaps with category/statement/score/recommendation). A converter `to_legacy(GapAnalysis)` is required (task M2-061). Verify exact field names against the real file (INT-000).

## 3. REST API (FastAPI; OpenAPI auto-generated)

| Method + path | Body / query | Returns | Notes |
|---|---|---|---|
| `GET /health` | — | `{status, grobid: bool, models_loaded: [...]}` | |
| `POST /papers/upload` | multipart `files[]` | `list[IngestResult]` | validation per file |
| `POST /search` | `{query, limit<=50, year_min?}` | `{results: list[PaperRecord], errors: []}` | dedups |
| `POST /papers/fetch-pdf` | `{paper_id}` | `IngestResult` | only if `pdf_url`; respects licence flag |
| `POST /papers/{id}/parse` | `{parser?: "auto"|"grobid"|"pymupdf"}` | `ParsedPaper` | |
| `POST /papers/{id}/analyze` | `{summarizers?: ["bart"]}` | `PaperAnalysis` | |
| `POST /batch` | `{paper_ids[], options}` | `{run_id}` | background |
| `GET /batch/{run_id}` | — | status + `BatchResult` when done | |
| `GET /batch/{run_id}/export?format=md|json` | | file | PDF/DOCX [OPT] |
| `POST /api/v0/analyze` | multipart single PDF | legacy JSON | back-compat |

Errors: JSON `{error:{code,message,paper_id?}}` with HTTP 4xx/5xx; batch endpoints never fail whole on one paper.

## 4. Files and naming
- `data/pdfs/{paper_id}.pdf`; `data/cache/parsed/{paper_id}.{parser}.json`; `data/cache/s2/{sha1(query+params)}.json`.
- Results: `results/{task_id}/...` with `env.json` (package versions, git commit, seed).

## 5. Section normalisation map (used by both parsers)
`heading_norm` rules (case-insensitive, strip numbering): introduction|background → introduction; related work|literature → related_work; method*|approach|model|architecture|proposed → method; experiment*|setup|evaluation → experiments; result* → results; discussion|analysis → discussion; limitation* → limitations; conclusion* → conclusion; future work|outlook → future_work; abstract → abstract; else other. Implemented once in `parsing/headings.py`.


## 1b. Added 2026-12-18 (official M2 deliverable: related-paper links)

```python
class PaperLinks(BaseModel):
    paper_id: str
    s2_paper_id: str | None
    status: Literal["OK","UNRESOLVED","ERROR"]
    matched_by: Literal["doi","arxiv","title","none"] = "none"
    references: list[LinkedPaper] = []     # papers this paper cites
    citations: list[LinkedPaper] = []      # papers citing this paper
    n_parsed_refs: int = 0
    n_matched_refs: int = 0
    retrieved_at: datetime

class LinkedPaper(BaseModel):
    record: PaperRecord
    source: Literal["s2","parsed","both"]
    parsed_ref_id: str | None = None        # Reference.ref_id when matched
    is_influential: bool | None = None
    contexts: list[str] = []                # citation contexts if provided by S2
```
New endpoint: `GET /papers/{id}/links` → `PaperLinks`. Training/evaluation schemas for M3 (`RunSummary`) are in `docs/M3_PROTOCOL.md` once written (task M3-104): `{model, dataset, params_total, params_trainable, train_time_s, steps, effective_batch, gpu, peak_mem_gb, seed, protocol_hash, metrics{rouge1,rouge2,rougeL,bertscore_f1}}`.


## 1c. Future-readiness additions (2026-12-18) — see `docs/FUTURE_MODULE_ALIGNMENT.md`
All persisted models carry `schema_version: str = "1"`. Changes only by adding optional fields + CHANGELOG entry.

```python
# additions to existing models
class Paragraph(BaseModel):          # + fields
    coords: list[Box] = []           # TEI coords -> Box(page,x,y,w,h); empty for PyMuPDF fallback if unavailable
    char_start: int | None = None    # offset inside Section text (for evidence highlighting)
    char_end: int | None = None
    citation_contexts: list[CitationContext] = []   # marker + the containing sentence

class Box(BaseModel): page: int; x: float; y: float; w: float; h: float
class CitationContext(BaseModel): marker: str; ref_id: str | None; sentence: str

class PaperRecord(BaseModel):        # + field
    publication_date: date | None = None   # S2 publicationDate / arXiv date (needed for "later citing papers", M6.4)

class Chunk(BaseModel):              # M2-047 (shared by M3 section-wise, later M5/M6/M7)
    chunk_id: str                    # f"{paper_id}:{parser}:{seq}"
    paper_id: str
    parser: str
    section_id: str | None
    heading_norm: str | None
    page_start: int | None
    page_end: int | None
    seq: int
    text: str
    token_count: int                 # tokenizer name stored in `tokenizer`
    tokenizer: str
    para_ids: list[str]
    coords: list[Box] = []

class StageTiming(BaseModel):        # latency per paper (M9)
    paper_id: str; run_id: str
    stage: Literal["ingest","parse","links","chunk","summarize","other"]
    duration_ms: int; parser: str | None = None; model: str | None = None; hardware: str | None = None

class SummarizerEntry(BaseModel):    # config/summarizers.yaml entries (name -> artefact)
    name: str                        # e.g. "best", "best_tldr", "bart_arxiv_lora"
    family: Literal["bart","t5","pegasus","led","longt5","ollama"]
    base_checkpoint: str
    adapter_path: str | None
    dataset: str                     # dataset it was fine-tuned on or "zero-shot"
    run_summary_path: str | None
    generation: dict
    max_source_tokens: int

class RunSummary(BaseModel):         # M3-104 (written once per run)
    run_id: str; task_id: str; model: str; dataset: str
    params_total: int; params_trainable: int
    train_time_s: float | None; steps: int | None; effective_batch: int | None
    gpu: str | None; peak_mem_gb: float | None; seed: int
    protocol_hash: str; config_hash: str; git_commit: str
    artefacts: dict[str,str]         # adapter, preds_val, preds_test, logs
    metrics: dict[str,float]         # rouge1, rouge2, rougeL, bertscore_f1 ...
    status: Literal["IMPLEMENTED","TESTED","VALIDATED","PENDING-EXTERNAL","PROTOCOL-DEVIATION"]
```
Raw GROBID TEI is stored at `data/cache/tei/{paper_id}.tei.xml`; raw S2 JSON under `data/cache/s2/`. Prediction files: `results/<task>/preds_{split}.jsonl` with `{id, prediction, model, run_id}` (so M8 can add metrics without regenerating).
