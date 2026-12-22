"""Repository API over the M2 persistence tables (M2-050).

All public methods use Pydantic models from :mod:`csmc07.schemas` at the
boundary so persistence cannot silently drift from the frozen contracts.
JSON columns are validated again on read; corrupt rows raise
:class:`StorageError` instead of returning partial objects.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import numpy as np
from sqlalchemy import create_engine, delete, event, func, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from csmc07.config import Settings, get_settings
from csmc07.schemas import (
    Chunk,
    IngestResult,
    MergeEvent,
    PaperAnalysis,
    PaperLinks,
    PaperRecord,
    ParsedPaper,
    StageTiming,
    utcnow,
)
from csmc07.storage.models import (
    AnalysisRow,
    Base,
    ChunkEmbeddingRow,
    ChunkRow,
    EmbeddingRow,
    MergeEventRow,
    PaperLinksRow,
    PaperRow,
    ParsedPaperRow,
    PdfFileRow,
    RunRow,
    StageTimingRow,
)


class StorageError(RuntimeError):
    """Raised when persisted data is missing required structure or invalid."""


def _text_sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _jsonable(model: Any) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")
    if isinstance(model, dict):
        return json.loads(json.dumps(model, default=str))
    raise TypeError(f"cannot persist object of type {type(model)!r}")


class Repo:
    """SQLAlchemy repository with a small transaction-per-call API."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        database_url: str | None = None,
        engine: Engine | None = None,
        create_tables: bool = True,
    ) -> None:
        self.settings = settings or get_settings()
        self._owns_engine = engine is None
        if engine is not None:
            self.engine = engine
        else:
            url = database_url or getattr(self.settings, "database_url", None)
            if not url:
                db_path = self.settings.db_path
                db_path.parent.mkdir(parents=True, exist_ok=True)
                url = f"sqlite:///{db_path.as_posix()}"
            kwargs: dict[str, Any] = {"future": True}
            if url.startswith("sqlite"):
                kwargs["connect_args"] = {"check_same_thread": False}
                if url in {"sqlite://", "sqlite:///:memory:"}:
                    kwargs["poolclass"] = StaticPool
            self.engine = create_engine(url, **kwargs)
            if url.startswith("sqlite"):
                @event.listens_for(self.engine, "connect")
                def _enable_fk(dbapi_connection, _connection_record):  # pragma: no cover - driver hook
                    cursor = dbapi_connection.cursor()
                    try:
                        cursor.execute("PRAGMA foreign_keys=ON")
                    finally:
                        cursor.close()
        self._session_factory = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)
        if create_tables:
            Base.metadata.create_all(self.engine)

    # ---------- lifecycle ----------
    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def close(self) -> None:
        if self._owns_engine:
            self.engine.dispose()

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)

    def table_counts(self) -> dict[str, int]:
        """Return row counts for every known table (useful for storage checks)."""
        rows = {
            "papers": PaperRow,
            "pdf_files": PdfFileRow,
            "parsed_papers": ParsedPaperRow,
            "analyses": AnalysisRow,
            "runs": RunRow,
            "merge_events": MergeEventRow,
            "paper_links": PaperLinksRow,
            "chunks": ChunkRow,
            "embeddings": EmbeddingRow,
            "chunk_embeddings": ChunkEmbeddingRow,
            "stage_timings": StageTimingRow,
        }
        counts: dict[str, int] = {}
        with self.session() as session:
            for name, model in rows.items():
                counts[name] = int(session.scalar(select(func.count()).select_from(model)) or 0)
        return counts

    # ---------- papers ----------
    def _ensure_paper_row(self, session: Session, paper_id: str, title: str = "") -> PaperRow:
        row = session.get(PaperRow, paper_id)
        if row is not None:
            return row
        record = PaperRecord(
            paper_id=paper_id,
            title=title or paper_id,
            provider="unknown",
            retrieved_at=utcnow(),
        )
        row = PaperRow(
            paper_id=paper_id,
            title=record.title,
            provider=record.provider,
            retrieved_at=record.retrieved_at,
            record_json=_jsonable(record),
        )
        session.add(row)
        session.flush()
        return row

    def upsert_paper(self, record: PaperRecord) -> PaperRecord:
        if not isinstance(record, PaperRecord):
            raise TypeError("upsert_paper expects a PaperRecord")
        data = _jsonable(record)
        with self.session() as session:
            row = session.get(PaperRow, record.paper_id)
            if row is None:
                row = PaperRow(
                    paper_id=record.paper_id,
                    title=record.title,
                    provider=record.provider,
                    retrieved_at=record.retrieved_at,
                    record_json=data,
                )
                session.add(row)
            else:
                row.title = record.title
                row.provider = record.provider
                row.retrieved_at = record.retrieved_at
                row.record_json = data
                row.updated_at = utcnow()
        return record

    def get_paper(self, paper_id: str) -> PaperRecord | None:
        with self.session() as session:
            row = session.get(PaperRow, paper_id)
            if row is None:
                return None
            try:
                return PaperRecord.model_validate(row.record_json)
            except Exception as exc:
                raise StorageError(f"invalid persisted PaperRecord for {paper_id}: {exc}") from exc

    def list_papers(self, limit: int = 100) -> list[PaperRecord]:
        with self.session() as session:
            rows = session.scalars(
                select(PaperRow).order_by(PaperRow.paper_id).limit(max(0, limit))
            ).all()
            output: list[PaperRecord] = []
            for row in rows:
                try:
                    output.append(PaperRecord.model_validate(row.record_json))
                except Exception as exc:
                    raise StorageError(f"invalid persisted PaperRecord for {row.paper_id}: {exc}") from exc
            return output

    # ---------- PDF files ----------
    def save_pdf(self, result: IngestResult) -> IngestResult:
        if not isinstance(result, IngestResult):
            raise TypeError("save_pdf expects an IngestResult")
        with self.session() as session:
            self._ensure_paper_row(session, result.paper_id)
            row = session.scalar(
                select(PdfFileRow).where(
                    PdfFileRow.paper_id == result.paper_id,
                    PdfFileRow.sha256 == result.sha256,
                )
            )
            if row is None:
                row = PdfFileRow(
                    paper_id=result.paper_id,
                    sha256=result.sha256,
                    path=result.path,
                    size_bytes=result.size_bytes,
                    page_count=result.page_count,
                    ok=result.ok,
                    error=result.error,
                )
                session.add(row)
            else:
                row.path = result.path
                row.size_bytes = result.size_bytes
                row.page_count = result.page_count
                row.ok = result.ok
                row.error = result.error
        return result

    def get_pdf(self, paper_id: str) -> dict[str, Any] | None:
        with self.session() as session:
            row = session.scalar(
                select(PdfFileRow)
                .where(PdfFileRow.paper_id == paper_id, PdfFileRow.ok.is_(True))
                .order_by(PdfFileRow.id.desc())
                .limit(1)
            )
            if row is None:
                return None
            return {
                "paper_id": row.paper_id,
                "sha256": row.sha256,
                "path": row.path,
                "size_bytes": row.size_bytes,
                "page_count": row.page_count,
                "ok": row.ok,
                "error": row.error,
            }

    # ---------- parsed papers ----------
    def save_parsed(self, parsed: ParsedPaper, pdf_sha256: str | None = None) -> ParsedPaper:
        if not isinstance(parsed, ParsedPaper):
            raise TypeError("save_parsed expects a ParsedPaper")
        data = _jsonable(parsed)
        with self.session() as session:
            self._ensure_paper_row(session, parsed.paper_id, parsed.metadata.title)
            row = session.scalar(
                select(ParsedPaperRow).where(
                    ParsedPaperRow.paper_id == parsed.paper_id,
                    ParsedPaperRow.parser == parsed.parser.name,
                )
            )
            if row is None:
                row = ParsedPaperRow(
                    paper_id=parsed.paper_id,
                    parser=parsed.parser.name,
                    parser_version=parsed.parser.version,
                    parser_status=parsed.parser.status,
                    pdf_sha256=pdf_sha256,
                    parsed_json=data,
                )
                session.add(row)
            else:
                row.parser_version = parsed.parser.version
                row.parser_status = parsed.parser.status
                if pdf_sha256 is not None:
                    row.pdf_sha256 = pdf_sha256
                row.parsed_json = data
                row.updated_at = utcnow()
        return parsed

    def get_parsed(self, paper_id: str, parser: str | None = None) -> ParsedPaper | None:
        with self.session() as session:
            query = select(ParsedPaperRow).where(ParsedPaperRow.paper_id == paper_id)
            if parser:
                query = query.where(ParsedPaperRow.parser == parser)
            row = session.scalar(query.order_by(ParsedPaperRow.updated_at.desc()).limit(1))
            if row is None:
                return None
            try:
                return ParsedPaper.model_validate(row.parsed_json)
            except Exception as exc:
                raise StorageError(f"invalid persisted ParsedPaper for {paper_id}: {exc}") from exc

    def list_parsed(self, paper_id: str) -> list[ParsedPaper]:
        with self.session() as session:
            rows = session.scalars(
                select(ParsedPaperRow)
                .where(ParsedPaperRow.paper_id == paper_id)
                .order_by(ParsedPaperRow.parser)
            ).all()
            output: list[ParsedPaper] = []
            for row in rows:
                try:
                    output.append(ParsedPaper.model_validate(row.parsed_json))
                except Exception as exc:
                    raise StorageError(f"invalid persisted ParsedPaper for {paper_id}: {exc}") from exc
            return output

    # ---------- analyses ----------
    def save_analysis(self, analysis: PaperAnalysis) -> PaperAnalysis:
        if not isinstance(analysis, PaperAnalysis):
            raise TypeError("save_analysis expects a PaperAnalysis")
        with self.session() as session:
            self._ensure_paper_row(session, analysis.paper.paper_id, analysis.paper.title)
            session.add(AnalysisRow(paper_id=analysis.paper.paper_id, analysis_json=_jsonable(analysis)))
        return analysis

    def get_analyses(self, paper_id: str, limit: int = 10) -> list[PaperAnalysis]:
        with self.session() as session:
            rows = session.scalars(
                select(AnalysisRow)
                .where(AnalysisRow.paper_id == paper_id)
                .order_by(AnalysisRow.id.desc())
                .limit(max(0, limit))
            ).all()
            output: list[PaperAnalysis] = []
            for row in rows:
                try:
                    output.append(PaperAnalysis.model_validate(row.analysis_json))
                except Exception as exc:
                    raise StorageError(f"invalid persisted PaperAnalysis for {paper_id}: {exc}") from exc
            return output

    # ---------- runs ----------
    def create_run(self, run_id: str, config_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
        with self.session() as session:
            row = session.get(RunRow, run_id)
            if row is None:
                row = RunRow(
                    run_id=run_id,
                    status="queued",
                    config_snapshot=dict(config_snapshot or {}),
                )
                session.add(row)
            elif config_snapshot is not None:
                row.config_snapshot = dict(config_snapshot)
            return {"run_id": row.run_id, "status": row.status, "config_snapshot": row.config_snapshot}

    def mark_run_started(self, run_id: str) -> None:
        with self.session() as session:
            row = session.get(RunRow, run_id)
            if row is None:
                raise StorageError(f"unknown run_id {run_id}")
            row.status = "running"
            row.started_at = utcnow()

    def finish_run(
        self,
        run_id: str,
        result: dict[str, Any] | PaperAnalysis | None = None,
        *,
        status: str = "completed",
        error: str | None = None,
    ) -> None:
        with self.session() as session:
            row = session.get(RunRow, run_id)
            if row is None:
                raise StorageError(f"unknown run_id {run_id}")
            row.status = status
            row.error = error
            if result is not None:
                if hasattr(result, "model_dump"):
                    row.result_json = result.model_dump(mode="json")
                elif isinstance(result, dict):
                    row.result_json = json.loads(json.dumps(result, default=str))
                else:
                    raise TypeError("finish_run result must be a model or dict")
            row.finished_at = utcnow()

    def fail_run(self, run_id: str, error: str) -> None:
        self.finish_run(run_id, None, status="failed", error=error)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self.session() as session:
            row = session.get(RunRow, run_id)
            if row is None:
                return None
            return {
                "run_id": row.run_id,
                "status": row.status,
                "config_snapshot": row.config_snapshot,
                "result": row.result_json,
                "error": row.error,
                "created_at": row.created_at.isoformat() if isinstance(row.created_at, datetime) else row.created_at,
                "started_at": row.started_at.isoformat() if isinstance(row.started_at, datetime) else row.started_at,
                "finished_at": row.finished_at.isoformat() if isinstance(row.finished_at, datetime) else row.finished_at,
            }

    # ---------- merge events ----------
    def save_merge_events(self, events: Sequence[MergeEvent], run_id: str | None = None) -> int:
        with self.session() as session:
            for merge_event in events:
                session.add(
                    MergeEventRow(
                        run_id=run_id,
                        kept_id=merge_event.kept_id,
                        merged_ids=list(merge_event.merged_ids),
                        reason=merge_event.reason,
                    )
                )
        return len(events)

    # ---------- related-paper links ----------
    def save_links(self, links: PaperLinks) -> PaperLinks:
        if not isinstance(links, PaperLinks):
            raise TypeError("save_links expects a PaperLinks")
        with self.session() as session:
            self._ensure_paper_row(session, links.paper_id)
            row = session.get(PaperLinksRow, links.paper_id)
            data = _jsonable(links)
            if row is None:
                row = PaperLinksRow(
                    paper_id=links.paper_id,
                    status=links.status,
                    links_json=data,
                    retrieved_at=links.retrieved_at,
                )
                session.add(row)
            else:
                row.status = links.status
                row.links_json = data
                row.retrieved_at = links.retrieved_at
                row.updated_at = utcnow()
        return links

    def get_links(self, paper_id: str) -> PaperLinks | None:
        with self.session() as session:
            row = session.get(PaperLinksRow, paper_id)
            if row is None:
                return None
            try:
                return PaperLinks.model_validate(row.links_json)
            except Exception as exc:
                raise StorageError(f"invalid persisted PaperLinks for {paper_id}: {exc}") from exc

    # ---------- chunks ----------
    @staticmethod
    def _delete_chunk_rows(session: Session, paper_id: str, parser: str | None = None) -> int:
        query = select(ChunkRow.chunk_id).where(ChunkRow.paper_id == paper_id)
        if parser:
            query = query.where(ChunkRow.parser == parser)
        chunk_ids = list(session.scalars(query).all())
        if chunk_ids:
            session.execute(delete(ChunkEmbeddingRow).where(ChunkEmbeddingRow.chunk_id.in_(chunk_ids)))
            session.execute(delete(ChunkRow).where(ChunkRow.chunk_id.in_(chunk_ids)))
        return len(chunk_ids)

    def delete_chunks(self, paper_id: str, parser: str | None = None) -> int:
        with self.session() as session:
            return self._delete_chunk_rows(session, paper_id, parser)

    def save_chunks(self, chunks: Sequence[Chunk], *, replace: bool = True) -> list[Chunk]:
        if not isinstance(chunks, (list, tuple)):
            chunks = list(chunks)
        if not chunks:
            return []
        pairs = {(c.paper_id, c.parser) for c in chunks}
        with self.session() as session:
            for paper_id in {p for p, _ in pairs}:
                self._ensure_paper_row(session, paper_id)
            if replace:
                for paper_id, parser in sorted(pairs):
                    self._delete_chunk_rows(session, paper_id, parser)
            for chunk in chunks:
                row = ChunkRow(
                    chunk_id=chunk.chunk_id,
                    paper_id=chunk.paper_id,
                    parser=chunk.parser,
                    section_id=chunk.section_id,
                    heading_norm=chunk.heading_norm,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    seq=chunk.seq,
                    text=chunk.text,
                    token_count=chunk.token_count,
                    tokenizer=chunk.tokenizer,
                    para_ids=list(chunk.para_ids),
                    coords=[b.model_dump(mode="json") for b in chunk.coords],
                    schema_version=chunk.schema_version,
                )
                if replace:
                    session.add(row)
                else:
                    existing = session.get(ChunkRow, chunk.chunk_id)
                    if existing is None:
                        session.add(row)
                    else:
                        existing.section_id = row.section_id
                        existing.heading_norm = row.heading_norm
                        existing.page_start = row.page_start
                        existing.page_end = row.page_end
                        existing.seq = row.seq
                        existing.text = row.text
                        existing.token_count = row.token_count
                        existing.tokenizer = row.tokenizer
                        existing.para_ids = row.para_ids
                        existing.coords = row.coords
        return list(chunks)

    def get_chunks(self, paper_id: str, parser: str | None = None) -> list[Chunk]:
        with self.session() as session:
            query = select(ChunkRow).where(ChunkRow.paper_id == paper_id)
            if parser:
                query = query.where(ChunkRow.parser == parser)
            rows = session.scalars(query.order_by(ChunkRow.seq, ChunkRow.chunk_id)).all()
            output: list[Chunk] = []
            for row in rows:
                try:
                    output.append(Chunk.model_validate({
                        "chunk_id": row.chunk_id,
                        "paper_id": row.paper_id,
                        "parser": row.parser,
                        "section_id": row.section_id,
                        "heading_norm": row.heading_norm,
                        "page_start": row.page_start,
                        "page_end": row.page_end,
                        "seq": row.seq,
                        "text": row.text,
                        "token_count": row.token_count,
                        "tokenizer": row.tokenizer,
                        "para_ids": row.para_ids,
                        "coords": row.coords,
                        "schema_version": row.schema_version,
                    }))
                except Exception as exc:
                    raise StorageError(f"invalid persisted Chunk {row.chunk_id}: {exc}") from exc
            return output

    # ---------- embedding cache ----------
    def get_embeddings(self, texts: Iterable[str], model: str) -> dict[str, np.ndarray]:
        hashes = {_text_sha1(text): text for text in texts}
        if not hashes:
            return {}
        with self.session() as session:
            rows = session.scalars(
                select(EmbeddingRow).where(
                    EmbeddingRow.model == model,
                    EmbeddingRow.text_sha1.in_(list(hashes)),
                )
            ).all()
            return {
                row.text_sha1: np.frombuffer(row.vector, dtype=np.float32).copy()
                for row in rows
            }

    def get_embedding(self, text: str, model: str) -> np.ndarray | None:
        return self.get_embeddings([text], model).get(_text_sha1(text))

    def put_embeddings(self, texts: Sequence[str], vectors: np.ndarray, model: str) -> int:
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2:
            raise ValueError("vectors must be a 2-D array")
        if len(texts) != matrix.shape[0]:
            raise ValueError("text/vector count mismatch")
        if not texts:
            return 0
        dim = int(matrix.shape[1])
        with self.session() as session:
            for text, vector in zip(texts, matrix, strict=False):
                key = _text_sha1(text)
                existing = session.scalar(
                    select(EmbeddingRow).where(
                        EmbeddingRow.model == model,
                        EmbeddingRow.text_sha1 == key,
                    )
                )
                payload = np.asarray(vector, dtype=np.float32).tobytes()
                if existing is None:
                    session.add(
                        EmbeddingRow(
                            text_sha1=key,
                            model=model,
                            dim=dim,
                            vector=payload,
                        )
                    )
                else:
                    existing.dim = dim
                    existing.vector = payload
        return len(texts)

    def save_chunk_embeddings(
        self,
        chunks: Sequence[Chunk],
        vectors: np.ndarray,
        model: str,
    ) -> int:
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or len(chunks) != matrix.shape[0]:
            raise ValueError("chunks/vectors mismatch")
        if not chunks:
            return 0
        dim = int(matrix.shape[1])
        with self.session() as session:
            for chunk, vector in zip(chunks, matrix, strict=False):
                if session.get(ChunkRow, chunk.chunk_id) is None:
                    raise StorageError(f"chunk {chunk.chunk_id} must be saved before its embedding")
                existing = session.scalar(
                    select(ChunkEmbeddingRow).where(
                        ChunkEmbeddingRow.chunk_id == chunk.chunk_id,
                        ChunkEmbeddingRow.model == model,
                    )
                )
                payload = np.asarray(vector, dtype=np.float32).tobytes()
                if existing is None:
                    session.add(
                        ChunkEmbeddingRow(
                            chunk_id=chunk.chunk_id,
                            model=model,
                            dim=dim,
                            vector=payload,
                        )
                    )
                else:
                    existing.dim = dim
                    existing.vector = payload
        return len(chunks)

    def get_chunk_embeddings(self, paper_id: str, model: str) -> list[tuple[str, np.ndarray]]:
        with self.session() as session:
            rows = session.execute(
                select(ChunkEmbeddingRow.chunk_id, ChunkEmbeddingRow.vector)
                .join(ChunkRow, ChunkRow.chunk_id == ChunkEmbeddingRow.chunk_id)
                .where(ChunkRow.paper_id == paper_id, ChunkEmbeddingRow.model == model)
                .order_by(ChunkRow.seq)
            ).all()
            return [
                (chunk_id, np.frombuffer(vector, dtype=np.float32).copy())
                for chunk_id, vector in rows
            ]

    # ---------- stage timings ----------
    def save_timing(self, timing: StageTiming) -> StageTiming:
        if not isinstance(timing, StageTiming):
            raise TypeError("save_timing expects a StageTiming")
        with self.session() as session:
            if session.get(RunRow, timing.run_id) is None:
                session.add(RunRow(run_id=timing.run_id, status="running", config_snapshot={}))
                session.flush()
            self._ensure_paper_row(session, timing.paper_id)
            session.add(
                StageTimingRow(
                    paper_id=timing.paper_id,
                    run_id=timing.run_id,
                    stage=timing.stage,
                    duration_ms=timing.duration_ms,
                    parser=timing.parser,
                    model=timing.model,
                    hardware=timing.hardware,
                )
            )
        return timing

    def get_timings(self, run_id: str | None = None, paper_id: str | None = None) -> list[StageTiming]:
        with self.session() as session:
            query = select(StageTimingRow)
            if run_id:
                query = query.where(StageTimingRow.run_id == run_id)
            if paper_id:
                query = query.where(StageTimingRow.paper_id == paper_id)
            rows = session.scalars(query.order_by(StageTimingRow.id)).all()
            return [
                StageTiming(
                    paper_id=row.paper_id,
                    run_id=row.run_id,
                    stage=row.stage,  # type: ignore[arg-type]
                    duration_ms=row.duration_ms,
                    parser=row.parser,
                    model=row.model,
                    hardware=row.hardware,
                )
                for row in rows
            ]

    # ---------- diagnostics ----------
    def schema_tables(self) -> list[str]:
        return sorted(inspect(self.engine).get_table_names())


__all__ = ["Repo", "StorageError"]
