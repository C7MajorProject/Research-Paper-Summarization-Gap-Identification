"""Tests for the M2 batch pipeline (M2-062)."""
from __future__ import annotations

import importlib.util
import json
import threading
import time
from pathlib import Path

import fitz
import numpy as np
import pytest

from csmc07.config import Settings
from csmc07.ingestion.store import link_pdf
from csmc07.ingestion.validate import ingest_pdf
from csmc07.pipeline import (
    BatchOptions,
    PaperInput,
    PipelineConfigError,
    batch_result_to_json,
    merge_parsed_metadata,
    run_batch,
)
from csmc07.retrieval.base import LinkBatch, ProviderError
from csmc07.retrieval.semantic_scholar_graph import Resolution
from csmc07.schemas import (
    Author,
    Evidence,
    GapAnalysis,
    GapItem,
    LinkedPaper,
    PaperRecord,
    ParserInfo,
    Summary,
    make_paper_id,
    utcnow,
)
from csmc07.storage import Repo

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"


def _gen_module():
    spec = importlib.util.spec_from_file_location("make_test_pdfs", GEN)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def pdfs(tmp_path_factory):
    out = tmp_path_factory.mktemp("pdfs")
    mod = _gen_module()
    mod.make_synthetic(out)
    mod.make_blank(out)
    corrupt = out / "corrupt.pdf"
    corrupt.write_bytes(b"%PDF-1.4 broken bytes")
    missing = out / "missing.pdf"
    return {"dir": out, "synthetic": out / "synthetic_paper.pdf", "blank": out / "no_text.pdf",
            "corrupt": corrupt, "missing": missing}


def _settings(tmp_path: Path, **overrides) -> Settings:
    base = {
        "paths": {
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "cache": str(tmp_path / "data" / "cache"),
            "parsed_cache": str(tmp_path / "data" / "cache" / "parsed"),
            "tei_cache": str(tmp_path / "data" / "cache" / "tei"),
            "s2_cache": str(tmp_path / "data" / "cache" / "s2"),
            "db": str(tmp_path / "data" / "csmc07.sqlite"),
        }
    }
    base.update(overrides)
    return Settings(**base)


def _repo(tmp_path: Path) -> Repo:
    return Repo(_settings(tmp_path), database_url="sqlite://")


def _store_local_paper(
    repo: Repo,
    settings: Settings,
    pdf_path: Path,
    key: str,
    title: str,
) -> PaperRecord:
    """Persist a metadata record with a local PDF under its metadata paper_id."""
    pid = make_paper_id(key)
    rec = PaperRecord(
        paper_id=pid,
        title=title,
        authors=[Author(name="A. Author")],
        year=2024,
        doi=key.removeprefix("doi:") if key.startswith("doi:") else None,
        provider="semantic_scholar",
        retrieved_at=utcnow(),
        pdf_url="https://example.test/paper.pdf",
    )
    repo.upsert_paper(rec)
    data = pdf_path.read_bytes()
    ingested = ingest_pdf(data, filename="paper.pdf", settings=settings)
    assert ingested.ok
    linked = link_pdf(pid, ingested, settings)
    assert linked.ok
    repo.save_pdf(linked)
    return rec


class FakeEmbedder:
    name = "fake-embedder"

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def encode(self, texts):
        batch = list(texts)
        self.calls.append(batch)
        return np.asarray([[float(len(t)), float(len(t) % 7), 1.0] for t in batch], dtype=np.float32)


class FakeGraph:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.record = PaperRecord(
            paper_id=make_paper_id("doi:10.1000/ref"),
            title="A Study of Transformers",
            authors=[Author(name="A. Author")],
            year=2017,
            doi="10.1000/ref",
            provider="semantic_scholar",
            retrieved_at=utcnow(),
        )

    def resolve(self, parsed):
        return Resolution(
            s2_paper_id="s2-1",
            matched_by="title",
            record=self.record,
        )

    def get_references(self, s2_paper_id, *, limit=100, max_links=500):
        if self.fail:
            raise ProviderError("rate limited", provider="semantic_scholar", status_code=429)
        return LinkBatch(
            items=[LinkedPaper(record=self.record, source="s2")],
            total=1,
            truncated=False,
        )

    def get_citations(self, s2_paper_id, *, limit=100, max_links=500):
        if self.fail:
            raise ProviderError("rate limited", provider="semantic_scholar", status_code=429)
        return LinkBatch(items=[], total=0, truncated=False)


def test_batch_five_inputs_isolation_ordering_and_persistence(tmp_path: Path, pdfs):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)
    rec_a = _store_local_paper(repo, s, pdfs["synthetic"], "doi:10.1000/a", "Stored A")
    rec_b = _store_local_paper(repo, s, pdfs["synthetic"], "doi:10.1000/b", "Stored B")
    no_oa = PaperRecord(
        paper_id=make_paper_id("doi:10.1000/no-oa"),
        title="No OA Paper",
        provider="semantic_scholar",
        retrieved_at=utcnow(),
    )
    repo.upsert_paper(no_oa)
    fetch_calls: list[str] = []

    def fake_fetch(record, settings):
        fetch_calls.append(record.paper_id)
        return ingest_pdf(b"not a pdf", filename="x.pdf", settings=settings).model_copy(
            update={"paper_id": record.paper_id, "error": "NO_OA_PDF"}
        )

    progress: list[tuple[int, int, str, str]] = []
    inputs = [
        PaperInput(paper_id=rec_a.paper_id),
        PaperInput(pdf_path=str(pdfs["corrupt"])),
        PaperInput(paper_id=rec_b.paper_id),
        PaperInput(paper_id=no_oa.paper_id),
        PaperInput(pdf_path=str(pdfs["synthetic"])),
    ]
    result = run_batch(
        inputs,
        BatchOptions(prefer_parser="pymupdf", force_parse=True),
        settings=s,
        repo=repo,
        fetch_pdf_fn=fake_fetch,
        progress=lambda *args: progress.append(args),
        run_id="batch-1",
    )
    assert result.run_id == "batch-1"
    assert len(result.papers) == 3
    # deterministic success ordering follows input order
    assert [p.paper.paper_id for p in result.papers[:2]] == [
        rec_a.paper_id,
        rec_b.paper_id,
    ]
    assert result.papers[2].paper.paper_id not in {rec_a.paper_id, rec_b.paper_id}
    assert result.papers[2].paper.provider == "parsed"
    assert result.papers[0].paper.provider == "parsed"
    assert result.papers[0].paper.doi == "10.1000/a"  # existing metadata preserved
    assert len(result.failures) == 2
    corrupt_pid = "p_" + __import__("hashlib").sha256(pdfs["corrupt"].read_bytes()).hexdigest()[:12]
    assert result.failures[corrupt_pid] in {"CORRUPT", "NOT_PDF"}
    assert result.failures[no_oa.paper_id] == "NO_OA_PDF"
    assert fetch_calls == [no_oa.paper_id]
    assert result.comparison is None and result.cross_paper_gaps == []
    assert [p[0] for p in progress] == [1, 2, 3, 4, 5]
    assert all(p[1] == 5 for p in progress)
    assert [p[3] for p in progress] == ["ok", "failed", "ok", "failed", "ok"]

    # all stages are persisted in the run and timings/analyses/chunks/parsed rows exist
    run = repo.get_run("batch-1")
    assert run["status"] == "completed"
    assert run["result"]["run_id"] == "batch-1"
    assert len(run["result"]["papers"]) == 3
    assert repo.table_counts()["runs"] == 1
    assert repo.table_counts()["parsed_papers"] == 3  # 3 successes; 2 failures happen at ingest
    # timings cover ingest (all 5) + parse/chunk (3 successes)
    timings = repo.get_timings(run_id="batch-1")
    assert len(timings) == 11
    counts: dict[str, int] = {}
    for t in timings:
        counts[t.stage] = counts.get(t.stage, 0) + 1
    assert counts == {"ingest": 5, "parse": 3, "chunk": 3}
    for p in result.papers:
        pid = p.paper.paper_id
        chunks = repo.get_chunks(pid)
        assert chunks and all(c.paper_id == pid for c in chunks)
        assert repo.get_parsed(pid) is not None
        assert len(repo.get_analyses(pid)) == 1


def test_parser_failure_blank_pdf_is_isolated(tmp_path: Path, pdfs):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)
    result = run_batch(
        [
            PaperInput(pdf_path=str(pdfs["blank"])),
            PaperInput(pdf_path=str(pdfs["synthetic"])),
        ],
        BatchOptions(prefer_parser="pymupdf", force_parse=True),
        settings=s,
        repo=repo,
    )
    assert len(result.papers) == 1
    assert len(result.failures) == 1
    error = next(iter(result.failures.values()))
    assert "NO_TEXT_LAYER" in error
    assert repo.table_counts()["analyses"] == 1
    assert repo.get_run(result.run_id)["status"] == "completed"


def test_missing_path_and_duplicate_missing_keys_do_not_collide(tmp_path: Path, pdfs):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)
    result = run_batch(
        [
            PaperInput(pdf_path=str(pdfs["missing"])),
            PaperInput(pdf_path=str(pdfs["dir"] / "also-missing.pdf")),
            PaperInput(pdf_path=str(pdfs["synthetic"])),
        ],
        BatchOptions(prefer_parser="pymupdf", force_parse=True),
        settings=s,
        repo=repo,
    )
    assert len(result.papers) == 1
    assert len(result.failures) == 2
    assert set(result.failures.values()) == {"NOT_FOUND"}
    assert all(k.startswith("input:") for k in result.failures)


def test_chunk_embedding_links_and_cache_reuse(tmp_path: Path, pdfs):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)
    embedder = FakeEmbedder()
    graph = FakeGraph()
    inputs = [PaperInput(pdf_path=str(pdfs["synthetic"]))]
    options = BatchOptions(
        prefer_parser="pymupdf",
        force_parse=True,
        embed_chunks=True,
        run_links=True,
        tokenizer_name="sentence-transformers/all-MiniLM-L6-v2",
        max_tokens=64,
    )
    # Use the real HF tokenizer in e2e; here use a tiny max via a fake tokenizer seam
    # by passing a whitespace tokenizer through the cached tokenizer registry.
    from csmc07.parsing import chunking as chunking_mod

    class Whitespace:
        name = "test/ws"

        def encode(self, text):
            return list(range(len(text.split())))

        def count(self, text):
            return len(text.split())

    chunking_mod.reset_tokenizers()
    try:
        chunking_mod._TOKENIZER_CACHE["sentence-transformers/all-MiniLM-L6-v2"] = Whitespace()
        first = run_batch(
            inputs,
            options,
            settings=s,
            repo=repo,
            embedder=embedder,
            graph=graph,
            run_id="linked-1",
        )
    finally:
        chunking_mod.reset_tokenizers()
    assert len(first.papers) == 1 and not first.failures
    pid = first.papers[0].paper.paper_id
    chunks = repo.get_chunks(pid)
    assert len(chunks) >= 2
    stored_emb = repo.get_chunk_embeddings(pid, "fake-embedder")
    assert len(stored_emb) == len(chunks)
    assert sum(len(c) for c in embedder.calls) == len(chunks)  # unique chunk texts
    links = repo.get_links(pid)
    assert links is not None and links.status == "OK"
    assert links.s2_paper_id == "s2-1"
    assert links.n_parsed_refs >= 1
    assert any(link.source == "both" for link in links.references)
    # reloading persisted links keeps provenance
    assert repo.get_links(pid).references[0].parsed_ref_id is not None
    # analysis persisted with no gap analysis (optional bridge absent)
    analyses = repo.get_analyses(pid)
    assert analyses[0].gap_analysis is None

    # rerun: chunk replacement removes/recreates chunk embeddings but text cache is reused
    calls_before = sum(len(c) for c in embedder.calls)
    try:
        chunking_mod._TOKENIZER_CACHE["sentence-transformers/all-MiniLM-L6-v2"] = Whitespace()
        second = run_batch(
            inputs,
            options,
            settings=s,
            repo=repo,
            embedder=embedder,
            graph=graph,
            run_id="linked-2",
        )
    finally:
        chunking_mod.reset_tokenizers()
    assert len(second.papers) == 1
    assert sum(len(c) for c in embedder.calls) == calls_before  # cache hit
    assert len(repo.get_chunk_embeddings(pid, "fake-embedder")) == len(chunks)
    assert repo.table_counts()["runs"] == 2
    assert repo.table_counts()["analyses"] == 2


def test_link_provider_failure_is_recorded_not_fatal(tmp_path: Path, pdfs):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)
    result = run_batch(
        [PaperInput(pdf_path=str(pdfs["synthetic"]))],
        BatchOptions(prefer_parser="pymupdf", force_parse=True, run_links=True),
        settings=s,
        repo=repo,
        graph=FakeGraph(fail=True),
    )
    assert len(result.papers) == 1
    analysis = result.papers[0]
    assert any("LINKS_ERROR" in e for e in analysis.errors)
    links = repo.get_links(analysis.paper.paper_id)
    assert links is not None and links.status == "ERROR"
    assert links.errors


def test_optional_gap_engine_and_summarizers_seams(tmp_path: Path, pdfs):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)
    with pytest.raises(PipelineConfigError):
        run_batch(
            [PaperInput(pdf_path=str(pdfs["synthetic"]))],
            BatchOptions(prefer_parser="pymupdf", run_gap_engine=True),
            settings=s,
            repo=repo,
        )
    with pytest.raises(PipelineConfigError):
        run_batch(
            [PaperInput(pdf_path=str(pdfs["synthetic"]))],
            BatchOptions(prefer_parser="pymupdf", summarizers=["bart"]),
            settings=s,
            repo=repo,
        )
    with pytest.raises(PipelineConfigError):
        BatchOptions(prefer_parser="invalid").resolved(s)  # type: ignore[arg-type]
    with pytest.raises(PipelineConfigError):
        BatchOptions(max_workers=0).resolved(s)
    with pytest.raises(PipelineConfigError):
        BatchOptions(max_tokens=10, overlap=10).resolved(s)

    def analyzer(parsed):
        pid = parsed.paper_id
        return GapAnalysis(
            paper_id=pid,
            identified_gaps=[
                GapItem(
                    category="Dataset Gap",
                    statement="Potential dataset gap",
                    evidence=Evidence(paper_id=pid, sentence="small dataset size"),
                    similarity_score=0.5,
                    recommendation="use larger datasets",
                )
            ],
        )

    def summarizer(parsed, names):
        return [
            Summary(
                paper_id=parsed.paper_id,
                model="bart",
                checkpoint="facebook/bart-large-cnn",
                strategy="truncate",
                text="summary",
            )
        ]

    result = run_batch(
        [PaperInput(pdf_path=str(pdfs["synthetic"]))],
        BatchOptions(
            prefer_parser="pymupdf",
            force_parse=True,
            run_gap_engine=True,
            summarizers=["bart"],
        ),
        settings=s,
        repo=repo,
        analyzer=analyzer,
        summarizer_fn=summarizer,
    )
    analysis = result.papers[0]
    assert analysis.gap_analysis is not None
    assert analysis.gap_analysis.identified_gaps[0].category == "Dataset Gap"
    assert len(analysis.summaries) == 1
    assert repo.get_analyses(analysis.paper.paper_id)[0].summaries[0].text == "summary"


def test_fetch_prefetch_concurrency_and_isolation(tmp_path: Path, pdfs):
    s = _settings(tmp_path, batch_max_workers=3)
    repo = _repo(tmp_path)
    data = pdfs["synthetic"].read_bytes()

    def fake_fetch(record, settings):
        if record.title == "Broken Fetch":
            raise RuntimeError("network exploded")
        if record.title == "No OA":
            return ingest_pdf(b"x", filename="x.pdf", settings=settings).model_copy(
                update={"paper_id": record.paper_id, "error": "NO_OA_PDF"}
            )
        time.sleep(0.05)
        res = ingest_pdf(data, filename="x.pdf", settings=settings)
        return link_pdf(record.paper_id, res, settings)

    records = []
    for i, title in enumerate(["Fetch A", "Broken Fetch", "Fetch B", "No OA"]):
        rec = PaperRecord(
            paper_id=make_paper_id(f"title:{i}"),
            title=title,
            provider="semantic_scholar",
            retrieved_at=utcnow(),
        )
        repo.upsert_paper(rec)
        records.append(rec)
    result = run_batch(
        [PaperInput(paper_id=r.paper_id) for r in records],
        BatchOptions(prefer_parser="pymupdf", force_parse=True, max_workers=3),
        settings=s,
        repo=repo,
        fetch_pdf_fn=fake_fetch,
        run_id="prefetch",
    )
    assert [p.paper.paper_id for p in result.papers] == [records[0].paper_id, records[2].paper_id]
    assert result.failures[records[1].paper_id].startswith("FETCH_ERROR")
    assert result.failures[records[3].paper_id] == "NO_OA_PDF"
    assert repo.get_run("prefetch")["status"] == "completed"
    # timings still recorded for prefetched successes under ingest
    ingest_papers = {t.paper_id for t in repo.get_timings(run_id="prefetch") if t.stage == "ingest"}
    assert records[0].paper_id in ingest_papers and records[2].paper_id in ingest_papers


def test_config_snapshot_redacts_api_key_and_json_export(tmp_path: Path, pdfs):
    s = _settings(tmp_path, s2_api_key="secret-key-value")
    repo = _repo(tmp_path)
    result = run_batch(
        [PaperInput(pdf_path=str(pdfs["synthetic"]))],
        BatchOptions(prefer_parser="pymupdf", force_parse=True),
        settings=s,
        repo=repo,
    )
    assert result.config_snapshot["settings"]["s2_api_key"] == "***"
    text = batch_result_to_json(result)
    assert "secret-key-value" not in text
    payload = json.loads(text)
    assert payload["run_id"] == result.run_id
    assert len(payload["papers"]) == 1
    stored = repo.get_run(result.run_id)["result"]
    assert stored["config_snapshot"]["settings"]["s2_api_key"] == "***"


def test_merge_parsed_metadata_preserves_retrieval_ids():
    pid = make_paper_id("doi:10.1000/preserve")
    existing = PaperRecord(
        paper_id=pid,
        title="Existing",
        authors=[Author(name="Existing Author")],
        year=2023,
        doi="10.1000/preserve",
        s2_paper_id="s2-keep",
        pdf_url="https://example.test/a.pdf",
        citation_count=12,
        provider="semantic_scholar",
        retrieved_at=utcnow(),
        merged_from=["s2:s2-keep"],
    )
    from csmc07.schemas import ParsedPaper

    parsed = ParsedPaper(
        paper_id=pid,
        metadata=PaperRecord(
            paper_id=pid,
            title="Parsed Title",
            year=2024,
            provider="parsed",
            retrieved_at=utcnow(),
        ),
        parser=ParserInfo(name="pymupdf", status="ok"),
    )
    merged = merge_parsed_metadata(existing, parsed)
    assert merged.paper_id == pid
    assert merged.title == "Parsed Title"
    assert merged.authors == existing.authors
    assert merged.year == 2024
    assert merged.doi == "10.1000/preserve"
    assert merged.s2_paper_id == "s2-keep"
    assert merged.pdf_url == "https://example.test/a.pdf"
    assert merged.citation_count == 12
    assert merged.provider == "parsed"
    assert merged.merged_from == ["s2:s2-keep"]


def test_run_failure_outside_isolation_re_raises(tmp_path: Path, pdfs, monkeypatch):
    s = _settings(tmp_path)
    repo = _repo(tmp_path)

    def boom(*args, **kwargs):
        raise RuntimeError("storage down")

    monkeypatch.setattr(repo, "finish_run", boom)
    with pytest.raises(RuntimeError):
        run_batch(
            [PaperInput(pdf_path=str(pdfs["synthetic"]))],
            BatchOptions(prefer_parser="pymupdf", force_parse=True),
            settings=s,
            repo=repo,
        )
    # fail_run also uses patched finish_run; restore and verify at least exception raises
    monkeypatch.undo()
    runs = repo.table_counts()["runs"]
    assert runs == 1


def test_paper_input_validation():
    with pytest.raises(ValueError):
        PaperInput()
    rec = PaperRecord(paper_id=make_paper_id("x"), title="X", provider="upload", retrieved_at=utcnow())
    with pytest.raises(ValueError):
        PaperInput(paper_id=make_paper_id("y"), record=rec)
    item = PaperInput(record=rec)
    assert item.paper_id == rec.paper_id
