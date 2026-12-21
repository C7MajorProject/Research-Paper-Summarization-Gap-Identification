"""FastAPI application factory for M2 (M2-063).

Run locally with::

    uvicorn csmc07.api.main:app --host 127.0.0.1 --port 8000

The module-level ``app`` is created lazily (PEP 562) so importing the module in
tests or the OpenAPI exporter does not create a database as a side effect.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from csmc07.analysis.embeddings import loaded_models
from csmc07.api.errors import install_error_handlers
from csmc07.api.routes_batch import router as batch_router
from csmc07.api.routes_legacy import router as legacy_router
from csmc07.api.routes_papers import router as papers_router
from csmc07.api.routes_search import router as search_router
from csmc07.config import Settings, get_settings
from csmc07.parsing.grobid import GrobidClient
from csmc07.retrieval.pdf_fetch import fetch_pdf as default_fetch_pdf
from csmc07.retrieval.semantic_scholar import SemanticScholarProvider
from csmc07.storage.repo import Repo

logger = logging.getLogger(__name__)


def _default_search_factory(settings: Settings):
    return SemanticScholarProvider(settings=settings)


def _default_grobid_check(settings: Settings) -> bool:
    try:
        client = GrobidClient(
            settings=settings,
            timeout_s=min(2.0, float(settings.grobid_timeout_s)),
            max_retries=0,
        )
        return bool(client.is_alive())
    except Exception:  # pragma: no cover - health must never fail on GROBID outage
        logger.warning("GROBID health check failed", exc_info=True)
        return False


def create_app(
    *,
    settings: Settings | None = None,
    repo: Repo | None = None,
    search_provider_factory: Callable[[Settings], Any] | None = None,
    fetch_pdf_fn: Callable[..., Any] | None = None,
    grobid_check: Callable[[Settings], bool] | None = None,
    embedder: Any | None = None,
) -> FastAPI:
    """Build a configured API app; dependencies can be injected for tests."""
    s = settings or get_settings()
    store = repo or Repo(s)
    application = FastAPI(
        title="CSM-C07 M2 API",
        version="0.1.0",
        description=(
            "M2 PDF parsing, storage, chunking/embedding, related-paper retrieval and "
            "batch pipeline endpoints. Optional M2-060/M2-061 analysis and M3 summarizers "
            "are not implemented and report structured 501 errors."
        ),
    )
    origins = list(s.api_cors_origins or [])
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.state.settings = s
    application.state.repo = store
    application.state.search_provider_factory = search_provider_factory or _default_search_factory
    application.state.fetch_pdf_fn = fetch_pdf_fn or default_fetch_pdf
    application.state.grobid_check = grobid_check or _default_grobid_check
    application.state.embedder = embedder

    install_error_handlers(application)
    application.include_router(papers_router)
    application.include_router(search_router)
    application.include_router(batch_router)
    application.include_router(legacy_router)

    @application.get("/health", tags=["health"])
    def health(request: Request) -> dict[str, Any]:
        """Report API health, GROBID reachability and lazy-loaded embedding models."""
        current = request.app.state.settings
        try:
            grobid_ok = bool(request.app.state.grobid_check(current))
        except Exception:  # pragma: no cover - defensive
            logger.warning("GROBID health check raised", exc_info=True)
            grobid_ok = False
        return {
            "status": "ok",
            "grobid": grobid_ok,
            "models_loaded": loaded_models(),
        }

    return application


def __getattr__(name: str) -> Any:
    if name == "app":
        return create_app()
    raise AttributeError(name)


__all__ = ["create_app"]
