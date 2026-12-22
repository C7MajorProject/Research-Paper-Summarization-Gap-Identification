"""Tests for the lazy embedding service and cache (M2-047)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from csmc07.analysis.embeddings import (
    EmbeddingError,
    EmbeddingService,
    SentenceTransformerEmbedder,
    embed,
    get_embedder,
    loaded_models,
    reset_embedders,
)
from csmc07.config import Settings
from csmc07.storage import Repo


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        embedding_batch_size=2,
        paths={
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "cache": str(tmp_path / "data" / "cache"),
            "parsed_cache": str(tmp_path / "data" / "cache" / "parsed"),
            "tei_cache": str(tmp_path / "data" / "cache" / "tei"),
            "s2_cache": str(tmp_path / "data" / "cache" / "s2"),
            "db": str(tmp_path / "data" / "csmc07.sqlite"),
        },
    )


@pytest.fixture()
def repo(tmp_path: Path):
    r = Repo(_settings(tmp_path), database_url="sqlite://")
    yield r
    r.close()


class CountingEmbedder:
    def __init__(self, name: str = "fake-model", dim: int = 3) -> None:
        self.name = name
        self._dim = dim
        self.calls: list[list[str]] = []

    @property
    def dim(self) -> int:
        return self._dim

    def encode(self, texts):
        batch = list(texts)
        self.calls.append(batch)
        rows = []
        for text in batch:
            base = float(sum(ord(ch) for ch in text) % 17)
            rows.append([base, base + 1.0, base + 2.0][: self._dim])
        return np.asarray(rows, dtype=np.float32)


def test_cache_miss_then_hit_preserves_order_and_duplicates(repo: Repo):
    embedder = CountingEmbedder()
    service = EmbeddingService(embedder, repo, batch_size=2)
    texts = ["beta", "alpha", "beta", "gamma"]
    first = service.embed(texts)
    assert first.shape == (4, 3)
    assert first.dtype == np.float32
    assert [len(c) for c in embedder.calls] == [2, 1]  # unique missing texts, batch_size=2
    assert embedder.calls[0] == ["beta", "alpha"]
    assert embedder.calls[1] == ["gamma"]
    # duplicate input reuses the unique vector
    assert np.allclose(first[0], first[2])
    # second call is fully served from the persistence cache
    calls_before = len(embedder.calls)
    second = service.embed(texts)
    assert len(embedder.calls) == calls_before
    assert np.allclose(first, second)
    # a brand new service with a new embedder instance and same model name hits the cache
    embedder2 = CountingEmbedder(name="fake-model")
    service2 = EmbeddingService(embedder2, repo, batch_size=2)
    third = service2.embed(texts)
    assert embedder2.calls == []
    assert np.allclose(first, third)
    # only the new text is computed
    fourth = service2.embed(["alpha", "delta"])
    assert embedder2.calls == [["delta"]]
    assert np.allclose(fourth[0], first[1])


def test_cache_is_keyed_by_model_name(repo: Repo):
    a = CountingEmbedder(name="model-a")
    b = CountingEmbedder(name="model-b")
    va = EmbeddingService(a, repo).embed(["same text"])
    vb = EmbeddingService(b, repo).embed(["same text"])
    assert len(a.calls) == 1 and len(b.calls) == 1
    assert np.allclose(va, vb)
    assert repo.table_counts()["embeddings"] == 2
    assert repo.get_embedding("same text", "model-a") is not None
    assert repo.get_embedding("same text", "model-b") is not None


def test_use_cache_false_bypasses_cache(repo: Repo):
    embedder = CountingEmbedder()
    service = EmbeddingService(embedder, repo)
    service.embed(["x"])
    assert len(embedder.calls) == 1
    service.embed(["x"])
    assert len(embedder.calls) == 1
    service.embed(["x"], use_cache=False)
    assert len(embedder.calls) == 2


def test_empty_and_invalid_inputs(repo: Repo):
    embedder = CountingEmbedder()
    service = EmbeddingService(embedder, repo)
    empty = service.embed([])
    assert empty.shape == (0, 0) and embedder.calls == []
    with pytest.raises(TypeError):
        service.embed(["ok", 3])  # type: ignore[list-item]
    assert embedder.calls == []


def test_bad_embedder_output_raises(repo: Repo):
    class BadShape:
        name = "bad"

        def encode(self, texts):
            return np.zeros((len(texts), 2, 2), dtype=np.float32)

    with pytest.raises(EmbeddingError):
        EmbeddingService(BadShape(), repo).embed(["x"])

    class Mismatch:
        name = "mismatch"

        def encode(self, texts):
            return np.zeros((1, 2), dtype=np.float32)

    with pytest.raises(EmbeddingError):
        EmbeddingService(Mismatch(), repo).embed(["a", "b"])


class FakeSentenceTransformer:
    def __init__(self, dim: int = 4, fail: bool = False) -> None:
        self.dim = dim
        self.fail = fail
        self.loaded = True
        self.encode_calls = 0

    def get_sentence_embedding_dimension(self) -> int:
        return self.dim

    def encode(self, texts, **kwargs):
        self.encode_calls += 1
        if self.fail:
            raise RuntimeError("model exploded")
        assert kwargs["convert_to_numpy"] is True
        assert kwargs["show_progress_bar"] is False
        rows = [[float(i + j) for j in range(self.dim)] for i, _ in enumerate(texts)]
        return np.asarray(rows, dtype=np.float32)


def test_sentence_transformer_adapter_lazy_and_shape_checks():
    injected = FakeSentenceTransformer(dim=4)
    adapter = SentenceTransformerEmbedder("fake-st", model=injected, batch_size=5)
    assert adapter.is_loaded is True
    assert adapter.name == "fake-st"
    assert adapter.dim == 4
    vectors = adapter.encode(["a", "b"])
    assert vectors.shape == (2, 4)
    assert injected.encode_calls == 1
    assert adapter.encode([]).shape == (0, 0)
    # no injected model => stays lazy, does not import/load until used
    lazy = SentenceTransformerEmbedder("sentence-transformers/all-MiniLM-L6-v2")
    assert lazy.is_loaded is False
    with pytest.raises(EmbeddingError):
        SentenceTransformerEmbedder("x", model=FakeSentenceTransformer(fail=True)).encode(["a"])


def test_sentence_transformer_adapter_rejects_bad_vectors():
    class NaNModel(FakeSentenceTransformer):
        def encode(self, texts, **kwargs):
            return np.full((len(texts), 3), np.nan, dtype=np.float32)

    class WrongShape(FakeSentenceTransformer):
        def encode(self, texts, **kwargs):
            return np.zeros((1, 3), dtype=np.float32)

    with pytest.raises(EmbeddingError):
        SentenceTransformerEmbedder("nan", model=NaNModel()).encode(["a"])
    with pytest.raises(EmbeddingError):
        SentenceTransformerEmbedder("shape", model=WrongShape()).encode(["a", "b"])


def test_get_embedder_singleton_reset_and_loaded_models(tmp_path: Path):
    reset_embedders()
    try:
        s = _settings(tmp_path)
        repo = Repo(s, database_url="sqlite://")
        model = FakeSentenceTransformer(dim=4)
        service = get_embedder("all-MiniLM-L6-v2", settings=s, repo=repo, model=model)
        assert isinstance(service, EmbeddingService)
        assert service.name == "all-MiniLM-L6-v2"
        # same key returns the exact same service
        again = get_embedder("all-MiniLM-L6-v2", settings=s, repo=repo, model=model)
        assert again is service
        assert loaded_models() == ["all-MiniLM-L6-v2"]
        vectors = service.embed(["hello"])
        assert vectors.shape == (1, 4)
        assert model.encode_calls == 1
        assert "all-MiniLM-L6-v2" in loaded_models()
        vectors2 = embed(["hello"], "all-MiniLM-L6-v2", settings=s, repo=repo, model=model)
        assert np.allclose(vectors, vectors2)
        assert model.encode_calls == 1
        reset_embedders()
        assert loaded_models() == []
        repo.close()
    finally:
        reset_embedders()
