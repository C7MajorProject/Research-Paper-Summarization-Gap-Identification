"""Lazy embedding service with a SQLite/disk cache (M2-047).

Default model is ``all-MiniLM-L6-v2`` (the existing legacy choice), but any
SentenceTransformer model name can be configured.  Embeddings are cached by
``(sha1(text), model)`` in the ``embeddings`` table.  Loading is lazy and
models are cached per (model, database) pair so importing the package or
starting the API does not load torch.
"""
from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable, Sequence
from typing import Any, Protocol

import numpy as np

from csmc07.config import Settings, get_settings
from csmc07.storage.repo import Repo

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "all-MiniLM-L6-v2"


class EmbeddingError(RuntimeError):
    """Raised when an embedding model cannot be loaded or returns bad data."""


class Embedder(Protocol):
    """Model interface used by :class:`EmbeddingService`."""

    name: str

    @property
    def dim(self) -> int: ...

    def encode(self, texts: Sequence[str]) -> np.ndarray: ...


def _text_sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


class SentenceTransformerEmbedder:
    """Lazy ``sentence_transformers.SentenceTransformer`` adapter."""

    def __init__(
        self,
        name: str = DEFAULT_MODEL,
        *,
        model: Any | None = None,
        batch_size: int = 32,
        device: str = "cpu",
    ) -> None:
        self.name = name
        self._model = model
        self.batch_size = max(1, int(batch_size))
        self.device = device
        self._dim: int | None = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _load(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
        except Exception as exc:  # pragma: no cover - dependency missing
            raise EmbeddingError(
                "sentence-transformers is required for embeddings; install the legacy/embedding extra"
            ) from exc
        try:
            self._model = SentenceTransformer(self.name, device=self.device)
        except Exception as exc:
            raise EmbeddingError(f"cannot load embedding model {self.name!r}: {exc}") from exc
        return self._model

    @property
    def dim(self) -> int:
        if self._dim is not None:
            return self._dim
        model = self._load()
        getter = getattr(model, "get_sentence_embedding_dimension", None)
        if callable(getter):
            value = getter()
            if value:
                self._dim = int(value)
                return self._dim
        probe = np.asarray(
            model.encode(["dimension probe"], convert_to_numpy=True, show_progress_bar=False),
            dtype=np.float32,
        )
        if probe.ndim != 2 or probe.shape[1] <= 0:
            raise EmbeddingError(f"embedding model {self.name!r} returned an invalid shape")
        self._dim = int(probe.shape[1])
        return self._dim

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        model = self._load()
        try:
            vectors = model.encode(
                list(texts),
                convert_to_numpy=True,
                show_progress_bar=False,
                batch_size=self.batch_size,
            )
        except Exception as exc:
            raise EmbeddingError(f"embedding model {self.name!r} failed: {exc}") from exc
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(texts) or matrix.shape[1] <= 0:
            raise EmbeddingError(
                f"embedding model {self.name!r} returned shape {matrix.shape} for {len(texts)} texts"
            )
        if not np.all(np.isfinite(matrix)):
            raise EmbeddingError(f"embedding model {self.name!r} returned non-finite values")
        self._dim = int(matrix.shape[1])
        return matrix


class EmbeddingService:
    """Cache-aware wrapper around an :class:`Embedder`."""

    def __init__(self, embedder: Embedder, repo: Repo, *, batch_size: int = 32) -> None:
        self.embedder = embedder
        self.repo = repo
        self.batch_size = max(1, int(batch_size))

    @property
    def name(self) -> str:
        return self.embedder.name

    @property
    def is_loaded(self) -> bool:
        return bool(getattr(self.embedder, "is_loaded", False))

    def embed(self, texts: Iterable[str], *, use_cache: bool = True) -> np.ndarray:
        """Embed ``texts`` preserving order, using the persistence cache."""
        items = list(texts)
        if not items:
            return np.zeros((0, 0), dtype=np.float32)
        if not all(isinstance(text, str) for text in items):
            raise TypeError("embed() expects an iterable of strings")

        unique = list(dict.fromkeys(items))
        cached: dict[str, np.ndarray] = {}
        if use_cache:
            cached = self.repo.get_embeddings(unique, self.name)

        missing = [text for text in unique if _text_sha1(text) not in cached]
        computed: dict[str, np.ndarray] = {}
        if missing:
            for start in range(0, len(missing), self.batch_size):
                batch = missing[start : start + self.batch_size]
                vectors = self.embedder.encode(batch)
                matrix = np.asarray(vectors, dtype=np.float32)
                if matrix.ndim != 2 or matrix.shape[0] != len(batch) or matrix.shape[1] <= 0:
                    raise EmbeddingError("embedder returned an invalid matrix shape")
                self.repo.put_embeddings(batch, matrix, self.name)
                for text, vector in zip(batch, matrix, strict=False):
                    computed[_text_sha1(text)] = vector

        by_hash = {**cached, **computed}
        output: list[np.ndarray] = []
        for text in items:
            vector = by_hash.get(_text_sha1(text))
            if vector is None:  # pragma: no cover - defensive
                raise EmbeddingError(f"missing embedding after compute for text hash {_text_sha1(text)}")
            output.append(np.asarray(vector, dtype=np.float32))
        return np.stack(output).astype(np.float32, copy=False)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        """Compatibility alias used by callers that treat services as embedders."""
        return self.embed(texts)


_EMBEDDERS: dict[tuple[Any, ...], EmbeddingService] = {}


def get_embedder(
    name: str | None = None,
    *,
    settings: Settings | None = None,
    repo: Repo | None = None,
    model: Any | None = None,
) -> EmbeddingService:
    """Return a lazy cached embedding service for ``name``.

    ``model`` is an injection seam for tests; production callers pass a model
    name and the SentenceTransformer adapter is loaded on first ``embed``.
    """
    s = settings or get_settings()
    model_name = name or s.embedding_model or DEFAULT_MODEL
    key = (
        model_name,
        str(s.database_url or s.db_path),
        id(repo) if repo is not None else None,
        id(model) if model is not None else None,
    )
    service = _EMBEDDERS.get(key)
    if service is None:
        embedder = SentenceTransformerEmbedder(
            model_name,
            model=model,
            batch_size=s.embedding_batch_size,
        )
        store = repo or Repo(s)
        service = EmbeddingService(embedder, store, batch_size=s.embedding_batch_size)
        _EMBEDDERS[key] = service
    return service


def embed(texts: Iterable[str], name: str | None = None, **kwargs: Any) -> np.ndarray:
    """Module-level convenience wrapper around :func:`get_embedder`."""
    return get_embedder(name, **kwargs).embed(texts)


def loaded_models() -> list[str]:
    """Return names of embedding models currently loaded in memory."""
    return sorted({service.name for service in _EMBEDDERS.values() if service.is_loaded})


def reset_embedders() -> None:
    """Clear the singleton cache (tests/reloads)."""
    _EMBEDDERS.clear()


__all__ = [
    "DEFAULT_MODEL",
    "Embedder",
    "EmbeddingError",
    "EmbeddingService",
    "SentenceTransformerEmbedder",
    "embed",
    "get_embedder",
    "loaded_models",
    "reset_embedders",
]
