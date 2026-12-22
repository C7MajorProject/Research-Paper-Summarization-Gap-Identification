"""Tests for the LimitGen loader, mapping and M1-007 external eval artefacts."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from csmc07.data import DatasetLicenceError
from csmc07.data.limitgen import (
    DEFAULT_REVISION,
    HUMAN_CATEGORIES,
    LICENCE,
    SYN_CATEGORIES,
    VALID_MAPPED_LABELS,
    HumanComment,
    LimitGenItem,
    SynAnnotation,
    build_items,
    build_split_manifest_rows,
    clean_text,
    collect_paper_ids,
    ensure_limitgen_permitted,
    load_limitgen,
    map_limitgen_label,
    read_human_annotations,
    read_split_manifest,
    read_syn_annotations,
    write_split_manifest,
)
from csmc07.data.mapping import GAP_CATEGORIES, LIMITGEN_HUMAN_MAP, LIMITGEN_SYN_MAP
from csmc07.data.splits import assign_half, split_counts

REPO_ROOT = Path(__file__).resolve().parents[2]
M1_007_SUMMARY = REPO_ROOT / "results" / "M1-007" / "external_eval_summary.json"
SPLIT_MANIFEST = REPO_ROOT / "m1" / "data" / "limitgen_split_manifest.csv"
EVAL_JSONL = REPO_ROOT / "m1" / "data" / "external_limitations_eval.jsonl"
SOURCE_MANIFEST = REPO_ROOT / "m1" / "data" / "limitgen_source_manifest.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _syn_root(tmp_path: Path, syn_papers: dict[str, dict[str, str]]) -> Path:
    """Create synthetic LimitGen annotation files (unit-test fixture only)."""
    root = tmp_path / "limitgen"
    for category in SYN_CATEGORIES:
        payload = {
            paper_id: {
                "section_numbers": values.get("section_numbers", "1"),
                "element": values.get("element", "  element   text "),
                "ground_truth": values.get("ground_truth", "  ground   truth  "),
            }
            for paper_id, values in syn_papers.items()
        }
        path = root / "syn" / "sections" / f"{category}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")
    return root


def _write_human(root: Path, papers: dict[str, dict[str, list[str]]]) -> None:
    payload = {
        paper_id: {
            "title": f"Title {paper_id}",
            "limitations": limitations,
            "abstract": "abstract",
        }
        for paper_id, limitations in papers.items()
    }
    path = root / "human" / "classified_limitations.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_licence_gate_permits_limitgen_evaluation():
    assert ensure_limitgen_permitted("evaluation") is None
    assert DEFAULT_REVISION == "b31bf061d6a111245ce97e51792fdcd7e0eb9233"
    assert LICENCE == "CC-BY-4.0"


def test_mapping_covers_every_category_and_preserves_nulls():
    assert tuple(GAP_CATEGORIES) == VALID_MAPPED_LABELS
    assert set(LIMITGEN_SYN_MAP) == set(SYN_CATEGORIES) == {
        "ablation", "analysis", "baseline", "citation", "data", "dataset",
        "description", "inappropriate", "metric", "replace", "review",
    }
    assert set(LIMITGEN_HUMAN_MAP) == set(HUMAN_CATEGORIES) == {
        "methodology", "experimental design", "result analysis", "literature review",
    }
    assert map_limitgen_label("syn", "data")[0] == "Methodological Gap"
    assert map_limitgen_label("syn", "inappropriate")[0] == "Methodological Gap"
    assert map_limitgen_label("syn", "dataset")[0] == "Dataset Gap"
    assert map_limitgen_label("syn", "replace")[0] == "Dataset Gap"
    for cat in ("baseline", "ablation", "analysis", "metric"):
        assert map_limitgen_label("syn", cat)[0] == "Evaluation Gap"
    for cat in ("review", "citation", "description"):
        assert map_limitgen_label("syn", cat)[0] is None
    assert map_limitgen_label("human", "methodology")[0] == "Methodological Gap"
    assert map_limitgen_label("human", "result analysis")[0] == "Evaluation Gap"
    assert map_limitgen_label("human", "literature review")[0] == "Methodological Gap"
    assert map_limitgen_label("human", "experimental design")[0] is None
    # case-insensitive category lookup
    assert map_limitgen_label("human", "Result Analysis")[0] == "Evaluation Gap"
    with pytest.raises(KeyError):
        map_limitgen_label("syn", "unknown")
    with pytest.raises(KeyError):
        map_limitgen_label("human", "unknown")
    with pytest.raises(KeyError):
        map_limitgen_label("other", "methodology")


def test_models_validate_and_clean_text():
    assert clean_text("  a\n\t b  ") == "a b"
    assert clean_text(None) == ""
    item = LimitGenItem(
        text="x",
        mapped_label="Dataset Gap",
        subset="syn",
        source_id="p1",
        source_category="dataset",
        split="dev",
    )
    assert item.source_dataset == "limitgen"
    assert item.mapped_discourse == "limitation"
    with pytest.raises(ValueError):
        LimitGenItem(
            text="x",
            mapped_label="Not A Gap",
            subset="syn",
            source_id="p1",
            source_category="dataset",
            split="dev",
        )
    with pytest.raises(ValueError):
        SynAnnotation(paper_id="p", category="not_a_cat", source_file="f")
    with pytest.raises(ValueError):
        HumanComment(paper_id="p", category="x", text="")
    with pytest.raises(ValueError):
        LimitGenItem(
            text="x", mapped_label=None, subset="syn",
            source_id="p1", source_category="data", split="train",
        )


def test_synthetic_limitgen_end_to_end(tmp_path):
    syn_papers = {"paperB": {}, "paperA": {}}
    root = _syn_root(tmp_path, syn_papers)
    _write_human(
        root,
        {
            "humanB": {
                "methodology": ["  reviewer   note 1 "],
                "experimental design": ["design note", "   "],
                "result analysis": ["analysis note"],
                "literature review": ["review note"],
            },
            "humanA": {"methodology": ["method note"]},
        },
    )

    ids = collect_paper_ids(root)
    assert ids == {"syn": ["paperA", "paperB"], "human": ["humanA", "humanB"]}
    rows = build_split_manifest_rows(root, seed=42, revision=DEFAULT_REVISION)
    assert len(rows) == 4
    split_by_key = {(r.subset, r.source_id): r.split for r in rows}
    assert set(split_by_key) == {
        ("syn", "paperA"), ("syn", "paperB"), ("human", "humanA"), ("human", "humanB"),
    }
    # deterministic and balanced within each subset
    again = build_split_manifest_rows(root, seed=42, revision=DEFAULT_REVISION)
    assert [(r.subset, r.source_id, r.split) for r in rows] == [
        (r.subset, r.source_id, r.split) for r in again
    ]
    for subset in ("syn", "human"):
        counts = split_counts({k[1]: v for k, v in split_by_key.items() if k[0] == subset})
        assert counts == {"dev": 1, "test": 1}

    manifest_path = tmp_path / "limitgen_split_manifest.csv"
    write_split_manifest(rows, manifest_path)
    assert read_split_manifest(manifest_path) == split_by_key

    syn = read_syn_annotations(root)
    human = read_human_annotations(root)
    assert len(syn) == 2 * len(SYN_CATEGORIES) == 22
    # empty human comment skipped
    assert len(human) == 1 + 4
    items, stats = build_items(syn, human, split_by_key)
    assert stats == {
        "syn_annotations_read": 22,
        "human_comments_read": 5,
        "items_built": 27,
        "skipped_empty_syn": 0,
    }
    assert all(item.text == "ground truth" for item in items if item.subset == "syn")
    assert all(item.context == "element text" for item in items if item.subset == "syn")
    human_design = [
        item for item in items if item.subset == "human" and item.source_category == "experimental design"
    ]
    assert len(human_design) == 1 and human_design[0].mapped_label is None
    assert human_design[0].text == "design note"
    assert all(item.split == split_by_key[(item.subset, item.source_id)] for item in items)

    loaded = load_limitgen(root, manifest_path)
    assert len(loaded) == 27
    assert {item.source_revision for item in loaded} == {DEFAULT_REVISION}


def test_empty_syn_ground_truth_skipped(tmp_path):
    root = _syn_root(tmp_path, {"p": {}})
    for category in SYN_CATEGORIES:
        path = root / "syn" / "sections" / f"{category}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["p"]["ground_truth"] = "   "
        path.write_text(json.dumps(payload), encoding="utf-8")
    _write_human(root, {"h": {"methodology": ["note"]}})
    syn = read_syn_annotations(root)
    human = read_human_annotations(root)
    splits = {("syn", "p"): "dev", ("human", "h"): "test"}
    items, stats = build_items(syn, human, splits)
    assert stats["skipped_empty_syn"] == len(SYN_CATEGORIES)
    assert stats["items_built"] == 1
    assert items[0].subset == "human"


def test_build_items_requires_split_for_every_paper():
    syn = [SynAnnotation(paper_id="p", category="data", element="e", ground_truth="g", source_file="f")]
    with pytest.raises(KeyError):
        build_items(syn, [], {})


def test_tracked_limitgen_split_manifest_invariants():
    with SPLIT_MANIFEST.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == ["subset", "source_id", "split", "seed", "source_revision"]
        rows = list(reader)
    summary = json.loads(M1_007_SUMMARY.read_text(encoding="utf-8"))
    assert len(rows) == 1442 == summary["split_papers_total"]
    counts = Counter(f"{r['subset']}:{r['split']}" for r in rows)
    assert counts == {
        "syn:dev": 221, "syn:test": 221, "human:dev": 500, "human:test": 500,
    }
    assert dict(sorted(counts.items())) == summary["split_paper_counts"]
    assert len({(r["subset"], r["source_id"]) for r in rows}) == len(rows)
    assert {r["seed"] for r in rows} == {"42"}
    assert {r["source_revision"] for r in rows} == {DEFAULT_REVISION}
    assert all(r["split"] in {"dev", "test"} for r in rows)
    # recompute deterministic assignment from ids
    for subset in ("syn", "human"):
        ids = [r["source_id"] for r in rows if r["subset"] == subset]
        assert assign_half(ids, dataset=f"limitgen:{subset}", seed=42) == {
            r["source_id"]: r["split"] for r in rows if r["subset"] == subset
        }
    assert summary["split_manifest_sha256"] == _sha256(SPLIT_MANIFEST)


def test_tracked_external_eval_jsonl_invariants():
    summary = json.loads(M1_007_SUMMARY.read_text(encoding="utf-8"))
    manifest_rows = read_split_manifest(SPLIT_MANIFEST)
    splits = split_counts({k[1]: v for k, v in manifest_rows.items()})
    assert splits == {"dev": 721, "test": 721}

    lines = EVAL_JSONL.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 7046 == summary["items_total"]
    assert summary["jsonl_sha256"] == _sha256(EVAL_JSONL)
    assert summary["jsonl_bytes"] == EVAL_JSONL.stat().st_size
    assert summary["licence"] == "CC-BY-4.0"
    assert summary["source_revision"] == DEFAULT_REVISION

    subset_split: Counter[str] = Counter()
    category: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    for lineno, line in enumerate(lines, 1):
        record = json.loads(line)
        assert {"text", "source_dataset", "mapped_label"} <= set(record), lineno
        assert record["source_dataset"] == "limitgen", lineno
        assert record["mapped_discourse"] == "limitation", lineno
        assert isinstance(record["text"], str) and record["text"].strip() == record["text"] and record["text"], lineno
        assert "\n" not in record["text"] and "\t" not in record["text"] and "  " not in record["text"], lineno
        assert record["subset"] in {"syn", "human"}, lineno
        assert record["split"] in {"dev", "test"}, lineno
        assert record["source_revision"] == DEFAULT_REVISION, lineno
        assert record["mapped_label"] is None or record["mapped_label"] in GAP_CATEGORIES, lineno
        # item split must agree with the paper-level split manifest
        key = (record["subset"], record["source_id"])
        assert key in manifest_rows, (lineno, key)
        assert manifest_rows[key] == record["split"], (lineno, key)
        subset_split[f"{record['subset']}:{record['split']}"] += 1
        category[f"{record['subset']}:{record['source_category']}"] += 1
        labels[f"{record['subset']}:{'NULL' if record['mapped_label'] is None else record['mapped_label']}"] += 1

    assert dict(sorted(subset_split.items())) == summary["item_counts_by_subset_split"]
    assert dict(sorted(category.items())) == summary["item_counts_by_category"]
    assert dict(sorted(labels.items())) == summary["item_counts_by_mapped_label"]
    assert subset_split["syn:dev"] == 493 and subset_split["syn:test"] == 507
    assert subset_split["human:dev"] == 2992 and subset_split["human:test"] == 3054
    assert labels["syn:NULL"] == 250 and labels["human:NULL"] == 2134
    assert summary["mapping_coverage"]["syn"]["mapped"] == 750
    assert summary["mapping_coverage"]["human"]["mapped"] == 3912
    assert labels["syn:Dataset Gap"] == 125
    assert labels["syn:Evaluation Gap"] == 375
    assert labels["syn:Methodological Gap"] == 250
    assert labels["human:Evaluation Gap"] == 1448
    assert labels["human:Methodological Gap"] == 2464
    # Application Gap and Future Scope Gap are uncovered by LimitGen
    assert labels["syn:Application Gap"] == 0 and labels["syn:Future Scope Gap"] == 0
    assert labels["human:Application Gap"] == 0 and labels["human:Future Scope Gap"] == 0
    # BAGELS contributes nothing
    assert all("bagels" not in line.lower() for line in lines[:50])


def test_source_manifest_lists_twelve_limitgen_files():
    payload = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))
    assert payload["dataset_id"] == "yale-nlp/LimitGen"
    assert payload["revision"] == DEFAULT_REVISION
    assert payload["licence"] == LICENCE
    assert payload["file_count"] == 12
    paths = {f["path"] for f in payload["files"]}
    assert paths == {f"syn/sections/{c}.json" for c in SYN_CATEGORIES} | {
        "human/classified_limitations.json"
    }
    for item in payload["files"]:
        assert len(item["sha256"]) == 64
        assert item["bytes"] > 0
        assert DEFAULT_REVISION in item["source_url"]


def test_manifest_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_syn_annotations(tmp_path / "missing")
    with pytest.raises(FileNotFoundError):
        ensure_limitgen_permitted("evaluation") or read_human_annotations(tmp_path / "missing")
