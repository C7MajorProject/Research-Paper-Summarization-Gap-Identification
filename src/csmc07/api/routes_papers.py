"""M2 paper endpoints: upload, fetch-pdf, parse, analyze and links (M2-063)."""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, File, Request, UploadFile
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile as StarletteUploadFile

from csmc07.api.errors import APIError
from csmc07.ingestion.store import link_pdf
from csmc07.ingestion.validate import ingest_pdf
from csmc07.parsing.router import ParserRouter
from csmc07.pipeline import merge_parsed_metadata
from csmc07.schemas import (
    IngestResult,
    PaperAnalysis,
    PaperLinks,
    PaperRecord,
    ParsedPaper,
    utcnow,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["papers"])

_PAPER_ID_RE = re.compile(r"^p_[0-9a-f]{12}$")


def _state(request: Request):
    return request.app.state.settings, request.app.state.repo


def _require_paper_id(paper_id: str) -> str:
    if not _PAPER_ID_RE.match(paper_id or ""):
        raise APIError(404, "PAPER_NOT_FOUND", f"unknown paper_id: {paper_id!r}", paper_id=paper_id)
    return paper_id


def _local_pdf(settings, repo, paper_id: str) -> Path | None:
    stored = repo.get_pdf(paper_id)
    if stored and stored.get("path"):
        candidate = Path(str(stored["path"]))
        if candidate.is_file():
            return candidate
    candidate = settings.pdfs_dir / f"{paper_id}.pdf"
    return candidate if candidate.is_file() else None


async def _read_upload_limited(file: UploadFile, max_bytes: int) -> bytes:
    # Read one byte beyond the limit so ingest_pdf can report TOO_LARGE without
    # buffering an unbounded upload.
    data = await file.read(max_bytes + 1)
    await file.close()
    return bytes(data)


class FetchPdfRequest(BaseModel):
    paper_id: str = Field(min_length=1)


class ParseRequest(BaseModel):
    parser: Literal["auto", "grobid", "pymupdf"] = "auto"
    force: bool = False


class AnalyzeRequest(BaseModel):
    summarizers: list[str] = Field(default_factory=list)


@router.post("/papers/upload", response_model=list[IngestResult])
async def upload_papers(
    request: Request,
    files: list[UploadFile] | None = File(default=None, alias="files[]"),
):
    """Validate and store one or more uploaded PDFs; per-file errors stay in the list."""
    settings, repo = _state(request)
    selected: list[Any] = list(files or [])
    if not selected:
        # Accept the plain ``files`` field as a compatibility alias.
        form = await request.form()
        selected = [
            value
            for key, value in form.multi_items()
            if key in {"files", "files[]"} and isinstance(value, StarletteUploadFile)
        ]
    if not selected:
        raise APIError(400, "NO_FILES", "at least one PDF file is required in multipart field 'files[]'")

    max_bytes = int(settings.max_pdf_mb * 1024 * 1024)
    results: list[IngestResult] = []
    for upload in selected:
        filename = upload.filename or "upload.pdf"
        data = await _read_upload_limited(upload, max_bytes)
        result = ingest_pdf(data, filename=filename, settings=settings)
        if result.ok:
            existing = repo.get_paper(result.paper_id)
            if existing is None:
                repo.upsert_paper(
                    PaperRecord(
                        paper_id=result.paper_id,
                        title=Path(filename).stem or result.paper_id,
                        provider="upload",
                        retrieved_at=utcnow(),
                        pdf_url=None,
                    )
                )
            repo.save_pdf(result)
        results.append(result)
    return results


@router.post("/papers/fetch-pdf", response_model=IngestResult)
def fetch_paper_pdf(body: FetchPdfRequest, request: Request):
    """Fetch an open-access PDF for a known paper, respecting the licence guard."""
    settings, repo = _state(request)
    paper_id = _require_paper_id(body.paper_id)
    record = repo.get_paper(paper_id)
    if record is None:
        raise APIError(404, "PAPER_NOT_FOUND", f"unknown paper_id: {paper_id}", paper_id=paper_id)
    if not record.pdf_url:
        raise APIError(
            400,
            "NO_PDF_URL",
            "paper record has no pdf_url; PDF fetching is only attempted for records with an open-access PDF URL",
            paper_id=paper_id,
        )
    fetch_fn = request.app.state.fetch_pdf_fn
    result = fetch_fn(record, settings)
    if result.ok:
        if result.paper_id != paper_id:
            result = link_pdf(paper_id, result, settings)
        if result.ok:
            repo.save_pdf(result)
    return result


@router.post("/papers/{paper_id}/parse", response_model=ParsedPaper)
def parse_paper(paper_id: str, request: Request, body: ParseRequest | None = None):
    """Parse a stored PDF using the router (auto/grobid/pymupdf) and persist it."""
    settings, repo = _state(request)
    paper_id = _require_paper_id(paper_id)
    body = body or ParseRequest()
    record = repo.get_paper(paper_id)
    pdf_path = _local_pdf(settings, repo, paper_id)
    if record is None and pdf_path is None:
        raise APIError(404, "PAPER_NOT_FOUND", f"unknown paper_id: {paper_id}", paper_id=paper_id)
    if pdf_path is None:
        raise APIError(404, "PDF_NOT_FOUND", "no stored PDF for this paper", paper_id=paper_id)

    router_impl = ParserRouter(settings=settings)
    try:
        parsed = router_impl.parse(
            str(pdf_path),
            paper_id,
            prefer=body.parser,
            force=body.force,
        )
    except Exception as exc:  # defensive: router should return a failed ParsedPaper
        logger.exception("parse raised for %s", paper_id)
        raise APIError(
            500,
            "PARSE_ERROR",
            f"parser raised {type(exc).__name__}: {exc}",
            paper_id=paper_id,
        ) from exc

    try:
        repo.save_parsed(parsed)
    except Exception as exc:
        logger.exception("failed saving parsed paper %s", paper_id)
        raise APIError(
            500,
            "STORAGE_ERROR",
            f"could not persist parsed paper: {type(exc).__name__}: {exc}",
            paper_id=paper_id,
        ) from exc

    if parsed.parser.status == "failed":
        detail = "; ".join(parsed.parser.errors or ["unknown parser failure"])
        raise APIError(422, "PARSE_FAILED", f"parsing failed: {detail}", paper_id=paper_id)

    if record is None:
        record = PaperRecord(
            paper_id=paper_id,
            title=parsed.metadata.title or paper_id,
            provider="upload",
            retrieved_at=utcnow(),
        )
    merged = merge_parsed_metadata(record, parsed)
    repo.upsert_paper(merged)
    return parsed


@router.get("/papers/{paper_id}/links", response_model=PaperLinks)
def get_paper_links(paper_id: str, request: Request):
    """Return persisted related-paper links for a paper."""
    _, repo = _state(request)
    paper_id = _require_paper_id(paper_id)
    if repo.get_paper(paper_id) is None:
        raise APIError(404, "PAPER_NOT_FOUND", f"unknown paper_id: {paper_id}", paper_id=paper_id)
    links = repo.get_links(paper_id)
    if links is None:
        raise APIError(
            404,
            "LINKS_NOT_FOUND",
            "no related-paper links have been computed for this paper",
            paper_id=paper_id,
        )
    return links


@router.post("/papers/{paper_id}/analyze", response_model=PaperAnalysis)
def analyze_paper(paper_id: str, request: Request, body: AnalyzeRequest | None = None):
    """Return persisted parse/status analysis; gap/summary engines are optional/not built.

    The optional M2-060/M2-061 gap-engine bridge and M3 summarizers are not
    implemented.  No gaps or summaries are fabricated: requesting summaries or
    configuring the gap engine without a bridge produces a structured 501.
    """
    settings, repo = _state(request)
    paper_id = _require_paper_id(paper_id)
    body = body or AnalyzeRequest()
    record = repo.get_paper(paper_id)
    if record is None:
        raise APIError(404, "PAPER_NOT_FOUND", f"unknown paper_id: {paper_id}", paper_id=paper_id)
    parsed = repo.get_parsed(paper_id)
    if parsed is None:
        raise APIError(
            404,
            "PARSED_PAPER_NOT_FOUND",
            "paper has not been parsed yet",
            paper_id=paper_id,
        )
    if body.summarizers:
        raise APIError(
            501,
            "SUMMARIZERS_NOT_IMPLEMENTED",
            "summarizer execution requires M3 models, which are not implemented; no summary was fabricated",
            paper_id=paper_id,
        )
    if settings.run_gap_engine:
        raise APIError(
            501,
            "GAP_ENGINE_NOT_IMPLEMENTED",
            "run_gap_engine=true requires the optional M2-060/M2-061 analysis bridge, which is not implemented",
            paper_id=paper_id,
        )
    analysis = PaperAnalysis(
        paper=record,
        parsed_status=parsed.parser,
        gap_analysis=None,
        summaries=[],
        errors=[
            "GAP_ANALYSIS_UNAVAILABLE: optional M2-060 gap-engine bridge is not implemented; "
            "returning parse/status metadata only"
        ],
    )
    repo.save_analysis(analysis)
    return analysis


__all__ = ["router"]
