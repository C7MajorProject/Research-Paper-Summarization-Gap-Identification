"""Per-paper isolated M2 batch pipeline (M2-062).

A batch puts every input through the same stages:

``ingest/fetch PDF -> parse (ParserRouter) -> chunk -> optional embeddings ->
optional related-paper links -> optional analysis``

Each stage records a ``StageTiming`` row and failures are isolated per paper:
one corrupt PDF, missing PDF, parser failure or provider error never aborts the
rest of the batch.  Papers, parsed JSON, chunks, links, analyses, runs and
timings are persisted through :class:`csmc07.storage.repo.Repo`.
"""
from __future__ import annotations

import json
import logging
import platform
import re
import time
import uuid
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from csmc07.analysis.embeddings import EmbeddingService, get_embedder
from csmc07.config import Settings, get_settings
from csmc07.ingestion.store import link_pdf
from csmc07.ingestion.validate import ingest_pdf
from csmc07.parsing.chunking import chunk_paper
from csmc07.parsing.router import ParserRouter
from csmc07.retrieval.links import build_links
from csmc07.retrieval.pdf_fetch import fetch_pdf as default_fetch_pdf
from csmc07.retrieval.semantic_scholar_graph import SemanticScholarGraph
from csmc07.schemas import (
    BatchResult,
    Chunk,
    GapAnalysis,
    IngestResult,
    PaperAnalysis,
    PaperRecord,
    ParsedPaper,
    StageTiming,
    Summary,
    utcnow,
)
from csmc07.storage.repo import Repo

logger = logging.getLogger(__name__)

_PAPER_ID_RE = re.compile(r"^p_[0-9a-f]{12}$")


class PipelineError(RuntimeError):
    """Base error for batch pipeline configuration/execution."""


class PipelineConfigError(PipelineError):
    """Invalid or unsupported batch options."""


@dataclass
class PaperInput:
    """One batch input: an uploaded PDF path, a stored id, and/or a record."""

    paper_id: str | None = None
    pdf_path: str | None = None
    record: PaperRecord | None = None
    filename: str | None = None

    def __post_init__(self) -> None:
        if self.record is not None:
            if self.paper_id and self.paper_id != self.record.paper_id:
                raise ValueError("paper_id and record.paper_id disagree")
            self.paper_id = self.record.paper_id
        if not (self.paper_id or self.pdf_path or self.record):
            raise ValueError("PaperInput requires paper_id, pdf_path or record")


@dataclass
class BatchOptions:
    """Options accepted by :func:`run_batch`."""

    prefer_parser: Literal["auto", "grobid", "pymupdf"] = "auto"
    force_parse: bool = False
    fetch_pdf: bool = True
    run_links: bool = False
    chunk: bool = True
    embed_chunks: bool = False
    tokenizer_name: str | None = None
    max_tokens: int | None = None
    overlap: int | None = None
    run_gap_engine: bool = False
    max_workers: int = 1
    summarizers: list[str] = field(default_factory=list)
    link_limit: int = 100
    link_max_links: int | None = None

    def resolved(self, settings: Settings) -> BatchOptions:
        """Return a copy with settings defaults filled and values validated."""
        if self.prefer_parser not in {"auto", "grobid", "pymupdf"}:
            raise PipelineConfigError(f"unknown parser preference: {self.prefer_parser!r}")
        if self.max_workers < 1:
            raise PipelineConfigError("max_workers must be >= 1")
        max_tokens = settings.chunk_max_tokens if self.max_tokens is None else int(self.max_tokens)
        overlap = settings.chunk_overlap if self.overlap is None else int(self.overlap)
        if max_tokens <= 0:
            raise PipelineConfigError("max_tokens must be > 0")
        if overlap < 0 or overlap >= max_tokens:
            raise PipelineConfigError("overlap must satisfy 0 <= overlap < max_tokens")
        if self.link_limit <= 0:
            raise PipelineConfigError("link_limit must be > 0")
        return BatchOptions(
            prefer_parser=self.prefer_parser,
            force_parse=bool(self.force_parse),
            fetch_pdf=bool(self.fetch_pdf),
            run_links=bool(self.run_links),
            chunk=bool(self.chunk),
            embed_chunks=bool(self.embed_chunks),
            tokenizer_name=self.tokenizer_name or settings.chunk_tokenizer,
            max_tokens=max_tokens,
            overlap=overlap,
            run_gap_engine=bool(self.run_gap_engine),
            max_workers=int(self.max_workers),
            summarizers=list(self.summarizers or []),
            link_limit=int(self.link_limit),
            link_max_links=self.link_max_links,
        )


def _is_paper_id(value: str | None) -> bool:
    return bool(value and _PAPER_ID_RE.match(value))


def _safe_pid(paper_id: str | None, index: int) -> str:
    return paper_id if _is_paper_id(paper_id) else f"input:{index}"


def _local_pdf_path(settings: Settings, repo: Repo, paper_id: str) -> Path | None:
    stored = repo.get_pdf(paper_id)
    if stored and stored.get("path"):
        candidate = Path(str(stored["path"]))
        if candidate.exists():
            return candidate
    candidate = settings.pdfs_dir / f"{paper_id}.pdf"
    return candidate if candidate.exists() else None


def _placeholder_record(paper_id: str, title: str = "") -> PaperRecord:
    return PaperRecord(
        paper_id=paper_id,
        title=title or paper_id,
        provider="upload",
        retrieved_at=utcnow(),
    )


def merge_parsed_metadata(existing: PaperRecord | None, parsed: ParsedPaper) -> PaperRecord:
    """Keep retrieval identifiers while updating metadata from the parsed PDF."""
    parsed_meta = parsed.metadata
    base = existing or _placeholder_record(parsed.paper_id, parsed_meta.title)
    updates: dict[str, Any] = {
        "paper_id": parsed.paper_id,
        "title": parsed_meta.title or base.title,
        "authors": parsed_meta.authors or base.authors,
        "abstract": parsed_meta.abstract or base.abstract,
        "year": parsed_meta.year if parsed_meta.year is not None else base.year,
        "venue": parsed_meta.venue or base.venue,
        "doi": parsed_meta.doi or base.doi,
        "arxiv_id": parsed_meta.arxiv_id or base.arxiv_id,
        "s2_paper_id": parsed_meta.s2_paper_id or base.s2_paper_id,
        "url": parsed_meta.url or base.url,
        "pdf_url": parsed_meta.pdf_url or base.pdf_url,
        "citation_count": (
            parsed_meta.citation_count if parsed_meta.citation_count is not None else base.citation_count
        ),
        "publication_date": parsed_meta.publication_date or base.publication_date,
        "provider": "parsed",
        "merged_from": base.merged_from or parsed_meta.merged_from,
        "retrieved_at": parsed_meta.retrieved_at,
    }
    return PaperRecord.model_validate({**base.model_dump(mode="json"), **updates})


def _redacted_settings(settings: Settings) -> dict[str, Any]:
    data = settings.model_dump(mode="json")
    if data.get("s2_api_key"):
        data["s2_api_key"] = "***"
    return data


def _record_timing(
    repo: Repo,
    *,
    paper_id: str,
    run_id: str,
    stage: str,
    started: float,
    parser: str | None = None,
    model: str | None = None,
) -> StageTiming | None:
    if not _is_paper_id(paper_id):
        return None
    duration_ms = max(0, int((time.perf_counter() - started) * 1000))
    timing = StageTiming(
        paper_id=paper_id,
        run_id=run_id,
        stage=stage,  # type: ignore[arg-type]
        duration_ms=duration_ms,
        parser=parser,
        model=model,
        hardware=f"{platform.system()} {platform.machine()}",
    )
    try:
        repo.save_timing(timing)
    except Exception:
        logger.exception("failed to persist timing paper_id=%s stage=%s", paper_id, stage)
    return timing


class _RunContext:
    def __init__(
        self,
        *,
        settings: Settings,
        repo: Repo,
        router: Any,
        graph: Any,
        embedder: Any,
        fetch_pdf_fn: Callable[..., IngestResult],
        analyzer: Callable[[ParsedPaper], GapAnalysis] | None,
        summarizer_fn: Callable[[ParsedPaper, list[str]], list[Summary]] | None,
        run_id: str,
        options: BatchOptions,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.router = router
        self.graph = graph
        self.embedder = embedder
        self.fetch_pdf_fn = fetch_pdf_fn
        self.analyzer = analyzer
        self.summarizer_fn = summarizer_fn
        self.run_id = run_id
        self.options = options

    def _embedding_service(self) -> EmbeddingService:
        if isinstance(self.embedder, EmbeddingService):
            return self.embedder
        if self.embedder is not None:
            return EmbeddingService(self.embedder, self.repo, batch_size=self.settings.embedding_batch_size)
        return get_embedder(self.settings.embedding_model, settings=self.settings, repo=self.repo)

    def ensure_pdf(
        self,
        item: PaperInput,
        index: int,
        prefetched: dict[int, tuple[IngestResult, int]],
    ) -> tuple[str, PaperRecord | None, Path | None, IngestResult | None, str | None]:
        """Resolve one input to a validated local PDF or a stable error."""
        record = item.record
        if record is None and item.paper_id:
            record = self.repo.get_paper(item.paper_id)

        if item.pdf_path:
            t0 = time.perf_counter()
            result = ingest_pdf(item.pdf_path, filename=item.filename or Path(item.pdf_path).name, settings=self.settings)
            target_pid = item.paper_id or (record.paper_id if record else result.paper_id)
            if result.ok and target_pid and target_pid != result.paper_id:
                result = link_pdf(target_pid, result, self.settings)
            _record_timing(
                self.repo,
                paper_id=target_pid or result.paper_id,
                run_id=self.run_id,
                stage="ingest",
                started=t0,
            )
            if not result.ok:
                failure_pid = (
                    item.paper_id
                    or (record.paper_id if record else None)
                    or (result.paper_id if result.sha256 else f"input:{index}")
                )
                return (
                    failure_pid,
                    record,
                    None,
                    result,
                    result.error or "INGEST_FAILED",
                )
            pid = target_pid or result.paper_id
            if record is None:
                record = _placeholder_record(pid, item.filename or Path(item.pdf_path).stem)
            elif record.paper_id != pid:
                record = record.model_copy(update={"paper_id": pid})
            self.repo.upsert_paper(record)
            self.repo.save_pdf(result)
            return pid, record, Path(result.path), result, None

        pid = record.paper_id if record else item.paper_id
        if not pid:
            return "input:" + str(index), None, None, None, "MISSING_PAPER_ID"
        if record is None:
            record = self.repo.get_paper(pid)
        if record is None:
            return pid, None, None, None, "PAPER_NOT_FOUND"

        local = _local_pdf_path(self.settings, self.repo, pid)
        if local is not None:
            t0 = time.perf_counter()
            result = ingest_pdf(str(local), filename=local.name, settings=self.settings)
            if result.ok and result.paper_id != pid:
                result = link_pdf(pid, result, self.settings)
            _record_timing(
                self.repo, paper_id=pid, run_id=self.run_id, stage="ingest", started=t0
            )
            if not result.ok:
                return pid, record, None, result, result.error or "INGEST_FAILED"
            self.repo.save_pdf(result)
            return pid, record, Path(result.path), result, None

        if not self.options.fetch_pdf:
            return pid, record, None, None, "NO_LOCAL_PDF"

        if index in prefetched:
            result, duration_ms = prefetched[index]
            started = time.perf_counter() - duration_ms / 1000.0
            _record_timing(self.repo, paper_id=pid, run_id=self.run_id, stage="ingest", started=started)
        else:
            t0 = time.perf_counter()
            result = self.fetch_pdf_fn(record, self.settings)
            _record_timing(self.repo, paper_id=pid, run_id=self.run_id, stage="ingest", started=t0)

        if result.ok and result.paper_id != pid:
            result = link_pdf(pid, result, self.settings)
        if not result.ok:
            return pid, record, None, result, result.error or "FETCH_FAILED"
        self.repo.upsert_paper(record)
        self.repo.save_pdf(result)
        return pid, record, Path(result.path), result, None

    def process_one(
        self,
        item: PaperInput,
        index: int,
        prefetched: dict[int, tuple[IngestResult, int]],
    ) -> tuple[str, PaperAnalysis | None, str | None, dict[str, Any]]:
        pid, record, pdf_path, ingest_result, ensure_error = self.ensure_pdf(item, index, prefetched)
        failure_key = _safe_pid(pid, index)
        if ensure_error is not None or pdf_path is None or record is None:
            error = ensure_error or "PDF_NOT_AVAILABLE"
            logger.warning("batch ingest failed paper_id=%s error=%s", failure_key, error)
            return failure_key, None, error, {"paper_id": failure_key, "status": "failed", "error": error}

        parser_name = self.options.prefer_parser
        t0 = time.perf_counter()
        try:
            parsed = self.router.parse(
                str(pdf_path),
                pid,
                prefer=self.options.prefer_parser,
                force=self.options.force_parse,
            )
            parse_error = None
        except Exception as exc:  # a router should not raise, but isolate it anyway
            logger.exception("parser escaped for %s", pid)
            parsed = None
            parse_error = f"PARSE_ERROR: {type(exc).__name__}: {exc}"
            parser_name = self.options.prefer_parser
        if parsed is not None:
            parser_name = parsed.parser.name or parser_name
        _record_timing(
            self.repo,
            paper_id=pid,
            run_id=self.run_id,
            stage="parse",
            started=t0,
            parser=parser_name,
        )
        if parsed is None:
            failure = parse_error or "PARSE_ERROR"
            return failure_key, None, failure, {"paper_id": failure_key, "status": "failed", "error": failure}

        try:
            self.repo.save_parsed(
                parsed,
                pdf_sha256=ingest_result.sha256 if ingest_result is not None else None,
            )
        except Exception as exc:
            logger.exception("failed saving parsed paper %s", pid)
            failure = f"STORAGE_FAILED: {type(exc).__name__}: {exc}"
            return failure_key, None, failure, {"paper_id": failure_key, "status": "failed", "error": failure}

        if parsed.parser.status == "failed":
            failure = "PARSE_FAILED: " + "; ".join(parsed.parser.errors or ["unknown parser failure"])
            logger.warning("batch parse failed paper_id=%s error=%s", pid, failure)
            return failure_key, None, failure, {"paper_id": failure_key, "status": "failed", "error": failure}

        record = merge_parsed_metadata(record, parsed)
        self.repo.upsert_paper(record)
        paper_errors: list[str] = []

        chunks: list[Chunk] = []
        if self.options.chunk:
            t0 = time.perf_counter()
            try:
                chunks = chunk_paper(
                    parsed,
                    self.options.tokenizer_name or self.settings.chunk_tokenizer,
                    self.options.max_tokens or self.settings.chunk_max_tokens,
                    self.options.overlap if self.options.overlap is not None else self.settings.chunk_overlap,
                )
                if chunks:
                    self.repo.save_chunks(chunks)
                else:
                    self.repo.delete_chunks(pid, parsed.parser.name)
            except Exception as exc:
                logger.exception("chunking failed paper_id=%s", pid)
                paper_errors.append(f"CHUNK_FAILED: {type(exc).__name__}: {exc}")
            _record_timing(
                self.repo,
                paper_id=pid,
                run_id=self.run_id,
                stage="chunk",
                started=t0,
                parser=parsed.parser.name,
            )

        if self.options.embed_chunks and chunks:
            t0 = time.perf_counter()
            model_name = None
            try:
                service = self._embedding_service()
                model_name = service.name
                vectors = service.embed([chunk.text for chunk in chunks])
                self.repo.save_chunk_embeddings(chunks, vectors, service.name)
            except Exception as exc:
                logger.exception("embedding failed paper_id=%s", pid)
                paper_errors.append(f"EMBEDDING_FAILED: {type(exc).__name__}: {exc}")
            _record_timing(
                self.repo,
                paper_id=pid,
                run_id=self.run_id,
                stage="other",
                started=t0,
                parser=parsed.parser.name,
                model=model_name,
            )

        if self.options.run_links:
            t0 = time.perf_counter()
            try:
                max_links = (
                    self.options.link_max_links
                    if self.options.link_max_links is not None
                    else self.settings.semantic_scholar_max_links
                )
                graph = self.graph or SemanticScholarGraph(settings=self.settings)
                links = build_links(
                    parsed,
                    graph=graph,
                    limit=self.options.link_limit,
                    max_links=max_links,
                )
                self.repo.save_links(links)
                if links.status == "ERROR":
                    paper_errors.extend(f"LINKS_ERROR: {e}" for e in links.errors)
            except Exception as exc:
                logger.exception("links failed paper_id=%s", pid)
                paper_errors.append(f"LINKS_FAILED: {type(exc).__name__}: {exc}")
            _record_timing(
                self.repo,
                paper_id=pid,
                run_id=self.run_id,
                stage="links",
                started=t0,
                parser=parsed.parser.name,
            )

        gap_analysis: GapAnalysis | None = None
        if self.options.run_gap_engine and self.analyzer is not None:
            t0 = time.perf_counter()
            try:
                gap_analysis = self.analyzer(parsed)
            except Exception as exc:
                logger.exception("gap engine failed paper_id=%s", pid)
                paper_errors.append(f"GAP_ENGINE_FAILED: {type(exc).__name__}: {exc}")
            _record_timing(
                self.repo,
                paper_id=pid,
                run_id=self.run_id,
                stage="other",
                started=t0,
                parser=parsed.parser.name,
                model=getattr(gap_analysis, "embedding_model", None),
            )

        summaries: list[Summary] = []
        if self.options.summarizers and self.summarizer_fn is not None:
            t0 = time.perf_counter()
            try:
                summaries = self.summarizer_fn(parsed, list(self.options.summarizers))
            except Exception as exc:
                logger.exception("summarizer failed paper_id=%s", pid)
                paper_errors.append(f"SUMMARIZER_FAILED: {type(exc).__name__}: {exc}")
            _record_timing(
                self.repo,
                paper_id=pid,
                run_id=self.run_id,
                stage="summarize",
                started=t0,
                parser=parsed.parser.name,
            )

        analysis = PaperAnalysis(
            paper=record,
            parsed_status=parsed.parser,
            gap_analysis=gap_analysis,
            summaries=summaries,
            errors=paper_errors,
        )
        try:
            self.repo.save_analysis(analysis)
        except Exception as exc:
            logger.exception("failed saving analysis %s", pid)
            analysis.errors.append(f"ANALYSIS_STORAGE_FAILED: {type(exc).__name__}: {exc}")
        return pid, analysis, None, {"paper_id": pid, "status": "ok", "errors": list(analysis.errors)}


def _prefetch_fetches(
    inputs: Sequence[PaperInput],
    index_items: list[tuple[int, PaperInput]],
    ctx: _RunContext,
) -> dict[int, tuple[IngestResult, int]]:
    """Optionally prefetch remote PDFs concurrently (I/O-bound stage only)."""
    if ctx.options.max_workers <= 1 or not ctx.options.fetch_pdf:
        return {}
    candidates: list[tuple[int, PaperRecord]] = []
    for index, item in index_items:
        if item.pdf_path:
            continue
        record = item.record
        pid = record.paper_id if record else item.paper_id
        if not pid:
            continue
        if record is None:
            record = ctx.repo.get_paper(pid)
        if record is None:
            continue
        if _local_pdf_path(ctx.settings, ctx.repo, record.paper_id) is not None:
            continue
        candidates.append((index, record))
    if not candidates:
        return {}

    results: dict[int, tuple[IngestResult, int]] = {}

    def _fetch(record: PaperRecord) -> tuple[IngestResult, int]:
        t0 = time.perf_counter()
        result = ctx.fetch_pdf_fn(record, ctx.settings)
        return result, int((time.perf_counter() - t0) * 1000)

    with ThreadPoolExecutor(max_workers=ctx.options.max_workers) as pool:
        futures = {pool.submit(_fetch, record): index for index, record in candidates}
        for future in as_completed(futures):
            index = futures[future]
            try:
                results[index] = future.result()
            except Exception as exc:  # isolate each fetch; ensure_pdf will fall back
                logger.exception("prefetch failed for input %s", index)
                pid = candidates[[i for i, _ in candidates].index(index)][1].paper_id
                results[index] = (
                    IngestResult(
                        paper_id=pid,
                        sha256="",
                        path="",
                        size_bytes=0,
                        page_count=0,
                        ok=False,
                        error=f"FETCH_ERROR: {type(exc).__name__}",
                    ),
                    0,
                )
    return results


def run_batch(
    inputs: Sequence[PaperInput | dict[str, Any]],
    options: BatchOptions | None = None,
    *,
    settings: Settings | None = None,
    repo: Repo | None = None,
    router: Any | None = None,
    graph: Any | None = None,
    embedder: Any | None = None,
    fetch_pdf_fn: Callable[..., IngestResult] | None = None,
    analyzer: Callable[[ParsedPaper], GapAnalysis] | None = None,
    summarizer_fn: Callable[[ParsedPaper, list[str]], list[Summary]] | None = None,
    run_id: str | None = None,
    progress: Callable[[int, int, str, str], None] | None = None,
) -> BatchResult:
    """Run the M2 pipeline for every input with per-paper failure isolation."""
    s = settings or get_settings()
    store = repo or Repo(s)
    opts = (options or BatchOptions()).resolved(s)
    if opts.run_gap_engine and analyzer is None:
        raise PipelineConfigError(
            "run_gap_engine=true requires the optional M2-060 analysis bridge, which is not implemented"
        )
    if opts.summarizers and summarizer_fn is None:
        raise PipelineConfigError("summarizers were requested but M3 summarizers are not implemented")

    normalized: list[PaperInput] = []
    for item in inputs:
        if isinstance(item, PaperInput):
            normalized.append(item)
        elif isinstance(item, dict):
            record = item.get("record")
            if isinstance(record, dict):
                record = PaperRecord.model_validate(record)
            normalized.append(
                PaperInput(
                    paper_id=item.get("paper_id"),
                    pdf_path=item.get("pdf_path"),
                    record=record,
                    filename=item.get("filename"),
                )
            )
        else:
            raise TypeError(f"unsupported batch input type: {type(item)!r}")

    rid = run_id or uuid.uuid4().hex
    config_snapshot = {
        "settings": _redacted_settings(s),
        "options": asdict(opts),
        "pipeline_version": "m2-1",
    }
    store.create_run(rid, config_snapshot)
    store.mark_run_started(rid)

    parsed_router = router or ParserRouter(settings=s)
    shared_graph = graph
    if opts.run_links and shared_graph is None:
        shared_graph = SemanticScholarGraph(settings=s)
    ctx = _RunContext(
        settings=s,
        repo=store,
        router=parsed_router,
        graph=shared_graph,
        embedder=embedder,
        fetch_pdf_fn=fetch_pdf_fn or default_fetch_pdf,
        analyzer=analyzer,
        summarizer_fn=summarizer_fn,
        run_id=rid,
        options=opts,
    )

    papers: list[PaperAnalysis] = []
    failures: dict[str, str] = {}
    index_items = list(enumerate(normalized))
    total = len(index_items)

    try:
        prefetched = _prefetch_fetches(normalized, index_items, ctx)
        for index, item in index_items:
            key = _safe_pid(item.paper_id or (item.record.paper_id if item.record else None), index)
            try:
                pid, analysis, error, info = ctx.process_one(item, index, prefetched)
                key = _safe_pid(pid, index)
                if error is not None or analysis is None:
                    failures[key] = error or "UNKNOWN_ERROR"
                    status = "failed"
                else:
                    papers.append(analysis)
                    status = "ok"
            except Exception as exc:  # final per-paper isolation barrier
                logger.exception("unexpected pipeline failure for input %s", index)
                failures[key] = f"PIPELINE_ERROR: {type(exc).__name__}: {exc}"
                status = "failed"
            if progress is not None:
                try:
                    progress(index + 1, total, key, status)
                except Exception:
                    logger.exception("progress callback failed for input %s", index)
        result = BatchResult(
            run_id=rid,
            papers=papers,
            comparison=None,
            cross_paper_gaps=[],
            failures=failures,
            config_snapshot=config_snapshot,
        )
        store.finish_run(rid, result, status="completed")
        return result
    except Exception as exc:
        logger.exception("batch run %s failed outside per-paper isolation", rid)
        try:
            store.fail_run(rid, f"{type(exc).__name__}: {exc}")
        except Exception:
            logger.exception("could not mark run %s failed", rid)
        raise


def batch_result_to_json(result: BatchResult) -> str:
    """Canonical JSON representation used by API export/tests."""
    return json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False)


__all__ = [
    "BatchOptions",
    "PaperInput",
    "PipelineConfigError",
    "PipelineError",
    "batch_result_to_json",
    "merge_parsed_metadata",
    "run_batch",
]
