"""Pydantic v2 data contracts (source: project-plan/docs/DATA_AND_API_CONTRACTS.md).

All persisted models carry ``schema_version`` (default "1"). Changes are additive
and recorded in ``CHANGELOG.md``.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1"
PaperId = Annotated[str, Field(pattern=r"^p_[0-9a-f]{12}$")]


def make_paper_id(canonical_key: str) -> str:
    """Deterministic internal paper id: ``p_`` + first 12 hex of sha256(canonical_key)."""
    return "p_" + hashlib.sha256(canonical_key.encode("utf-8")).hexdigest()[:12]


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class Author(_Model):
    name: str
    affiliation: str | None = None


class PaperRecord(_Model):
    paper_id: PaperId
    title: str
    authors: list[Author] = Field(default_factory=list)
    abstract: str | None = None
    year: int | None = None
    venue: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    s2_paper_id: str | None = None
    url: str | None = None
    pdf_url: str | None = None
    citation_count: int | None = None
    provider: str
    retrieved_at: datetime
    merged_from: list[str] = Field(default_factory=list)
    publication_date: date | None = None
    schema_version: str = SCHEMA_VERSION


class IngestResult(_Model):
    paper_id: PaperId
    sha256: str
    path: str
    size_bytes: int
    page_count: int
    ok: bool
    error: str | None = None
    schema_version: str = SCHEMA_VERSION


class ParserInfo(_Model):
    name: str
    version: str | None = None
    status: Literal["ok", "fallback", "failed"] = "ok"
    duration_ms: int = 0
    errors: list[str] = Field(default_factory=list)
    fallback_from: str | None = None


class Box(_Model):
    page: int
    x: float
    y: float
    w: float
    h: float


class CitationContext(_Model):
    marker: str
    ref_id: str | None = None
    sentence: str


class Paragraph(_Model):
    para_id: str
    page: int | None = None
    text: str
    citation_markers: list[str] = Field(default_factory=list)
    coords: list[Box] = Field(default_factory=list)
    char_start: int | None = None
    char_end: int | None = None
    citation_contexts: list[CitationContext] = Field(default_factory=list)


class Section(_Model):
    section_id: str
    heading: str | None = None
    heading_norm: str | None = None
    page_start: int | None = None
    page_end: int | None = None
    paragraphs: list[Paragraph] = Field(default_factory=list)


class Reference(_Model):
    ref_id: str
    raw: str | None = None
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    doi: str | None = None


class ParsedPaper(_Model):
    paper_id: PaperId
    metadata: PaperRecord
    sections: list[Section] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)
    full_text: str = ""
    parser: ParserInfo
    pdf_path: str | None = None
    schema_version: str = SCHEMA_VERSION


class Evidence(_Model):
    paper_id: PaperId
    section_id: str | None = None
    heading_norm: str | None = None
    page: int | None = None
    para_id: str | None = None
    sentence: str


class ExtractedStatement(_Model):
    kind: Literal["contribution", "methodology", "limitation", "future_work"]
    evidence: Evidence
    similarity_score: float


class GapItem(_Model):
    category: Literal[
        "Methodological Gap",
        "Dataset Gap",
        "Evaluation Gap",
        "Application Gap",
        "Future Scope Gap",
    ]
    statement: str
    evidence: Evidence
    similarity_score: float
    recommendation: str
    below_threshold: bool = False


class GapAnalysis(_Model):
    paper_id: PaperId
    contributions: list[ExtractedStatement] = Field(default_factory=list)
    methodology: list[ExtractedStatement] = Field(default_factory=list)
    limitations: list[ExtractedStatement] = Field(default_factory=list)
    future_work: list[ExtractedStatement] = Field(default_factory=list)
    identified_gaps: list[GapItem] = Field(default_factory=list)
    engine_version: str = "0.1"
    embedding_model: str = "all-MiniLM-L6-v2"
    schema_version: str = SCHEMA_VERSION


# Extended (additive, see CHANGELOG 2026-12-18) to cover M3 baselines:
# led/longt5/ollama and strategy "sectionwise".
SummaryModel = Literal["t5", "bart", "pegasus", "led", "longt5", "ollama"]
SummaryStrategy = Literal["truncate", "chunk_hier", "sectionwise"]


class Summary(_Model):
    paper_id: PaperId
    model: SummaryModel
    checkpoint: str
    strategy: SummaryStrategy
    text: str
    per_section: dict[str, str] = Field(default_factory=dict)
    duration_ms: int = 0
    schema_version: str = SCHEMA_VERSION


class PaperAnalysis(_Model):
    paper: PaperRecord
    parsed_status: ParserInfo
    gap_analysis: GapAnalysis | None = None
    summaries: list[Summary] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    schema_version: str = SCHEMA_VERSION


class CrossPaperGap(_Model):
    gap_id: str
    category: str
    label: str
    supporting: list[Evidence] = Field(default_factory=list)
    n_papers: int
    mean_similarity: float
    status: Literal["potential"] = "potential"


class BatchResult(_Model):
    run_id: str
    papers: list[PaperAnalysis] = Field(default_factory=list)
    comparison: dict | None = None
    cross_paper_gaps: list[CrossPaperGap] = Field(default_factory=list)
    failures: dict[str, str] = Field(default_factory=dict)
    config_snapshot: dict = Field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION


class LinkedPaper(_Model):
    record: PaperRecord
    source: Literal["s2", "parsed", "both"]
    parsed_ref_id: str | None = None
    is_influential: bool | None = None
    contexts: list[str] = Field(default_factory=list)


class PaperLinks(_Model):
    paper_id: PaperId
    s2_paper_id: str | None = None
    status: Literal["OK", "UNRESOLVED", "ERROR"]
    matched_by: Literal["doi", "arxiv", "title", "none"] = "none"
    references: list[LinkedPaper] = Field(default_factory=list)
    citations: list[LinkedPaper] = Field(default_factory=list)
    n_parsed_refs: int = 0
    n_matched_refs: int = 0
    retrieved_at: datetime
    truncated: bool = False
    errors: list[str] = Field(default_factory=list)
    schema_version: str = SCHEMA_VERSION


class Chunk(_Model):
    chunk_id: str
    paper_id: PaperId
    parser: str
    section_id: str | None = None
    heading_norm: str | None = None
    page_start: int | None = None
    page_end: int | None = None
    seq: int
    text: str
    token_count: int
    tokenizer: str
    para_ids: list[str] = Field(default_factory=list)
    coords: list[Box] = Field(default_factory=list)
    schema_version: str = SCHEMA_VERSION


class StageTiming(_Model):
    paper_id: str
    run_id: str
    stage: Literal["ingest", "parse", "links", "chunk", "summarize", "other"]
    duration_ms: int
    parser: str | None = None
    model: str | None = None
    hardware: str | None = None


class SummarizerEntry(_Model):
    name: str
    family: Literal["bart", "t5", "pegasus", "led", "longt5", "ollama"]
    base_checkpoint: str
    adapter_path: str | None = None
    dataset: str
    run_summary_path: str | None = None
    generation: dict = Field(default_factory=dict)
    max_source_tokens: int = 1024


class RunSummary(_Model):
    run_id: str
    task_id: str
    model: str
    dataset: str
    params_total: int
    params_trainable: int
    train_time_s: float | None = None
    steps: int | None = None
    effective_batch: int | None = None
    gpu: str | None = None
    peak_mem_gb: float | None = None
    seed: int = 42
    protocol_hash: str
    config_hash: str = ""
    git_commit: str = ""
    artefacts: dict[str, str] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    status: Literal["IMPLEMENTED", "TESTED", "VALIDATED", "PENDING-EXTERNAL", "PROTOCOL-DEVIATION"] = "IMPLEMENTED"
    schema_version: str = SCHEMA_VERSION


class MergeEvent(_Model):
    kept_id: str
    merged_ids: list[str] = Field(default_factory=list)
    reason: str


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp used for provenance fields."""
    return datetime.now(timezone.utc)


def json_schema_models() -> dict[str, type[BaseModel]]:
    """Return public model classes for JSON-schema export."""
    names = [
        "Author", "PaperRecord", "IngestResult", "ParserInfo", "Box", "CitationContext",
        "Paragraph", "Section", "Reference", "ParsedPaper", "Evidence", "ExtractedStatement",
        "GapItem", "GapAnalysis", "Summary", "PaperAnalysis", "CrossPaperGap", "BatchResult",
        "LinkedPaper", "PaperLinks", "Chunk", "StageTiming", "SummarizerEntry", "RunSummary",
        "MergeEvent",
    ]
    return {n: globals()[n] for n in names}


def export_json_schemas(out_dir: str) -> list[str]:
    """Write one JSON Schema file per model into ``out_dir``; return written paths."""
    import json
    from pathlib import Path

    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for name, model in json_schema_models().items():
        target = p / f"{name}.json"
        target.write_text(json.dumps(model.model_json_schema(), indent=2), encoding="utf-8")
        written.append(str(target))
    return written


def to_jsonable(obj: Any) -> Any:
    """Convert Pydantic models / datetimes / dates to plain JSON-compatible structures."""
    if isinstance(obj, BaseModel):
        return obj.model_dump(mode="json")
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    return obj
