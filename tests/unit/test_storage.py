"""Tests for the M2 storage layer (M2-050)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from csmc07.config import Settings
from csmc07.schemas import (
    Author,
    BatchResult,
    Box,
    Chunk,
    CitationContext,
    GapAnalysis,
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
    Section,
    StageTiming,
    make_paper_id,
    utcnow,
)
from csmc07.storage import Repo, StorageError
from csmc07.storage.models import ParsedPaperRow


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        paths={
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "cache": str(tmp_path / "data" / "cache"),
            "parsed_cache": str(tmp_path / "data" / "cache" / "parsed"),
            "tei_cache": str(tmp_path / "data" / "cache" / "tei"),
            "s2_cache": str(tmp_path / "data" / "cache" / "s2"),
            "db": str(tmp_path / "data" / "csmc07.sqlite"),
        }
    )


@pytest.fixture()
def repo(tmp_path: Path):
    r = Repo(_settings(tmp_path), database_url="sqlite://")
    yield r
    r.close()


def _pid(key: str = "doi:10.1000/example") -> str:
    return make_paper_id(key)


def _record(paper_id: str | None = None, title: str = "A Paper") -> PaperRecord:
    return PaperRecord(
        paper_id=paper_id or _pid(),
        title=title,
        authors=[Author(name="Ada Lovelace", affiliation="Uni")],
        abstract="Abstract.",
        year=2024,
        venue="Venue",
        doi="10.1000/example",
        arxiv_id="2401.00001",
        provider="semantic_scholar",
        retrieved_at=utcnow(),
        merged_from=["s2:abc"],
    )


def _parsed(paper_id: str | None = None) -> ParsedPaper:
    pid = paper_id or _pid()
    record = _record(pid)
    return ParsedPaper(
        paper_id=pid,
        metadata=record,
        sections=[
            Section(
                section_id="s001",
                heading="1 Introduction",
                heading_norm="introduction",
                page_start=1,
                page_end=2,
                paragraphs=[
                    Paragraph(
                        para_id="p001",
                        text="First paragraph with a claim [1].",
                        page=1,
                        coords=[Box(page=1, x=10.5, y=20.0, w=100.0, h=12.0)],
                        citation_contexts=[
                            CitationContext(marker="[1]", ref_id="b1", sentence="First paragraph with a claim [1].")
                        ],
                    ),
                    Paragraph(para_id="p002", text="Second paragraph.", page=2),
                ],
            )
        ],
        references=[
            Reference(
                ref_id="b1",
                raw="[1] A. Author. Title. 2020.",
                title="Title",
                authors=["A. Author"],
                year=2020,
                venue="Venue",
                doi="10.1000/ref",
            )
        ],
        full_text="First paragraph with a claim [1]. Second paragraph.",
        parser=ParserInfo(name="pymupdf", version="1.24", status="ok"),
        pdf_path="data/pdfs/example.pdf",
    )


def _chunk(pid: str | None = None, seq: int = 0) -> Chunk:
    pid = pid or _pid()
    return Chunk(
        chunk_id=f"{pid}:pymupdf:{seq}",
        paper_id=pid,
        parser="pymupdf",
        section_id="s001",
        heading_norm="introduction",
        page_start=1,
        page_end=1,
        seq=seq,
        text=f"Chunk text {seq}",
        token_count=3,
        tokenizer="sentence-transformers/all-MiniLM-L6-v2",
        para_ids=["p001"],
        coords=[Box(page=1, x=10.5, y=20.0, w=100.0, h=12.0)],
    )


def test_schema_tables_created(repo: Repo):
    tables = set(repo.schema_tables())
    assert {
        "papers",
        "pdf_files",
        "parsed_papers",
        "analyses",
        "runs",
        "merge_events",
        "paper_links",
        "chunks",
        "embeddings",
        "chunk_embeddings",
        "stage_timings",
    } <= tables
    assert repo.table_counts()["papers"] == 0


def test_paper_upsert_idempotency_and_roundtrip(repo: Repo):
    rec = _record()
    repo.upsert_paper(rec)
    first = repo.get_paper(rec.paper_id)
    assert first == rec
    updated = rec.model_copy(update={"title": "Updated Title", "citation_count": 42})
    repo.upsert_paper(updated)
    repo.upsert_paper(updated)
    assert repo.get_paper(rec.paper_id) == updated
    assert repo.table_counts()["papers"] == 1
    assert [r.paper_id for r in repo.list_papers()] == [rec.paper_id]
    assert repo.get_paper("p_ffffffffffff") is None
    with pytest.raises(TypeError):
        repo.upsert_paper({"paper_id": rec.paper_id})  # type: ignore[arg-type]


def test_pdf_roundtrip_upsert(repo: Repo):
    pid = _pid()
    result = IngestResult(
        paper_id=pid,
        sha256="a" * 64,
        path="data/pdfs/example.pdf",
        size_bytes=1234,
        page_count=3,
        ok=True,
        error=None,
    )
    repo.save_pdf(result)
    stored = repo.get_pdf(pid)
    assert stored == {
        "paper_id": pid,
        "sha256": result.sha256,
        "path": result.path,
        "size_bytes": result.size_bytes,
        "page_count": result.page_count,
        "ok": True,
        "error": None,
    }
    repo.save_pdf(result)
    assert repo.table_counts()["pdf_files"] == 1
    changed = result.model_copy(update={"page_count": 5})
    repo.save_pdf(changed)
    assert repo.get_pdf(pid)["page_count"] == 5
    failed = IngestResult(
        paper_id=_pid("doi:10.1000/bad"),
        sha256="",
        path="",
        size_bytes=0,
        page_count=0,
        ok=False,
        error="NOT_FOUND",
    )
    repo.save_pdf(failed)
    assert repo.get_pdf(failed.paper_id) is None


def test_parsed_paper_roundtrip_and_parser_selection(repo: Repo):
    parsed = _parsed()
    assert repo.save_parsed(parsed, pdf_sha256="b" * 64) == parsed
    loaded = repo.get_parsed(parsed.paper_id)
    assert loaded == parsed
    assert loaded.sections[0].paragraphs[0].coords[0].x == 10.5
    # same parser updates in place; different parser creates a second row
    repo.save_parsed(parsed)
    other = parsed.model_copy(
        update={"parser": ParserInfo(name="grobid", version="0.8.1", status="ok")}
    )
    repo.save_parsed(other)
    assert repo.table_counts()["parsed_papers"] == 2
    assert repo.get_parsed(parsed.paper_id, "grobid") == other
    assert repo.get_parsed(parsed.paper_id, "pymupdf") == parsed
    assert repo.get_parsed(parsed.paper_id, "missing") is None
    assert {p.parser.name for p in repo.list_parsed(parsed.paper_id)} == {"grobid", "pymupdf"}
    with pytest.raises(TypeError):
        repo.save_parsed({"paper_id": parsed.paper_id})  # type: ignore[arg-type]


def test_corrupt_persisted_parsed_raises_storage_error(repo: Repo):
    parsed = _parsed()
    repo.save_parsed(parsed)
    with repo.session() as session:
        row = session.query(ParsedPaperRow).filter_by(paper_id=parsed.paper_id).one()
        row.parsed_json = {"paper_id": "broken"}
    with pytest.raises(StorageError):
        repo.get_parsed(parsed.paper_id)


def test_analysis_roundtrip_and_history(repo: Repo):
    pid = _pid()
    rec = _record(pid)
    gap = GapAnalysis(
        paper_id=pid,
        engine_version="0.1",
        embedding_model="all-MiniLM-L6-v2",
    )
    analysis = PaperAnalysis(
        paper=rec,
        parsed_status=ParserInfo(name="pymupdf", status="ok"),
        gap_analysis=gap,
        summaries=[],
        errors=["note"],
    )
    repo.save_analysis(analysis)
    repo.save_analysis(analysis.model_copy(update={"errors": ["second"]}))
    history = repo.get_analyses(pid)
    assert len(history) == 2
    assert history[0].errors == ["second"]
    assert history[1] == analysis
    assert repo.get_analyses(pid, limit=1)[0].errors == ["second"]
    with pytest.raises(TypeError):
        repo.save_analysis({"paper": rec})  # type: ignore[arg-type]


def test_runs_lifecycle_and_result_json(repo: Repo):
    repo.create_run("run-1", {"seed": 42})
    run = repo.get_run("run-1")
    assert run is not None and run["status"] == "queued"
    repo.mark_run_started("run-1")
    assert repo.get_run("run-1")["status"] == "running"
    batch = BatchResult(
        run_id="run-1",
        papers=[],
        comparison=None,
        cross_paper_gaps=[],
        failures={"p_x": "ERR"},
        config_snapshot={"seed": 42},
    )
    repo.finish_run("run-1", batch, status="completed")
    done = repo.get_run("run-1")
    assert done is not None
    assert done["status"] == "completed"
    assert done["result"]["run_id"] == "run-1"
    assert done["result"]["failures"] == {"p_x": "ERR"}
    assert done["finished_at"] is not None

    repo.create_run("run-2")
    repo.fail_run("run-2", "boom")
    failed = repo.get_run("run-2")
    assert failed is not None and failed["status"] == "failed" and failed["error"] == "boom"
    assert repo.get_run("missing") is None
    with pytest.raises(StorageError):
        repo.mark_run_started("missing")
    with pytest.raises(StorageError):
        repo.finish_run("missing", {})
    with pytest.raises(TypeError):
        repo.finish_run("run-2", 123)  # type: ignore[arg-type]


def test_merge_events_and_links_roundtrip(repo: Repo):
    pid = _pid()
    events = [MergeEvent(kept_id=pid, merged_ids=["p_aaaaaaaaaaaa"], reason="strong:doi")]
    assert repo.save_merge_events(events, run_id=None) == 1
    assert repo.table_counts()["merge_events"] == 1

    other = _record(_pid("doi:10.1000/ref"), "Reference Paper")
    links = PaperLinks(
        paper_id=pid,
        s2_paper_id="s2-1",
        status="OK",
        matched_by="doi",
        references=[LinkedPaper(record=other, source="both", parsed_ref_id="b1")],
        citations=[],
        n_parsed_refs=1,
        n_matched_refs=1,
        retrieved_at=utcnow(),
        truncated=True,
        errors=["partial"],
    )
    repo.save_links(links)
    loaded = repo.get_links(pid)
    assert loaded == links
    repo.save_links(links.model_copy(update={"status": "ERROR"}))
    assert repo.get_links(pid).status == "ERROR"
    assert repo.get_links(_pid("doi:10.1000/none")) is None
    with pytest.raises(TypeError):
        repo.save_links({"paper_id": pid})  # type: ignore[arg-type]


def test_chunks_roundtrip_replace_and_order(repo: Repo):
    pid = _pid()
    chunks = [_chunk(pid, 1), _chunk(pid, 0)]
    repo.save_chunks(chunks)
    loaded = repo.get_chunks(pid)
    assert loaded == [_chunk(pid, 0), _chunk(pid, 1)]
    assert repo.get_chunks(pid, parser="pymupdf") == loaded
    # replace removes stale chunks (and dependent embeddings) idempotently
    vector = np.array([[0.1, 0.2]], dtype=np.float32)
    repo.save_chunk_embeddings([loaded[0]], vector, "m")
    new_chunks = [_chunk(pid, 0).model_copy(update={"text": "Replacement"})]
    repo.save_chunks(new_chunks)
    after = repo.get_chunks(pid)
    assert after == new_chunks
    assert repo.table_counts()["chunks"] == 1
    assert repo.table_counts()["chunk_embeddings"] == 0
    # delete_chunks removes only the requested parser/paper
    assert repo.delete_chunks(pid) == 1
    assert repo.get_chunks(pid) == []
    assert repo.save_chunks([]) == []
    with pytest.raises(StorageError):
        repo.save_chunk_embeddings(new_chunks, np.array([[1.0]], dtype=np.float32), "m")


def test_embedding_cache_roundtrip_and_model_isolation(repo: Repo):
    assert repo.get_embeddings([], "m") == {}
    assert repo.get_embedding("absent", "m") is None
    texts = ["alpha", "beta"]
    matrix = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
    assert repo.put_embeddings(texts, matrix, "m1") == 2
    cached = repo.get_embeddings(texts, "m1")
    assert len(cached) == 2
    assert np.allclose(repo.get_embedding("alpha", "m1"), matrix[0])
    assert repo.get_embeddings(texts, "m2") == {}
    # upsert overwrites the vector for the same (text, model)
    repo.put_embeddings(["alpha"], np.array([[9.0, 9.0]], dtype=np.float32), "m1")
    assert np.allclose(repo.get_embedding("alpha", "m1"), np.array([9.0, 9.0], dtype=np.float32))
    assert repo.table_counts()["embeddings"] == 2
    with pytest.raises(ValueError):
        repo.put_embeddings(["a"], np.array([1.0]), "m1")
    with pytest.raises(ValueError):
        repo.put_embeddings(["a", "b"], np.array([[1.0, 2.0]], dtype=np.float32), "m1")


def test_chunk_embeddings_persist_and_require_chunk(repo: Repo):
    pid = _pid()
    chunk = _chunk(pid)
    with pytest.raises(StorageError):
        repo.save_chunk_embeddings([chunk], np.array([[1.0, 2.0]], dtype=np.float32), "m")
    repo.save_chunks([chunk])
    vector = np.array([[0.5, 0.25]], dtype=np.float32)
    assert repo.save_chunk_embeddings([chunk], vector, "m") == 1
    stored = repo.get_chunk_embeddings(pid, "m")
    assert len(stored) == 1 and stored[0][0] == chunk.chunk_id
    assert np.allclose(stored[0][1], vector[0])
    assert repo.get_chunk_embeddings(pid, "other-model") == []


def test_stage_timings_persist_and_create_missing_run(repo: Repo):
    pid = _pid()
    timing = StageTiming(
        paper_id=pid,
        run_id="auto-run",
        stage="parse",
        duration_ms=123,
        parser="pymupdf",
        hardware="Test",
    )
    repo.save_timing(timing)
    assert repo.get_timings(run_id="auto-run") == [timing]
    assert repo.get_timings(paper_id=pid) == [timing]
    assert repo.get_run("auto-run")["status"] == "running"
    other = StageTiming(paper_id=_pid("doi:10.1000/two"), run_id="auto-run", stage="chunk", duration_ms=4)
    repo.save_timing(other)
    assert len(repo.get_timings(run_id="auto-run")) == 2
    assert repo.get_timings(run_id="auto-run", paper_id=pid) == [timing]
    with pytest.raises(TypeError):
        repo.save_timing({"paper_id": pid})  # type: ignore[arg-type]
