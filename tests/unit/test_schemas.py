"""Contract tests for src/csmc07/schemas.py (M2-001)."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from csmc07.schemas import (
    Author,
    BatchResult,
    Box,
    Chunk,
    CitationContext,
    CrossPaperGap,
    Evidence,
    ExtractedStatement,
    GapAnalysis,
    GapItem,
    IngestResult,
    LinkedPaper,
    MergeEvent,
    PaperAnalysis,
    PaperLinks,
    PaperRecord,
    Paragraph,
    ParsedPaper,
    ParserInfo,
    Reference,
    RunSummary,
    Section,
    StageTiming,
    SummarizerEntry,
    Summary,
    make_paper_id,
)

PID = make_paper_id("doi:10.1234/example")
NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


def record() -> PaperRecord:
    return PaperRecord(
        paper_id=PID,
        title="A Paper",
        authors=[Author(name="A. Author", affiliation="Uni")],
        abstract="Abstract text.",
        year=2024,
        doi="10.1234/example",
        arxiv_id="2401.00001",
        s2_paper_id="abc123",
        provider="semantic_scholar",
        retrieved_at=NOW,
        publication_date=date(2024, 1, 2),
    )


@pytest.mark.parametrize("bad", ["123", "p_123", "p_ZZZZZZZZZZZZ", "p_12345678901", "p_1234567890123"])
def test_paper_id_format_rejected(bad: str):
    with pytest.raises(ValidationError):
        PaperRecord(paper_id=bad, title="x", provider="upload", retrieved_at=NOW)


def test_make_paper_id_deterministic():
    assert PID == make_paper_id("doi:10.1234/example")
    assert PID.startswith("p_") and len(PID) == 14


def test_roundtrip_factory_models():
    models = [
        record(),
        IngestResult(paper_id=PID, sha256="ab" * 32, path="data/pdfs/x.pdf", size_bytes=10, page_count=1, ok=True),
        ParserInfo(name="pymupdf", version="1.0", status="ok", duration_ms=5),
        Box(page=1, x=1, y=2, w=3, h=4),
        CitationContext(marker="b0", ref_id="b0", sentence="As shown [1]."),
        Paragraph(
            para_id="s1.p0", page=1, text="Hello", citation_markers=["b0"],
            coords=[Box(page=1, x=1, y=2, w=3, h=4)], char_start=0, char_end=5,
            citation_contexts=[CitationContext(marker="b0", ref_id="b0", sentence="Hello [1].")],
        ),
        Section(section_id="s1", heading="1 Introduction", heading_norm="introduction", page_start=1,
                page_end=1, paragraphs=[Paragraph(para_id="s1.p0", page=1, text="Hello")]),
        Reference(ref_id="b0", raw="[1] A. Author. 2024.", title="A Paper", authors=["A. Author"], year=2024),
        Evidence(paper_id=PID, section_id="s1", heading_norm="introduction", page=1, para_id="s1.p0",
                 sentence="A limitation is X."),
        ExtractedStatement(kind="limitation", evidence=Evidence(paper_id=PID, sentence="X."), similarity_score=0.5),
        GapItem(category="Dataset Gap", statement="X.", evidence=Evidence(paper_id=PID, sentence="X."),
                similarity_score=0.4, recommendation="template", below_threshold=False),
        GapAnalysis(paper_id=PID, engine_version="0.1", embedding_model="all-MiniLM-L6-v2"),
        Summary(paper_id=PID, model="bart", checkpoint="facebook/bart-base", strategy="sectionwise", text="t",
                per_section={"s1": "t"}, duration_ms=12),
        PaperAnalysis(paper=record(), parsed_status=ParserInfo(name="pymupdf")),
        CrossPaperGap(gap_id="g1", category="Dataset Gap", label="X.", supporting=[Evidence(paper_id=PID, sentence="X.")],
                      n_papers=1, mean_similarity=0.5),
        BatchResult(run_id="r1", papers=[], failures={}, config_snapshot={"seed": 42}),
    ]
    for m in models:
        again = type(m).model_validate_json(m.model_dump_json())
        assert again == m


def test_parsed_paper_and_links_roundtrip():
    parsed = ParsedPaper(
        paper_id=PID, metadata=record(),
        sections=[Section(section_id="s1", heading="Introduction", heading_norm="introduction",
                          paragraphs=[Paragraph(para_id="s1.p0", page=1, text="Body")])],
        references=[Reference(ref_id="b0", title="Ref")], full_text="Body",
        parser=ParserInfo(name="grobid", version="0.8.1", status="ok"), pdf_path="data/pdfs/x.pdf",
    )
    assert ParsedPaper.model_validate_json(parsed.model_dump_json()) == parsed
    link = LinkedPaper(record=record(), source="both", parsed_ref_id="b0", is_influential=True, contexts=["ctx"])
    links = PaperLinks(paper_id=PID, s2_paper_id="abc", status="OK", matched_by="doi", references=[link],
                       citations=[link], n_parsed_refs=1, n_matched_refs=1, retrieved_at=NOW, truncated=False)
    assert PaperLinks.model_validate_json(links.model_dump_json()) == links


def test_chunk_timing_registry_run_summary():
    chunk = Chunk(chunk_id=f"{PID}:grobid:0", paper_id=PID, parser="grobid", section_id="s1",
                  heading_norm="method", page_start=1, page_end=2, seq=0, text="abc", token_count=1,
                  tokenizer="t5-base", para_ids=["s1.p0"], coords=[Box(page=1, x=0, y=0, w=1, h=1)])
    assert Chunk.model_validate_json(chunk.model_dump_json()) == chunk
    timing = StageTiming(paper_id=PID, run_id="r1", stage="parse", duration_ms=10, parser="grobid")
    assert StageTiming.model_validate_json(timing.model_dump_json()) == timing
    entry = SummarizerEntry(name="best", family="bart", base_checkpoint="facebook/bart-base",
                            adapter_path="models/bart/arxiv/adapter", dataset="arxiv", generation={"num_beams": 4},
                            max_source_tokens=1024)
    assert SummarizerEntry.model_validate_json(entry.model_dump_json()) == entry
    rs = RunSummary(run_id="run1", task_id="M3-105", model="bart", dataset="arxiv", params_total=10,
                    params_trainable=5, train_time_s=1.5, steps=10, effective_batch=16, seed=42,
                    protocol_hash="abc", metrics={"rouge1": 0.1}, status="TESTED")
    assert RunSummary.model_validate_json(rs.model_dump_json()) == rs
    me = MergeEvent(kept_id=PID, merged_ids=[make_paper_id("s2:xyz")], reason="doi")
    assert MergeEvent.model_validate_json(me.model_dump_json()) == me


def test_enums_enforced():
    with pytest.raises(ValidationError):
        GapItem(category="Other Gap", statement="x", evidence=Evidence(paper_id=PID, sentence="x"),
                similarity_score=0.1, recommendation="r")
    with pytest.raises(ValidationError):
        Summary(paper_id=PID, model="gpt4", checkpoint="x", strategy="truncate", text="t")
    with pytest.raises(ValidationError):
        Summary(paper_id=PID, model="t5", checkpoint="x", strategy="magic", text="t")
    with pytest.raises(ValidationError):
        ExtractedStatement(kind="conclusion", evidence=Evidence(paper_id=PID, sentence="x"), similarity_score=0.2)
    with pytest.raises(ValidationError):
        ParserInfo(name="pymupdf", status="unknown")
    with pytest.raises(ValidationError):
        StageTiming(paper_id=PID, run_id="r", stage="bad", duration_ms=1)
    with pytest.raises(ValidationError):
        RunSummary(run_id="r", task_id="M3", model="bart", dataset="arxiv", params_total=1, params_trainable=1,
                   protocol_hash="h", status="DONE")


def test_schema_version_defaults_and_summary_extensions():
    assert record().schema_version == "1"
    s = Summary(paper_id=PID, model="led", checkpoint="allenai/led-base-16384", strategy="sectionwise", text="x")
    assert s.model == "led" and s.strategy == "sectionwise"
    assert Summary(paper_id=PID, model="ollama", checkpoint="llama3.2:3b", strategy="truncate", text="x").model == "ollama"
