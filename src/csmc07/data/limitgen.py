"""LimitGen loader, deterministic splits and mapping (M1-007).

LimitGen (``yale-nlp/LimitGen``, arXiv:2507.02694) is used as an optional
external limitation-evaluation supplement.  The dataset is recorded in
``m1/data/licence_registry.yaml`` as CC-BY-4.0 (paper p. 10); the loader still
fails closed through :func:`csmc07.licences.is_use_permitted`.

Local raw files (ignored cache, never committed) are expected at::

    <root>/syn/sections/<category>.json      # 11 category annotation files
    <root>/human/classified_limitations.json # 1,000 human-classified papers

The pinned dataset revision is recorded in each item and in the split manifest.
All splits are deterministic by paper id hash (seed 42); every comment/record
of a paper inherits that paper's split so dev/test paper sets are disjoint.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from csmc07.data import DatasetLicenceError
from csmc07.data.mapping import GAP_CATEGORIES, map_limitgen_label
from csmc07.data.splits import DEFAULT_SEED, Split, assign_half, split_counts, validate_splits
from csmc07.licences import is_use_permitted

DATASET_ID = "yale-nlp/LimitGen"
DEFAULT_REVISION = "b31bf061d6a111245ce97e51792fdcd7e0eb9233"
LICENCE = "CC-BY-4.0"
LICENCE_EVIDENCE_URL = "https://arxiv.org/abs/2507.02694"

SYN_CATEGORIES: tuple[str, ...] = (
    "ablation",
    "analysis",
    "baseline",
    "citation",
    "data",
    "dataset",
    "description",
    "inappropriate",
    "metric",
    "replace",
    "review",
)
HUMAN_CATEGORIES: tuple[str, ...] = (
    "methodology",
    "experimental design",
    "result analysis",
    "literature review",
)
VALID_MAPPED_LABELS: tuple[str, ...] = GAP_CATEGORIES
_WS_RE = re.compile(r"\s+")


def clean_text(value: Any) -> str:
    """Return whitespace-normalised text (collapses newlines/tabs)."""
    if not isinstance(value, str):
        return ""
    return _WS_RE.sub(" ", value).strip()


def ensure_limitgen_permitted(use: str = "evaluation") -> None:
    """Raise :class:`DatasetLicenceError` unless the registry permits ``use``."""
    if not is_use_permitted("limitgen", use):
        raise DatasetLicenceError(
            f"LimitGen use {use!r} is not permitted by m1/data/licence_registry.yaml "
            "(PENDING-EXTERNAL: human must record a known licence permitting this use)."
        )


class SynAnnotation(BaseModel):
    """One LimitGen-Syn category annotation record."""

    model_config = ConfigDict(extra="forbid")

    paper_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    element: str = ""
    ground_truth: str = ""
    source_file: str = Field(min_length=1)

    @field_validator("category")
    @classmethod
    def _known_syn_category(cls, value: str) -> str:
        if value not in SYN_CATEGORIES:
            raise ValueError(f"Unknown LimitGen-Syn category: {value!r}")
        return value


class HumanComment(BaseModel):
    """One LimitGen-Human reviewer limitation comment."""

    model_config = ConfigDict(extra="forbid")

    paper_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    text: str = Field(min_length=1)
    source_file: str = "human/classified_limitations.json"


class SplitManifestRow(BaseModel):
    """One deterministic split-manifest row."""

    model_config = ConfigDict(extra="forbid")

    subset: Literal["syn", "human"]
    source_id: str = Field(min_length=1)
    split: Literal["dev", "test"]
    seed: int = DEFAULT_SEED
    source_revision: str = DEFAULT_REVISION


class LimitGenItem(BaseModel):
    """Normalised external limitation item for evaluation/annotation use."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    source_dataset: Literal["limitgen"] = "limitgen"
    mapped_label: str | None
    mapped_discourse: Literal["limitation"] = "limitation"
    subset: Literal["syn", "human"]
    source_id: str = Field(min_length=1)
    source_category: str = Field(min_length=1)
    split: Literal["dev", "test"]
    mapping_note: str = ""
    source_revision: str = DEFAULT_REVISION
    context: str | None = None
    source_file: str | None = None

    @field_validator("mapped_label")
    @classmethod
    def _known_label(cls, value: str | None) -> str | None:
        if value is not None and value not in VALID_MAPPED_LABELS:
            raise ValueError(f"Unknown mapped label: {value!r}")
        return value


def _read_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"LimitGen annotation file missing: {path}")
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def read_syn_annotations(root: str | Path) -> list[SynAnnotation]:
    """Read ``syn/sections/*.json`` in deterministic category/id order."""
    root_path = Path(root)
    records: list[SynAnnotation] = []
    for category in SYN_CATEGORIES:
        rel = f"syn/sections/{category}.json"
        data = _read_json(root_path / rel)
        if not isinstance(data, dict):
            raise ValueError(f"{rel}: expected a mapping paper_id -> record")
        for paper_id in sorted(data):
            raw = data[paper_id]
            if not isinstance(raw, dict):
                raise ValueError(f"{rel}[{paper_id}]: expected a dict")
            records.append(
                SynAnnotation(
                    paper_id=str(paper_id),
                    category=category,
                    element=clean_text(raw.get("element", "")),
                    ground_truth=clean_text(raw.get("ground_truth", "")),
                    source_file=rel,
                )
            )
    return records


def read_human_annotations(root: str | Path) -> list[HumanComment]:
    """Read ``human/classified_limitations.json`` comments in deterministic order."""
    rel = "human/classified_limitations.json"
    data = _read_json(Path(root) / rel)
    if not isinstance(data, dict):
        raise ValueError(f"{rel}: expected a mapping paper_id -> record")
    comments: list[HumanComment] = []
    for paper_id in sorted(data):
        raw = data[paper_id]
        if not isinstance(raw, dict):
            raise ValueError(f"{rel}[{paper_id}]: expected a dict")
        limitations = raw.get("limitations")
        if not isinstance(limitations, dict):
            raise ValueError(f"{rel}[{paper_id}]: missing limitations mapping")
        for raw_category in sorted(limitations):
            category = str(raw_category).strip().lower()
            if category not in HUMAN_CATEGORIES:
                raise ValueError(f"{rel}[{paper_id}]: unknown limitation category {raw_category!r}")
            values = limitations[raw_category]
            if not isinstance(values, list):
                raise ValueError(f"{rel}[{paper_id}][{raw_category}]: expected list of comments")
            for value in values:
                text = clean_text(value)
                if text:
                    comments.append(
                        HumanComment(
                            paper_id=str(paper_id),
                            category=category,
                            text=text,
                            source_file=rel,
                        )
                    )
    return comments


def collect_paper_ids(root: str | Path) -> dict[str, list[str]]:
    """Return sorted unique paper ids per subset from the annotation files."""
    root_path = Path(root)
    syn_ids: set[str] = set()
    for category in SYN_CATEGORIES:
        rel = f"syn/sections/{category}.json"
        data = _read_json(root_path / rel)
        if not isinstance(data, dict):
            raise ValueError(f"{rel}: expected a mapping paper_id -> record")
        syn_ids.update(str(k) for k in data)
    human = _read_json(root_path / "human" / "classified_limitations.json")
    if not isinstance(human, dict):
        raise ValueError("human/classified_limitations.json: expected a mapping paper_id -> record")
    return {"syn": sorted(syn_ids), "human": sorted(str(k) for k in human)}


def build_split_manifest_rows(
    root: str | Path,
    *,
    seed: int = DEFAULT_SEED,
    revision: str = DEFAULT_REVISION,
) -> list[SplitManifestRow]:
    """Assign dev/test per paper id for both LimitGen subsets."""
    ids = collect_paper_ids(root)
    rows: list[SplitManifestRow] = []
    for subset in ("syn", "human"):
        assignments = assign_half(ids[subset], dataset=f"limitgen:{subset}", seed=seed)
        for paper_id in sorted(assignments):
            rows.append(
                SplitManifestRow(
                    subset=subset, source_id=paper_id, split=assignments[paper_id], seed=seed, source_revision=revision
                )
            )
    return rows


def write_split_manifest(rows: Iterable[SplitManifestRow], path: str | Path) -> None:
    """Write split-manifest rows as CSV with a stable header."""
    import csv

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ["subset", "source_id", "split", "seed", "source_revision"]
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row.model_dump())
    validate_split_manifest_rows(rows)


def validate_split_manifest_rows(rows: Iterable[SplitManifestRow]) -> None:
    """Validate uniqueness, split values and per-subset dev/test balance."""
    rows = list(rows)
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (row.subset, row.source_id)
        if key in seen:
            raise ValueError(f"Duplicate split manifest entry: {key}")
        seen.add(key)
    for subset in ("syn", "human"):
        subset_rows = [r for r in rows if r.subset == subset]
        if not subset_rows:
            raise ValueError(f"Split manifest missing subset {subset!r}")
        splits = {r.source_id: r.split for r in subset_rows}
        validate_splits(splits)
        counts = split_counts(splits)
        if abs(counts["dev"] - counts["test"]) > 1:
            raise ValueError(f"Unbalanced {subset} split: {counts}")


def read_split_manifest(path: str | Path) -> dict[tuple[str, str], str]:
    """Load ``(subset, source_id) -> split`` from the tracked split manifest."""
    import csv

    out: dict[tuple[str, str], str] = {}
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["subset"], row["source_id"])
            if key in out:
                raise ValueError(f"Duplicate split manifest entry: {key}")
            if row["split"] not in {"dev", "test"}:
                raise ValueError(f"Invalid split {row['split']!r} for {key}")
            out[key] = row["split"]
    return out


def build_items(
    syn_annotations: Iterable[SynAnnotation],
    human_comments: Iterable[HumanComment],
    splits: dict[tuple[str, str], str],
    *,
    revision: str = DEFAULT_REVISION,
) -> tuple[list[LimitGenItem], dict[str, int]]:
    """Build normalised ``LimitGenItem`` objects with mapped labels/splits.

    Empty ground-truth records are skipped and counted in the returned stats.
    """
    syn_list = list(syn_annotations)
    human_list = list(human_comments)
    items: list[LimitGenItem] = []
    skipped_empty = 0
    for rec in syn_list:
        split = splits.get(("syn", rec.paper_id))
        if split is None:
            raise KeyError(f"No split for syn paper {rec.paper_id!r}")
        if not rec.ground_truth:
            skipped_empty += 1
            continue
        mapped_label, note = map_limitgen_label("syn", rec.category)
        items.append(
            LimitGenItem(
                text=rec.ground_truth,
                subset="syn",
                source_id=rec.paper_id,
                source_category=rec.category,
                mapped_label=mapped_label,
                mapping_note=note,
                split=split,
                source_revision=revision,
                context=rec.element or None,
                source_file=rec.source_file,
            )
        )
    for rec in human_list:
        split = splits.get(("human", rec.paper_id))
        if split is None:
            raise KeyError(f"No split for human paper {rec.paper_id!r}")
        mapped_label, note = map_limitgen_label("human", rec.category)
        items.append(
            LimitGenItem(
                text=rec.text,
                subset="human",
                source_id=rec.paper_id,
                source_category=rec.category,
                mapped_label=mapped_label,
                mapping_note=note,
                split=split,
                source_revision=revision,
                source_file=rec.source_file,
            )
        )
    stats = {
        "syn_annotations_read": len(syn_list),
        "human_comments_read": len(human_list),
        "items_built": len(items),
        "skipped_empty_syn": skipped_empty,
    }
    return items, stats


def load_limitgen(
    root: str | Path,
    split_manifest: str | Path,
    *,
    use: str = "evaluation",
) -> list[LimitGenItem]:
    """Load normalised LimitGen items (licence-gated, split-validated)."""
    ensure_limitgen_permitted(use)
    root_path = Path(root)
    syn = read_syn_annotations(root_path)
    human = read_human_annotations(root_path)
    splits = read_split_manifest(split_manifest)
    items, _ = build_items(syn, human, splits)
    return items
