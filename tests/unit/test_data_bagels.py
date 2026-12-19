"""Tests for the BAGELS fail-closed loader and M1-007 ID-only split manifest."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from csmc07.data import DatasetLicenceError
from csmc07.data.bagels import (
    BAGELS_FOLDERS,
    DATASET_ID,
    DEFAULT_REVISION,
    LICENCE_STATUS,
    BagelsItem,
    BagelsRecord,
    BagelsSplitRow,
    build_split_manifest_rows,
    clean_text,
    ensure_bagels_permitted,
    items_from_records,
    load_bagels,
    normalize_bagels_record,
    read_split_manifest,
    validate_split_manifest_rows,
    write_split_manifest,
)
from csmc07.data.mapping import GAP_CATEGORIES
from csmc07.data.splits import split_counts

REPO_ROOT = Path(__file__).resolve().parents[2]
BAGELS_MANIFEST = REPO_ROOT / "m1" / "data" / "bagels_split_manifest.csv"
BAGELS_SUMMARY = REPO_ROOT / "results" / "M1-007" / "bagels_split_summary.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def test_bagels_licence_gate_is_fail_closed():
    with pytest.raises(DatasetLicenceError) as excinfo:
        ensure_bagels_permitted("evaluation")
    message = str(excinfo.value)
    assert "UNKNOWN/PENDING-EXTERNAL" in message
    assert "licence_registry.yaml" in message
    assert "no dataset licence" in message
    assert "404" in message
    # The loader must raise the licence error before touching files.
    with pytest.raises(DatasetLicenceError):
        load_bagels(Path("does-not-exist"), Path("missing-manifest.csv"))


def test_constants():
    assert DATASET_ID == "IbrahimAlAzhar/limitation-generation-dataset-bagels"
    assert DEFAULT_REVISION == "cf1c39780540695b86e20950fdcdc465e01fe496"
    assert LICENCE_STATUS == "UNKNOWN/PENDING-EXTERNAL"
    assert len(BAGELS_FOLDERS) == 8


def test_normalize_bagels_record_case_insensitive_and_clean():
    raw = {
        "Title": "  A   Title\n",
        "abstractText": "An\tabstract",
        "Limitation": "  limited   evaluation ",
        "Reviewer Comment": "comment",
    }
    rec = normalize_bagels_record(raw, "ACL_23_with_limitation", "ACL_23_with_limitation/x.json")
    assert rec == BagelsRecord(
        item_id="ACL_23_with_limitation/x.json",
        folder="ACL_23_with_limitation",
        title="A Title",
        abstract="An abstract",
        author_limitation="limited evaluation",
        reviewer_comment="comment",
    )
    assert rec.has_limitation is True and rec.has_reviewer_comment is True

    lower = {
        "title": "t",
        "abstract": "a",
        "limitation": "lim",
        "reviewer_comment": "rev",
    }
    rec2 = normalize_bagels_record(lower, "peerj_json_files", "peerj_json_files/y.json")
    assert (rec2.title, rec2.abstract, rec2.author_limitation, rec2.reviewer_comment) == (
        "t", "a", "lim", "rev",
    )
    empty = normalize_bagels_record({}, "peerj_json_files", "peerj_json_files/z.json")
    assert not empty.has_limitation and not empty.has_reviewer_comment
    with pytest.raises(ValueError):
        normalize_bagels_record(["not", "a", "dict"], "peerj_json_files", "peerj_json_files/q.json")  # type: ignore[arg-type]


def test_items_from_records_splits_views_and_null_labels():
    records = [
        BagelsRecord(
            item_id="f1/a.json", folder="f1", title="T",
            author_limitation="Author limitation text", reviewer_comment="Reviewer view text",
        ),
        BagelsRecord(item_id="f1/b.json", folder="f1", author_limitation="Only author"),
        BagelsRecord(item_id="f1/c.json", folder="f1", reviewer_comment="Only reviewer"),
        BagelsRecord(item_id="f1/d.json", folder="f1", title="No limitation"),
        BagelsRecord(item_id="f1/e.json", folder="f1", author_limitation="No split"),
    ]
    splits = {"f1/a.json": "dev", "f1/b.json": "test", "f1/c.json": "dev", "f1/d.json": "test"}
    items, stats = items_from_records(records, splits)
    assert stats == {
        "records": 5,
        "records_with_author_limitation": 3,
        "records_with_reviewer_comment": 2,
        "skipped_without_split": 1,
    }
    assert [(i.item_id, i.view, i.text, i.split) for i in items] == [
        ("f1/a.json", "author_limitation", "Author limitation text", "dev"),
        ("f1/a.json", "reviewer_comment", "Reviewer view text", "dev"),
        ("f1/b.json", "author_limitation", "Only author", "test"),
        ("f1/c.json", "reviewer_comment", "Only reviewer", "dev"),
    ]
    for item in items:
        assert item.source_dataset == "bagels"
        assert item.mapped_label is None
        assert item.mapped_discourse == "limitation"
        assert "mapped_label is null" in item.mapping_note or "mapped_label" in item.mapping_note
    with pytest.raises(ValueError):
        BagelsItem(
            text="x", view="author_limitation", mapped_label="Not a Gap",
            item_id="i", folder="f", split="dev",
        )
    for label in GAP_CATEGORIES:
        ok = BagelsItem(
            text="x", view="author_limitation", mapped_label=label,
            item_id="i", folder="f", split="dev",
        )
        assert ok.mapped_label == label


def test_split_manifest_deterministic_roundtrip_and_validation(tmp_path):
    pairs = [
        ("ACL_23_with_limitation/b.json", "ACL_23_with_limitation"),
        ("ACL_23_with_limitation/a.json", "ACL_23_with_limitation"),
        ("peerj_json_files/c.json", "peerj_json_files"),
        ("peerj_json_files/d.json", "peerj_json_files"),
    ]
    rows = build_split_manifest_rows(pairs, seed=42, revision="rev")
    again = build_split_manifest_rows(list(reversed(pairs)), seed=42, revision="rev")
    assert [(r.item_id, r.split) for r in rows] == [(r.item_id, r.split) for r in again]
    assert [r.item_id for r in rows] == sorted(p[0] for p in pairs)
    counts = split_counts({r.item_id: r.split for r in rows})
    assert counts == {"dev": 2, "test": 2}
    assert all(r.seed == 42 and r.source_revision == "rev" for r in rows)

    path = tmp_path / "bagels_split_manifest.csv"
    write_split_manifest(rows, path)
    assert read_split_manifest(path) == {r.item_id: r.split for r in rows}
    with path.open(encoding="utf-8", newline="") as fh:
        assert csv.DictReader(fh).fieldnames == ["item_id", "folder", "split", "seed", "source_revision"]

    dup = rows + [rows[0].model_copy()]
    with pytest.raises(ValueError, match="Duplicate"):
        validate_split_manifest_rows(dup)
    bad_folder = [BagelsSplitRow(item_id="x/a.json", folder="unknown", split="dev")]
    with pytest.raises(ValueError, match="folder"):
        validate_split_manifest_rows(bad_folder)
    with pytest.raises(ValueError):
        BagelsSplitRow(item_id="x/a.json", folder="peerj_json_files", split="train")  # type: ignore[arg-type]
    bad_split = [
        BagelsSplitRow.model_construct(
            item_id="x/a.json", folder="peerj_json_files", split="train", seed=42, source_revision="rev"
        )
    ]
    with pytest.raises(ValueError):
        validate_split_manifest_rows(bad_split)


def test_tracked_bagels_manifest_matches_summary_and_seed():
    summary = json.loads(BAGELS_SUMMARY.read_text(encoding="utf-8"))
    assert summary["content_downloaded"] is False
    assert summary["loader_gate"]["blocked"] is True
    assert summary["loader_gate"]["error_type"] == "DatasetLicenceError"
    assert summary["json_items_considered"] == 13986
    assert summary["listing_files_total"] == 13988
    assert summary["listing_root_files"] == [".gitattributes", "README.md"]
    assert summary["manifest_path"] == "m1/data/bagels_split_manifest.csv"
    assert summary["split_counts"] == {"dev": 6993, "test": 6993}
    assert summary["manifest_sha256"] == _sha256(BAGELS_MANIFEST)

    with BAGELS_MANIFEST.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == ["item_id", "folder", "split", "seed", "source_revision"]
        rows = list(reader)
    assert len(rows) == 13986
    assert len({r["item_id"] for r in rows}) == 13986
    assert {r["folder"] for r in rows} == set(BAGELS_FOLDERS)
    assert all(r["item_id"].endswith(".json") for r in rows)
    assert all(r["item_id"].split("/", 1)[0] == r["folder"] for r in rows)
    assert {r["seed"] for r in rows} == {"42"}
    assert {r["source_revision"] for r in rows} == {DEFAULT_REVISION}
    counts = Counter(r["split"] for r in rows)
    assert counts == {"dev": 6993, "test": 6993}

    folder_counts = Counter(r["folder"] for r in rows)
    assert dict(sorted(folder_counts.items())) == summary["listing_folder_counts"]
    split_by_folder = {
        folder: {"dev": 0, "test": 0} for folder in BAGELS_FOLDERS
    }
    for r in rows:
        split_by_folder[r["folder"]][r["split"]] += 1
    assert split_by_folder == summary["split_counts_by_folder"]

    # Recomputed deterministic assignment (seed 42) must reproduce every row.
    recomputed = build_split_manifest_rows(
        [(r["item_id"], r["folder"]) for r in rows], seed=42, revision=DEFAULT_REVISION
    )
    assert [(r.item_id, r.folder, r.split) for r in recomputed] == [
        (r["item_id"], r["folder"], r["split"]) for r in rows
    ]
    # No BAGELS content is included in the LimitGen external eval JSONL.
    eval_jsonl = REPO_ROOT / "m1" / "data" / "external_limitations_eval.jsonl"
    with eval_jsonl.open(encoding="utf-8") as fh:
        for line in fh:
            assert '"source_dataset": "bagels"' not in line
            assert '"source_dataset":"bagels"' not in line
