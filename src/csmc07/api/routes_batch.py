"""M2 background batch endpoints (M2-063)."""
from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from csmc07.api.errors import APIError
from csmc07.pipeline import (
    BatchOptions,
    PaperInput,
    PipelineConfigError,
    batch_result_to_json,
    run_batch,
)
from csmc07.schemas import BatchResult

logger = logging.getLogger(__name__)

router = APIRouter(tags=["batch"])


class BatchRequest(BaseModel):
    paper_ids: list[str] = Field(min_length=1, max_length=200)
    options: dict[str, Any] = Field(default_factory=dict)


class BatchAccepted(BaseModel):
    run_id: str


def _parse_options(raw: dict[str, Any], settings) -> BatchOptions:
    try:
        options = BatchOptions(**raw)
    except TypeError as exc:
        raise APIError(422, "INVALID_OPTIONS", str(exc)) from exc
    if options.run_gap_engine:
        raise APIError(
            501,
            "GAP_ENGINE_NOT_IMPLEMENTED",
            "run_gap_engine=true requires the optional M2-060/M2-061 analysis bridge, which is not implemented",
        )
    if options.summarizers:
        raise APIError(
            501,
            "SUMMARIZERS_NOT_IMPLEMENTED",
            "summarizers require M3 models, which are not implemented",
        )
    try:
        return options.resolved(settings)
    except (PipelineConfigError, TypeError, ValueError) as exc:
        raise APIError(422, "INVALID_OPTIONS", str(exc)) from exc


def _execute_batch(
    run_id: str,
    paper_ids: list[str],
    options: BatchOptions,
    app_state: Any,
) -> None:
    settings = app_state.settings
    repo = app_state.repo
    try:
        run_batch(
            [PaperInput(paper_id=pid) for pid in paper_ids],
            options,
            settings=settings,
            repo=repo,
            run_id=run_id,
            fetch_pdf_fn=app_state.fetch_pdf_fn,
            embedder=app_state.embedder,
        )
    except Exception as exc:
        logger.exception("background batch %s failed", run_id)
        try:
            repo.fail_run(run_id, f"{type(exc).__name__}: {exc}")
        except Exception:
            logger.exception("could not mark batch %s failed", run_id)


@router.post("/batch", status_code=202, response_model=BatchAccepted)
def start_batch(body: BatchRequest, background: BackgroundTasks, request: Request):
    """Queue a batch; per-paper failures are reported inside the run result."""
    settings = request.app.state.settings
    repo = request.app.state.repo
    options = _parse_options(body.options, settings)
    run_id = uuid.uuid4().hex
    repo.create_run(
        run_id,
        {
            "paper_ids": list(body.paper_ids),
            "options": asdict(options),
            "pipeline_version": "m2-1",
        },
    )
    background.add_task(_execute_batch, run_id, list(body.paper_ids), options, request.app.state)
    return BatchAccepted(run_id=run_id)


@router.get("/batch/{run_id}")
def get_batch(run_id: str, request: Request):
    """Return run status plus the serialized BatchResult once finished."""
    repo = request.app.state.repo
    run = repo.get_run(run_id)
    if run is None:
        raise APIError(404, "RUN_NOT_FOUND", f"unknown run_id: {run_id}")
    return run


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value) or "run"


def _render_markdown(run: dict[str, Any]) -> str:
    result = BatchResult.model_validate(run["result"])
    lines: list[str] = []
    lines.append(f"# CSM-C07 M2 Batch Report — {result.run_id}")
    lines.append("")
    lines.append(f"- status: `{run['status']}`")
    lines.append(f"- succeeded: {len(result.papers)}")
    lines.append(f"- failed: {len(result.failures)}")
    lines.append(f"- created_at: {run.get('created_at')}")
    lines.append(f"- finished_at: {run.get('finished_at')}")
    lines.append("")
    if result.papers:
        lines.append("## Papers")
        lines.append("")
        for analysis in result.papers:
            paper = analysis.paper
            lines.append(f"### {paper.title or paper.paper_id}")
            lines.append("")
            lines.append(f"- paper_id: `{paper.paper_id}`")
            lines.append(f"- provider: `{paper.provider}`")
            if paper.doi:
                lines.append(f"- doi: `{paper.doi}`")
            lines.append(f"- parser: `{analysis.parsed_status.name}` ({analysis.parsed_status.status})")
            lines.append(
                "- gap_analysis: "
                + ("present" if analysis.gap_analysis is not None else "not produced (optional M2-060 bridge absent)")
            )
            lines.append(f"- summaries: {len(analysis.summaries)}")
            if analysis.errors:
                lines.append("- errors:")
                for error in analysis.errors:
                    lines.append(f"  - {error}")
            lines.append("")
    if result.failures:
        lines.append("## Failures")
        lines.append("")
        for paper_id, error in result.failures.items():
            lines.append(f"- `{paper_id}`: {error}")
        lines.append("")
    lines.append("## Configuration")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(result.config_snapshot, indent=2, ensure_ascii=False, default=str))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


@router.get("/batch/{run_id}/export")
def export_batch(run_id: str, request: Request, format: str = "json"):
    """Export a finished batch as JSON or Markdown."""
    repo = request.app.state.repo
    if format not in {"json", "md"}:
        raise APIError(400, "INVALID_FORMAT", "format must be 'json' or 'md'")
    run = repo.get_run(run_id)
    if run is None:
        raise APIError(404, "RUN_NOT_FOUND", f"unknown run_id: {run_id}")
    if run["status"] != "completed" or not run.get("result"):
        raise APIError(
            409,
            "RUN_NOT_FINISHED",
            f"run is not completed (status={run['status']})",
        )
    filename = _safe_filename(run_id)
    if format == "json":
        result = BatchResult.model_validate(run["result"])
        content = batch_result_to_json(result)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="batch_{filename}.json"'},
        )
    content = _render_markdown(run)
    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="batch_{filename}.md"'},
    )


__all__ = ["router", "BatchRequest", "BatchAccepted"]
