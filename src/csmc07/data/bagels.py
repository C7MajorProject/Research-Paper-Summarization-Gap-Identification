"""BAGELS loader and deterministic split helpers (M1-007).

BAGELS (``IbrahimAlAzhar/limitation-generation-dataset-bagels``) has **no
established dataset licence**: Hugging Face metadata is ``license:other`` with
no terms, the paper states no dataset licence, and the GitHub LICENSE API
returns 404 (M1-002 evidence in ``results/M1-002/``).  The loader therefore
fails closed: :func:`ensure_bagels_permitted` raises
:class:`DatasetLicenceError` until a human records a known licence permitting
the requested use in ``m1/data/licence_registry.yaml``.

Only the deterministic ID-level split manifest is prepared now (from public
file paths, no content is downloaded).  Record parsing/normalisation is
implemented and unit-tested on synthetic dictionaries so that, if the licence
is cleared, only the gated file read remains.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping

from pydantic import BaseModel, ConfigDict, Field, field_validator

from csmc07.data import DatasetLicenceError
from csmc07.data.mapping import GAP_CATEGORIES
from csmc07.data.splits import DEFAULT_SEED, assign_half, split_counts, validate_splits
from csmc07.licences import is_use_permitted

DATASET_ID = "IbrahimAlAzhar/limitation-generation-dataset-bagels"
DEFAULT_REVISION = "cf1c39780540695b86e20950fdcdc465e01fe496"
LICENCE_STATUS = "UNKNOWN/PENDING-EXTERNAL"

BAGELS_FOLDERS: tuple[str, ...] = (
    "ACL_23_no_limitation",
    "ACL_23_with_limitation",
    "ACL_24_no_limitation",
    "ACL_24_with_limitation",
    "NeurIPS_with_cited",
    "Neurips_21_22_Limitation_OpenReview",
    "Neurips_21_22_no_openreview",
    "peerj_json_files",
)
_WS_RE = re.compile(r"\s+")


def clean_text(value: Any) -> str:
    """Return whitespace-normalised text (collapses newlines/tabs)."""
    if not isinstance(value, str):
        return ""
    return _WS_RE.sub(" ", value).strip()


def ensure_bagels_permitted(use: str = "evaluation") -> None:
    """Raise :class:`DatasetLicenceError` unless the registry permits ``use``.

    The blocker message names the exact PENDING-EXTERNAL licence item so a
    caller/report cannot mistake the denial for a code bug.
    """
    if not is_use_permitted("bagels", use):
        raise DatasetLicenceError(
            "BAGELS dataset licence is UNKNOWN/PENDING-EXTERNAL (HF "
            "IbrahimAlAzhar/limitation-generation-dataset-bagels is license:other "
            "with no terms; no dataset licence in the BAGELS paper; GitHub LICENSE "
            "API 404). Blocked: human must record a known licence permitting this "
            "use in m1/data/licence_registry.yaml before any BAGELS download/use."
        )


class BagelsRecord(BaseModel):
    """Normalised view of one BAGELS JSON record (no category labels exist)."""

    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1)
    folder: str = Field(min_length=1)
    title: str = ""
    abstract: str = ""
    author_limitation: str = ""
    reviewer_comment: str = ""

    @property
    def has_limitation(self) -> bool:
        return bool(self.author_limitation)

    @property
    def has_reviewer_comment(self) -> bool:
        return bool(self.reviewer_comment)


class BagelsSplitRow(BaseModel):
    """One ID-level deterministic split-manifest row (no content)."""

    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1)
    folder: str = Field(min_length=1)
    split: Literal["dev", "test"]
    seed: int = DEFAULT_SEED
    source_revision: str = DEFAULT_REVISION


class BagelsItem(BaseModel):
    """Normalised limitation/reviewer text item for later gap evaluation."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    source_dataset: Literal["bagels"] = "bagels"
    view: Literal["author_limitation", "reviewer_comment"]
    mapped_label: str | None = None
    mapped_discourse: Literal["limitation"] = "limitation"
    item_id: str = Field(min_length=1)
    folder: str = Field(min_length=1)
    split: Literal["dev", "test"]
    mapping_note: str = (
        "BAGELS provides author/reviewer limitation text but no canonical gap "
        "category; mapped_label is null until a human or validated content "
        "mapper adjudicates (m0/GAP_DEFINITION.md section 2)."
    )

    @field_validator("mapped_label")
    @classmethod
    def _known_label(cls, value: str | None) -> str | None:
        if value is not None and value not in GAP_CATEGORIES:
            raise ValueError(f"Unknown mapped label: {value!r}")
        return value


def _get_ci(record: Mapping[str, Any], *names: str) -> Any:
    """Case-insensitive first-present field lookup."""
    lowered = {str(k).strip().lower(): v for k, v in record.items()}
    for name in names:
        key = name.strip().lower()
        if key in lowered and lowered[key] is not None:
            return lowered[key]
    return ""


def normalize_bagels_record(record: Mapping[str, Any], folder: str, item_id: str) -> BagelsRecord:
    """Normalise one raw BAGELS JSON dict into :class:`BagelsRecord`.

    Recognised fields (case-insensitive): Title, abstractText/abstract,
    Limitation, Reviewer Comment.  Missing/empty fields become empty strings.
    """
    if not isinstance(record, Mapping):
        raise ValueError(f"BAGELS record {item_id!r} must be a mapping")
    return BagelsRecord(
        item_id=item_id,
        folder=folder,
        title=clean_text(_get_ci(record, "Title", "title")),
        abstract=clean_text(_get_ci(record, "abstractText", "abstract")),
        author_limitation=clean_text(_get_ci(record, "Limitation", "limitation")),
        reviewer_comment=clean_text(_get_ci(record, "Reviewer Comment", "reviewer_comment")),
    )


def items_from_records(
    records: Iterable[BagelsRecord],
    splits: Mapping[str, str],
) -> tuple[list[BagelsItem], dict[str, int]]:
    """Convert normalised records to text items using their manifest splits."""
    items: list[BagelsItem] = []
    stats = {
        "records": 0,
        "records_with_author_limitation": 0,
        "records_with_reviewer_comment": 0,
        "skipped_without_split": 0,
    }
    for rec in records:
        stats["records"] += 1
        if rec.author_limitation:
            stats["records_with_author_limitation"] += 1
        if rec.reviewer_comment:
            stats["records_with_reviewer_comment"] += 1
        split = splits.get(rec.item_id)
        if split is None:
            stats["skipped_without_split"] += 1
            continue
        if rec.author_limitation:
            items.append(
                BagelsItem(
                    text=rec.author_limitation,
                    view="author_limitation",
                    item_id=rec.item_id,
                    folder=rec.folder,
                    split=split,
                )
            )
        if rec.reviewer_comment:
            items.append(
                BagelsItem(
                    text=rec.reviewer_comment,
                    view="reviewer_comment",
                    item_id=rec.item_id,
                    folder=rec.folder,
                    split=split,
                )
            )
    return items, stats


def build_split_manifest_rows(
    item_ids: Iterable[tuple[str, str]],
    *,
    seed: int = DEFAULT_SEED,
    revision: str = DEFAULT_REVISION,
) -> list[BagelsSplitRow]:
    """Assign deterministic dev/test splits per BAGELS item id."""
    pairs = sorted({(str(item_id), str(folder)) for item_id, folder in item_ids})
    assignments = assign_half([item_id for item_id, _ in pairs], dataset="bagels", seed=seed)
    return [
        BagelsSplitRow(item_id=item_id, folder=folder, split=assignments[item_id], seed=seed, source_revision=revision)
        for item_id, folder in pairs
    ]


def write_split_manifest(rows: Iterable[BagelsSplitRow], path: str | Path) -> None:
    """Write ID-level split manifest CSV (columns: item_id, folder, split, seed, source_revision)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ["item_id", "folder", "split", "seed", "source_revision"]
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row.model_dump())
    validate_split_manifest_rows(rows)


def validate_split_manifest_rows(rows: Iterable[BagelsSplitRow]) -> None:
    """Validate uniqueness, known folders and reasonable dev/test balance."""
    rows = list(rows)
    seen: set[str] = set()
    for row in rows:
        if row.item_id in seen:
            raise ValueError(f"Duplicate BAGELS split entry: {row.item_id}")
        seen.add(row.item_id)
        if row.folder not in BAGELS_FOLDERS:
            raise ValueError(f"Unknown BAGELS folder: {row.folder!r}")
    splits = {r.item_id: r.split for r in rows}
    validate_splits(splits)
    counts = split_counts(splits)
    if abs(counts["dev"] - counts["test"]) > 1:
        raise ValueError(f"Unbalanced BAGELS split: {counts}")


def read_split_manifest(path: str | Path) -> dict[str, str]:
    """Load ``item_id -> split`` from the BAGELS split manifest."""
    out: dict[str, str] = {}
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            item_id = row["item_id"]
            if item_id in out:
                raise ValueError(f"Duplicate BAGELS split entry: {item_id}")
            if row["split"] not in {"dev", "test"}:
                raise ValueError(f"Invalid split {row['split']!r} for {item_id}")
            out[item_id] = row["split"]
    return out


def load_bagels(
    root: str | Path,
    split_manifest: str | Path,
    *,
    use: str = "evaluation",
) -> list[BagelsItem]:
    """Load BAGELS items from a local cache (licence-gated; currently blocked)."""
    ensure_bagels_permitted(use)
    root_path = Path(root)
    splits = read_split_manifest(split_manifest)
    records: list[BagelsRecord] = []
    for item_id, _split in sorted(splits.items()):
        path = root_path / item_id
        if not path.exists():
            raise FileNotFoundError(f"BAGELS record missing from local cache: {path}")
        with path.open(encoding="utf-8") as fh:
            raw = json.load(fh)
        folder = item_id.split("/", 1)[0]
        records.append(normalize_bagels_record(raw, folder, item_id))
    items, _ = items_from_records(records, splits)
    return items
