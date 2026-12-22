"""Machine-readable licence registry access (M1-002).

The registry lives at ``m1/data/licence_registry.yaml``.  Every dataset/paper
without an explicit, evidenced grant is recorded as ``UNKNOWN`` and denied by
default.  Code-repository licences are not treated as data licences.

Public API:
    load_registry(path=None) -> dict[str, DatasetLicence]
    load_paper_registry(path=None) -> list[PaperLicence]
    is_use_permitted(dataset, use) -> bool
    is_paper_pdf_redistribution_permitted(doi=None, arxiv_id=None) -> bool

Use names accepted by :func:`is_use_permitted` are documented in
``PERMITTED_USES``; unknown use names raise ``ValueError`` and unknown dataset
ids raise ``KeyError`` so callers cannot silently bypass the guard.
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGISTRY_PATH = REPO_ROOT / "m1" / "data" / "licence_registry.yaml"

_REDISTRIBUTION_USES = frozenset({"redistribution", "redistribute", "pdf_redistribution"})
_COMMERCIAL_USES = frozenset({"commercial", "commercial_use"})
_DERIVATIVE_USES = frozenset({"derivative", "adaptation", "model_training", "train"})
_RESEARCH_USES = frozenset({"research", "evaluation", "eval", "local_processing", "local_use", "text_mining", "parsing"})
PERMITTED_USES = _REDISTRIBUTION_USES | _COMMERCIAL_USES | _DERIVATIVE_USES | _RESEARCH_USES


class LicenceRegistryError(RuntimeError):
    """Raised when the licence registry is missing, malformed, or ambiguous."""


class DatasetLicence(BaseModel):
    """Validated dataset-level licence entry."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    licence_spdx: str = Field(min_length=1)
    evidence_url: str = Field(min_length=1)
    accessed: date
    commercial_ok: bool | None
    redistribution_ok: bool | None
    derivative_ok: bool | None
    notes: str = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_unknown(self) -> "DatasetLicence":
        unknown = self.licence_spdx.strip().upper() == "UNKNOWN"
        if unknown:
            if self.commercial_ok is not None or self.redistribution_ok is not None or self.derivative_ok is not None:
                raise ValueError(
                    f"{self.id}: UNKNOWN licences must have null permission flags (never guess)"
                )
        else:
            if not all(
                isinstance(v, bool)
                for v in (self.commercial_ok, self.redistribution_ok, self.derivative_ok)
            ):
                raise ValueError(
                    f"{self.id}: known licence {self.licence_spdx!r} requires boolean permission flags"
                )
        if not self.evidence_url.startswith(("http://", "https://")):
            raise ValueError(f"{self.id}: evidence_url must be an http(s) URL")
        return self


class PaperLicence(BaseModel):
    """Validated paper-level licence entry (at least one persistent id)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    licence: str = Field(min_length=1)
    pdf_redistribution_ok: bool
    evidence_url: str = Field(min_length=1)
    accessed: date
    notes: str = ""

    @model_validator(mode="after")
    def _validate_paper(self) -> "PaperLicence":
        if not (self.doi or self.arxiv_id):
            raise ValueError(f"{self.id}: paper entry requires doi or arxiv_id")
        if self.licence.strip().upper() == "UNKNOWN" and self.pdf_redistribution_ok:
            raise ValueError(f"{self.id}: UNKNOWN licence cannot permit PDF redistribution")
        if not self.evidence_url.startswith(("http://", "https://")):
            raise ValueError(f"{self.id}: evidence_url must be an http(s) URL")
        return self


class LicenceRegistryDocument(BaseModel):
    """Root YAML document."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    datasets: list[DatasetLicence]
    papers: list[PaperLicence] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_ids(self) -> "LicenceRegistryDocument":
        ds_ids = [d.id for d in self.datasets]
        if len(ds_ids) != len(set(ds_ids)):
            raise ValueError("duplicate dataset id in licence registry")
        paper_ids = [p.id for p in self.papers]
        if len(paper_ids) != len(set(paper_ids)):
            raise ValueError("duplicate paper id in licence registry")
        return self


@lru_cache(maxsize=8)
def _load_document_cached(path_str: str) -> LicenceRegistryDocument:
    path = Path(path_str)
    if not path.exists():
        raise LicenceRegistryError(f"Licence registry not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise LicenceRegistryError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise LicenceRegistryError(f"Licence registry root must be a mapping: {path}")
    try:
        doc = LicenceRegistryDocument.model_validate(raw)
    except ValidationError as exc:
        raise LicenceRegistryError(f"Invalid licence registry {path}: {exc}") from exc
    return doc


def load_registry_document(path: str | Path | None = None) -> LicenceRegistryDocument:
    """Load and validate the full registry document (datasets + papers)."""
    resolved = Path(path).resolve() if path is not None else DEFAULT_REGISTRY_PATH.resolve()
    return _load_document_cached(str(resolved))


def load_registry(path: str | Path | None = None) -> dict[str, DatasetLicence]:
    """Return validated dataset entries keyed by lower-case dataset id."""
    doc = load_registry_document(path)
    return {d.id: d for d in doc.datasets}


def load_paper_registry(path: str | Path | None = None) -> list[PaperLicence]:
    """Return validated paper-level licence entries."""
    return list(load_registry_document(path).papers)


def get_dataset_licence(dataset: str, registry: dict[str, DatasetLicence] | None = None) -> DatasetLicence:
    """Look up one dataset entry (case-insensitive); raise ``KeyError`` if absent."""
    reg = registry if registry is not None else load_registry()
    key = dataset.strip().lower()
    if key not in reg:
        raise KeyError(f"Dataset {dataset!r} is not in the licence registry")
    return reg[key]


def _permitted(record: DatasetLicence, use: str) -> bool:
    use_norm = use.strip().lower()
    if use_norm not in PERMITTED_USES:
        raise ValueError(f"Unknown use {use!r}; expected one of {sorted(PERMITTED_USES)}")
    if record.licence_spdx.strip().upper() == "UNKNOWN":
        return False
    if use_norm in _REDISTRIBUTION_USES:
        return record.redistribution_ok is True
    if use_norm in _COMMERCIAL_USES:
        return record.commercial_ok is True
    if use_norm in _DERIVATIVE_USES:
        return record.derivative_ok is True
    # Research/local uses require a known licence with at least one granted right.
    return any(v is True for v in (record.commercial_ok, record.redistribution_ok, record.derivative_ok))


def is_use_permitted(dataset: str, use: str) -> bool:
    """Return True only when the registry evidence permits ``use`` for ``dataset``.

    Unknown licences always return False.  Missing dataset ids raise ``KeyError``
    and unsupported use names raise ``ValueError``.
    """
    return _permitted(get_dataset_licence(dataset), use)


def find_paper(
    doi: str | None = None,
    arxiv_id: str | None = None,
    papers: list[PaperLicence] | None = None,
) -> PaperLicence | None:
    """Find a paper entry by DOI or arXiv id (case-insensitive, versions ignored)."""
    entries = papers if papers is not None else load_paper_registry()
    if doi:
        doi_norm = doi.strip().lower()
        for p in entries:
            if p.doi and p.doi.strip().lower() == doi_norm:
                return p
    if arxiv_id:
        want = arxiv_id.strip().lower().split("v")[0]
        for p in entries:
            if p.arxiv_id and p.arxiv_id.strip().lower().split("v")[0] == want:
                return p
    return None


def is_paper_pdf_redistribution_permitted(doi: str | None = None, arxiv_id: str | None = None) -> bool:
    """Return True only if the paper entry explicitly permits PDF redistribution."""
    if not doi and not arxiv_id:
        raise ValueError("provide doi or arxiv_id")
    paper = find_paper(doi=doi, arxiv_id=arxiv_id)
    if paper is None:
        return False
    return paper.pdf_redistribution_ok is True and paper.licence.strip().upper() != "UNKNOWN"
