"""Configuration loading: YAML file + environment variables (no secrets in git)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SETTINGS_PATH = REPO_ROOT / "config" / "settings.yaml"


class ConfigError(RuntimeError):
    """Raised when configuration is missing or invalid."""


class ParserQuality(BaseModel):
    min_sections: int = 3
    min_chars: int = 3000


class PathSettings(BaseModel):
    data: str = "data"
    cache: str = "data/cache"
    results: str = "results"
    pdfs: str = "data/pdfs"
    parsed_cache: str = "data/cache/parsed"
    tei_cache: str = "data/cache/tei"
    s2_cache: str = "data/cache/s2"
    db: str = "data/csmc07.sqlite"

    def resolved(self, value: str) -> Path:
        p = Path(value)
        return p if p.is_absolute() else REPO_ROOT / p


class Settings(BaseModel):
    grobid_url: str = "http://localhost:8070"
    grobid_timeout_s: int = 120
    s2_api_key: str | None = None
    semantic_scholar_base_url: str = "https://api.semanticscholar.org/graph/v1"
    semantic_scholar_timeout_s: int = 30
    semantic_scholar_max_retries: int = 5
    semantic_scholar_cache_ttl_days: int = 7
    semantic_scholar_max_links: int = 500
    max_pdf_mb: float = 50
    contact_email: str = "csm-c07@example.edu"
    parser_quality: ParserQuality = Field(default_factory=ParserQuality)
    paths: PathSettings = Field(default_factory=PathSettings)
    seed: int = 42
    rating_features: list[str] = Field(default_factory=list)
    evaluation_datasets: list[str] = Field(default_factory=list)
    ollama_host: str = "http://localhost:11434"
    # M2-047 chunking / embedding defaults (override per call when needed).
    chunk_tokenizer: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_max_tokens: int = 256
    chunk_overlap: int = 0
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_batch_size: int = 32
    # M2-050: when set, SQLAlchemy uses this URL instead of paths.db.
    database_url: str | None = None
    # M2-062 / M2-063 runtime options.
    batch_max_workers: int = 1
    run_gap_engine: bool = False
    api_cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:8501"]
    )

    @model_validator(mode="after")
    def _validate_m2_options(self) -> Settings:
        if self.chunk_max_tokens <= 0:
            raise ValueError("chunk_max_tokens must be > 0")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_max_tokens:
            raise ValueError("chunk_overlap must satisfy 0 <= overlap < chunk_max_tokens")
        if self.embedding_batch_size <= 0:
            raise ValueError("embedding_batch_size must be > 0")
        if self.batch_max_workers <= 0:
            raise ValueError("batch_max_workers must be > 0")
        return self

    # convenience resolved paths
    @property
    def data_dir(self) -> Path:
        return self.paths.resolved(self.paths.data)

    @property
    def pdfs_dir(self) -> Path:
        return self.paths.resolved(self.paths.pdfs)

    @property
    def parsed_cache_dir(self) -> Path:
        return self.paths.resolved(self.paths.parsed_cache)

    @property
    def tei_cache_dir(self) -> Path:
        return self.paths.resolved(self.paths.tei_cache)

    @property
    def s2_cache_dir(self) -> Path:
        return self.paths.resolved(self.paths.s2_cache)

    @property
    def results_dir(self) -> Path:
        return self.paths.resolved(self.paths.results)

    @property
    def db_path(self) -> Path:
        return self.paths.resolved(self.paths.db)


_ENV_MAP = {
    "SEMANTIC_SCHOLAR_API_KEY": "s2_api_key",
    "CSMC07_GROBID_URL": "grobid_url",
    "CSMC07_CONTACT_EMAIL": "contact_email",
    "CSMC07_MAX_PDF_MB": "max_pdf_mb",
    "CSMC07_SEED": "seed",
    "CSMC07_OLLAMA_HOST": "ollama_host",
    "CSMC07_DATABASE_URL": "database_url",
    "CSMC07_EMBEDDING_MODEL": "embedding_model",
}


def _apply_env_values(raw: dict[str, Any]) -> dict[str, Any]:
    for env_key, field in _ENV_MAP.items():
        val = os.environ.get(env_key)
        if val is None or val == "":
            continue
        if field in ("max_pdf_mb",):
            raw[field] = float(val)
        elif field in ("seed",):
            raw[field] = int(val)
        else:
            raw[field] = val
    data_dir = os.environ.get("CSMC07_DATA_DIR")
    if data_dir:
        raw.setdefault("paths", {})["data"] = data_dir
        raw["paths"].setdefault("cache", str(Path(data_dir) / "cache"))
        raw["paths"].setdefault("pdfs", str(Path(data_dir) / "pdfs"))
        raw["paths"].setdefault("parsed_cache", str(Path(data_dir) / "cache" / "parsed"))
        raw["paths"].setdefault("tei_cache", str(Path(data_dir) / "cache" / "tei"))
        raw["paths"].setdefault("s2_cache", str(Path(data_dir) / "cache" / "s2"))
        raw["paths"].setdefault("db", str(Path(data_dir) / "csmc07.sqlite"))
    results_dir = os.environ.get("CSMC07_RESULTS_DIR")
    if results_dir:
        raw.setdefault("paths", {})["results"] = results_dir
    return raw


def load_settings(path: str | Path | None = None) -> Settings:
    """Load settings from YAML (default ``config/settings.yaml``) + env overrides.

    Raises ``ConfigError`` with a clear message on missing/invalid config.
    """
    cfg_path = Path(path) if path else DEFAULT_SETTINGS_PATH
    raw: dict[str, Any] = {}
    if cfg_path.exists():
        try:
            loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:  # pragma: no cover - defensive
            raise ConfigError(f"Invalid YAML in {cfg_path}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise ConfigError(f"Config root must be a mapping: {cfg_path}")
        raw = loaded
    elif path is not None:
        raise ConfigError(f"Settings file not found: {cfg_path}")
    raw = _apply_env_values(raw)
    try:
        settings = Settings.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"Invalid settings: {exc}") from exc
    if settings.max_pdf_mb <= 0:
        raise ConfigError("max_pdf_mb must be > 0")
    return settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached default settings."""
    return load_settings()
