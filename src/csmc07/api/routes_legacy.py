"""Legacy-compatible endpoint (M2-063 / optional M2-061 bridge).

The legacy sample-JSON shape requires ``to_legacy(GapAnalysis)`` from the
optional M2-061 bridge and a gap analysis engine from M2-060.  Neither is
implemented in M2, so this endpoint validates uploads and returns an explicit
structured 501 rather than fabricating an analysis payload.
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, File, Request, UploadFile
from starlette.datastructures import UploadFile as StarletteUploadFile

from csmc07.api.errors import APIError
from csmc07.ingestion.validate import ingest_pdf
from csmc07.schemas import PaperRecord, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(tags=["legacy"])


@router.post("/api/v0/analyze")
async def legacy_analyze(
    request: Request,
    file: UploadFile | None = File(default=None),
):
    """Validate a single PDF upload, then report the missing legacy bridge honestly."""
    settings, repo = request.app.state.settings, request.app.state.repo
    upload = file
    if upload is None:
        form = await request.form()
        for key, value in form.multi_items():
            if key in {"file", "files", "files[]"} and isinstance(value, StarletteUploadFile):
                upload = value
                break
    if upload is None:
        raise APIError(400, "NO_FILES", "a single PDF file is required in multipart field 'file'")

    max_bytes = int(settings.max_pdf_mb * 1024 * 1024)
    data = await upload.read(max_bytes + 1)
    await upload.close()
    filename = upload.filename or "upload.pdf"
    result = ingest_pdf(data, filename=filename, settings=settings)
    if not result.ok:
        raise APIError(
            422,
            "INVALID_PDF",
            f"uploaded file is not a valid PDF: {result.error}",
            paper_id=result.paper_id if result.sha256 else None,
        )
    existing = repo.get_paper(result.paper_id)
    if existing is None:
        repo.upsert_paper(
            PaperRecord(
                paper_id=result.paper_id,
                title=Path(filename).stem or result.paper_id,
                provider="upload",
                retrieved_at=utcnow(),
            )
        )
    repo.save_pdf(result)
    raise APIError(
        501,
        "LEGACY_ANALYZER_UNAVAILABLE",
        "POST /api/v0/analyze requires the optional M2-060 gap engine and M2-061 "
        "legacy converter, which are not implemented in M2; no legacy analysis payload was fabricated",
        paper_id=result.paper_id,
    )


__all__ = ["router"]
