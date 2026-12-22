"""M2 search endpoint backed by Semantic Scholar with deduplication (M2-063)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from csmc07.retrieval.dedup import deduplicate
from csmc07.schemas import PaperRecord

logger = logging.getLogger(__name__)

router = APIRouter(tags=["search"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=50)
    year_min: int | None = Field(default=None, ge=1800, le=2200)
    year_max: int | None = Field(default=None, ge=1800, le=2200)


class SearchResponse(BaseModel):
    results: list[PaperRecord] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


@router.post("/search", response_model=SearchResponse)
def search_papers(body: SearchRequest, request: Request):
    """Search Semantic Scholar, deduplicate records deterministically and persist them."""
    settings = request.app.state.settings
    repo = request.app.state.repo
    if body.year_min is not None and body.year_max is not None and body.year_min > body.year_max:
        from csmc07.api.errors import APIError

        raise APIError(422, "INVALID_YEAR_RANGE", "year_min must be <= year_max")

    factory = request.app.state.search_provider_factory
    provider = factory(settings)
    records = provider.search(
        body.query,
        limit=body.limit,
        year_min=body.year_min,
        year_max=body.year_max,
    )
    deduped, merge_events = deduplicate(records)
    for record in deduped:
        repo.upsert_paper(record)
    if merge_events:
        repo.save_merge_events(merge_events, run_id=None)
    errors: list[str] = list(getattr(provider, "last_errors", []) or [])
    return SearchResponse(results=deduped, errors=errors)


__all__: list[str] = ["router", "SearchRequest", "SearchResponse"]
