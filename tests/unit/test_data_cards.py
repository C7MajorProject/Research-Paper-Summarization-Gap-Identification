"""Tests for the M1-011 deterministic dataset-card generator and outputs."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from csmc07.licences import load_registry

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "m1" / "scripts" / "make_data_cards.py"
CARDS_DIR = REPO_ROOT / "m1" / "data_cards"
SUMMARY_PATH = REPO_ROOT / "results" / "M1-011" / "cards_summary.json"
TARGETS_PATH = REPO_ROOT / "config" / "m3" / "targets.yaml"
REGISTRY_PATH = REPO_ROOT / "m1" / "data" / "licence_registry.yaml"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

CARD_FILES = [
    "arxiv_pubmed_subset.md",
    "scitldr.md",
    "multixscience.md",
    "bagels.md",
    "limitgen.md",
    "recent_test.md",
]
CARD_KEYS = [name.removesuffix(".md") for name in CARD_FILES]
CARD_HASHES = {
    "arxiv_pubmed_subset.md": "10a3073d250daf4f52a72c1946d0ce6ae3327e2cbbd5d84ef09b2fe471e89ba4",
    "scitldr.md": "a93d0abfbbebbb65e1740e93dcf4d2ef6dc7e113a8f55dfb4774447bb86796df",
    "multixscience.md": "b265f10e5ff6b3a0de549e729fa96590331f185234b13f8b25ac6e86d27d31ea",
    "bagels.md": "a0dea691b5524e59eed3de65979a9f219c7c0b0d000820d0955aecc77b9f87fb",
    "limitgen.md": "3ea6ed78855d9e2b63a1d4fdd140bc6a2822959eeb9a432313fa37bc1dc3b344",
    "recent_test.md": "4d44b379ad24c55707a89e826e82dde9aa9fb5f242020d47c4c2f97df8ff12aa",
}
REQUIRED_SECTIONS = [
    "## Summary",
    "## Structure",
    "## Fields",
    "## Splits and counts actually used",
    "## Licence and evidence",
    "## Collection and annotation notes",
    "## Known biases",
    "## Preprocessing we applied",
    "## Version and hashes",
    "## Limitations and unresolved issues",
]
BLOCKED_CARDS = {
    "arxiv_pubmed_subset.md",
    "scitldr.md",
    "multixscience.md",
    "bagels.md",
}


def _canonical_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _sha256(path: Path) -> str:
    return hashlib.sha256(_canonical_bytes(path)).hexdigest()


def _size(path: Path) -> int:
    return len(_canonical_bytes(path))


def _run_cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), *[str(arg) for arg in args]],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


@pytest.fixture(scope="module")
def cards() -> dict[str, str]:
    return {
        name: (CARDS_DIR / name).read_text(encoding="utf-8") for name in CARD_FILES
    }


@pytest.fixture(scope="module")
def summary() -> dict:
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


@pytest.fixture()
def generated_copy(tmp_path: Path) -> Path:
    out_dir = tmp_path / "cards"
    result = _run_cli(
        "--out-dir", out_dir, "--summary", out_dir / "cards_summary.json"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return out_dir


@pytest.mark.parametrize("card_name", CARD_FILES)
def test_every_card_has_required_sections_and_no_approval_claim(
    cards: dict[str, str], card_name: str
) -> None:
    text = cards[card_name]
    assert text.startswith("# Data card — ")
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "**Generator:** `m1/scripts/make_data_cards.py`" in text
    assert "do not edit by hand" in text
    assert "No team or guide approval is claimed." in text
    assert "Q-09" in text
    positions = [text.index(section) for section in REQUIRED_SECTIONS]
    assert positions == sorted(positions), "required sections must appear in order"
    for section in REQUIRED_SECTIONS:
        assert text.count(section) == 1, f"{card_name}: section {section} not unique"


def test_card_files_match_tracked_hashes_and_summary(
    cards: dict[str, str], summary: dict
) -> None:
    assert set(CARD_FILES) == {path.name for path in CARDS_DIR.glob("*.md")}
    for name in CARD_FILES:
        path = CARDS_DIR / name
        assert _sha256(path) == CARD_HASHES[name]
        assert SHA256_RE.match(CARD_HASHES[name])
        assert len(cards[name].encode("utf-8")) > 10_000

    assert summary["task"] == "M1-011"
    assert summary["generator"] == "m1/scripts/make_data_cards.py"
    assert summary["generator_sha256"] == _sha256(SCRIPT_PATH)
    assert summary["out_dir"] == "m1/data_cards"
    assert summary["protocol_id"] == "protocol-m1-v1"
    assert summary["protocol_version"] == "m1-v1"
    assert summary["targets_sha256"] == _sha256(TARGETS_PATH)
    assert summary["licence_registry_sha256"] == _sha256(REGISTRY_PATH)
    assert summary["all_checks_passed"] is True
    assert len(summary["checks"]) == 27
    assert all(value is True for value in summary["checks"].values())
    assert [card["key"] for card in summary["cards"]] == CARD_KEYS
    assert [card["path"] for card in summary["cards"]] == [
        f"m1/data_cards/{name}" for name in CARD_FILES
    ]
    for entry in summary["cards"]:
        path = REPO_ROOT / entry["path"]
        assert entry["sha256"] == _sha256(path) == CARD_HASHES[path.name]
        assert entry["bytes"] == _size(path) == path.stat().st_size
        assert entry["datasets"]


def test_summary_input_hashes_match_tracked_files(summary: dict) -> None:
    for entry in summary["cards"]:
        assert entry["inputs"], f"{entry['key']} must list source inputs"
        for source in entry["inputs"]:
            path = REPO_ROOT / source["path"]
            assert path.is_file(), f"missing source input {source['path']}"
            assert source["sha256"] == _sha256(path)
            assert source["bytes"] == _size(path)
            assert source["sha256"] in (
                CARDS_DIR / f"{entry['key']}.md"
            ).read_text(encoding="utf-8")


def test_generator_regeneration_is_byte_deterministic_and_check_passes(
    generated_copy: Path,
) -> None:
    for name in CARD_FILES:
        assert (generated_copy / name).read_bytes() == (CARDS_DIR / name).read_bytes()
    regenerated = json.loads((generated_copy / "cards_summary.json").read_text(encoding="utf-8"))
    tracked_summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    for new_entry, old_entry in zip(regenerated["cards"], tracked_summary["cards"]):
        assert Path(new_entry["path"]).is_absolute()
        assert new_entry["path"].endswith(old_entry["path"].split("/")[-1])
        for field in ("key", "title", "datasets", "sha256", "bytes", "facts", "inputs"):
            assert new_entry[field] == old_entry[field], f"{old_entry['key']}.{field}"
    assert regenerated["checks"] == tracked_summary["checks"]
    assert regenerated["targets_sha256"] == tracked_summary["targets_sha256"]
    assert regenerated["licence_registry_sha256"] == tracked_summary["licence_registry_sha256"]

    result = _run_cli("--check", "--summary", SUMMARY_PATH)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "check passed: 6 cards; 27 source invariants passed" in result.stdout
    for name in CARD_FILES:
        assert f"OK m1/data_cards/{name} sha256={CARD_HASHES[name]}" in result.stdout
    assert f"OK results/M1-011/cards_summary.json sha256={_sha256(SUMMARY_PATH)}" in result.stdout


def test_check_mode_detects_tampered_missing_and_stale_files(generated_copy: Path) -> None:
    summary_path = generated_copy / "cards_summary.json"
    ok = _run_cli("--check", "--out-dir", generated_copy, "--summary", summary_path)
    assert ok.returncode == 0, ok.stdout + ok.stderr

    bagels = generated_copy / "bagels.md"
    original_card = bagels.read_bytes()
    bagels.write_bytes(original_card + b"\nTAMPERED\n")
    tampered = _run_cli("--check", "--out-dir", generated_copy, "--summary", summary_path)
    assert tampered.returncode != 0
    assert "stale or mismatched card" in tampered.stderr
    assert "bagels.md" in tampered.stderr
    # --check must not repair or overwrite files.
    assert bagels.read_bytes() == original_card + b"\nTAMPERED\n"
    bagels.write_bytes(original_card)

    original_summary = summary_path.read_bytes()
    summary_path.write_bytes(original_summary.replace(b'"task": "M1-011"', b'"task": "M1-011X"'))
    stale_summary = _run_cli("--check", "--out-dir", generated_copy, "--summary", summary_path)
    assert stale_summary.returncode != 0
    assert "stale or mismatched summary" in stale_summary.stderr
    summary_path.write_bytes(original_summary)

    missing_card = generated_copy / "limitgen.md"
    missing_card.unlink()
    missing = _run_cli("--check", "--out-dir", generated_copy, "--summary", summary_path)
    assert missing.returncode != 0
    assert "missing card" in missing.stderr and "limitgen.md" in missing.stderr

    empty_dir = generated_copy.parent / "empty"
    empty_dir.mkdir()
    missing_all = _run_cli("--check", "--out-dir", empty_dir)
    assert missing_all.returncode != 0
    assert missing_all.stderr.count("missing card") == len(CARD_FILES)


def test_blocked_datasets_stay_fail_closed_with_zero_active_rows(
    cards: dict[str, str], summary: dict
) -> None:
    by_key = {entry["key"]: entry for entry in summary["cards"]}
    for name in BLOCKED_CARDS:
        key = name.removesuffix(".md")
        text = cards[name]
        facts = by_key[key]["facts"]
        assert facts["status"]
        assert set(facts["status"].values()) == {"PENDING-EXTERNAL"}
        for sizes in facts["active_sizes"].values():
            assert sizes == {"train": 0, "val": 0, "test": 0}
        assert text.count("0 / 0 / 0") >= 1
        assert "permit evaluation = `false`" in text
        assert "PENDING-EXTERNAL" in text
        assert "UNKNOWN" in text
        assert "not active" in text
        assert "not approved" in text or "not an approval" in text or "not approved or active" in text or "not active and not approved" in text

    arxiv = cards["arxiv_pubmed_subset.md"]
    assert "| arxiv | 203037 | 6436 | 6440 | 215913 |" in arxiv
    assert "| pubmed | 119924 | 6633 | 6658 | 133215 |" in arxiv
    assert "| all configurations | 322961 | 13069 | 13098 | 349128 |" in arxiv
    assert "| PubMed | 5 | pending_review: 5 | not_determined: 5 |" in arxiv
    assert "| arXiv | 5 | excluded_unclear: 3; pending_review: 2 | (blank): 5 |" in arxiv
    assert "Legacy pilot row total: `10`" in arxiv
    assert "not** a licence for the article texts" in arxiv
    assert "Checked: `true`" in arxiv
    assert by_key["arxiv_pubmed_subset"]["facts"]["published_split_totals"] == {
        "train": 322961,
        "validation": 13069,
        "test": 13098,
    }


def test_scitldr_metadata_caps_and_no_local_content(
    cards: dict[str, str], summary: dict
) -> None:
    text = cards["scitldr.md"]
    entry = next(c for c in summary["cards"] if c["key"] == "scitldr")
    assert entry["facts"]["configurations"] == ["AIC", "Abstract", "FullText"]
    assert entry["facts"]["published_split_counts_first_config"] == {
        "train": 1992,
        "validation": 619,
        "test": 618,
    }
    assert "| AIC | 1992 | 619 | 618 | 3229 |" in text
    assert "| AIC | 1992 | 1992 | 619 | 500 | 618 | 500 |" in text
    assert "identical across configurations: `true`" in text
    assert "`ic` appears in `AIC` configuration(s)" in text
    assert "`m1/data` files matching `*scitldr*`: `0`" in text
    assert "no SciTLDR content exists locally" in text
    assert "Capped train" in text and "not active sizes" in text
    assert "5000 / 500 / 500" in text
    assert not list((REPO_ROOT / "m1" / "data").glob("*scitldr*"))


def test_multixscience_metadata_and_no_data_clearance(
    cards: dict[str, str], summary: dict
) -> None:
    text = cards["multixscience.md"]
    entry = next(c for c in summary["cards"] if c["key"] == "multixscience")
    assert entry["facts"]["published_split_counts"] == {
        "train": 30369,
        "validation": 5066,
        "test": 5093,
    }
    assert entry["facts"]["total_rows"] == 40528
    assert entry["facts"]["num_columns"] == 5
    assert "| train | 30369 | 5 |" in text
    assert "| validation | 5066 | 5 |" in text
    assert "| test | 5093 | 5 |" in text
    assert "Total rows | 40528" in text
    assert "license:unknown" in text
    assert "MIT" in text and "do not clear the dataset" in text
    assert "nested `ref_abstract`" in text
    assert "five columns" not in text  # replaced by computed num_columns
    assert "three splits" not in text


def test_bagels_is_id_only_fail_closed_and_has_no_content(
    cards: dict[str, str], summary: dict
) -> None:
    text = cards["bagels.md"]
    entry = next(c for c in summary["cards"] if c["key"] == "bagels")
    facts = entry["facts"]
    assert facts["manifest_rows"] == 13986
    assert facts["split_counts"] == {"dev": 6993, "test": 6993}
    assert facts["content_downloaded"] is False
    assert facts["loader_blocked"] is True
    assert "`13986` rows, `13986` unique item IDs" in text
    assert "dev=6993`, `test=6993" in text
    assert "blocked=`true`, error `DatasetLicenceError`" in text
    assert "No JSON/text content is tracked or downloaded." in text
    assert "No text/content fields exist in the tracked manifest." in text
    assert "| Fields | item_id, folder, split, seed, source_revision |" in text
    assert "GitHub API status `404`" in text
    assert "`permits.evaluation=false` for `bagels` (checked: `true`)" in text

    manifest = REPO_ROOT / "m1" / "data" / "bagels_split_manifest.csv"
    with manifest.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == ["item_id", "folder", "split", "seed", "source_revision"]
        rows = list(reader)
    assert len(rows) == 13986
    assert {r["split"] for r in rows} == {"dev", "test"}
    assert {r["seed"] for r in rows} == {"42"}
    assert _sha256(manifest) == facts["manifest_sha256"]
    assert facts["manifest_sha256"] in text
    assert not any("text" in name.lower() or "abstract" in name.lower() for name in rows[0])


def test_limitgen_active_counts_labels_and_null_mapping(
    cards: dict[str, str], summary: dict
) -> None:
    text = cards["limitgen.md"]
    entry = next(c for c in summary["cards"] if c["key"] == "limitgen")
    facts = entry["facts"]
    assert facts["split_rows"] == 1442
    assert facts["items"] == 7046
    assert facts["mapped"] == 4662
    assert facts["null"] == 2384
    assert facts["labels"] == [
        "Dataset Gap",
        "Evaluation Gap",
        "Methodological Gap",
        "null",
    ]
    assert facts["active_sizes"] == {"limitgen": {"train": 0, "val": 3485, "test": 3561}}
    assert "active train / val / test rows `0 / 3485 / 3561`" in text
    assert "`1442` papers" in text and "`7046` records" in text
    assert "mapped `4662`, null `2384`" in text
    assert "| syn | dev | val | 221 | 493 | 374 | 119 | 0.7586 |" in text
    assert "| syn | test | test | 221 | 507 | 376 | 131 | 0.7416 |" in text
    assert "| human | dev | val | 500 | 2992 | 1937 | 1055 | 0.6474 |" in text
    assert "| human | test | test | 500 | 3054 | 1975 | 1079 | 0.6467 |" in text
    assert "| pooled | all | all | 1442 | 7046 | 4662 | 2384 | 0.6617 |" in text
    assert "| Dataset Gap | 125 | 0 | 125 |" in text
    assert "| Evaluation Gap | 375 | 1448 | 1823 |" in text
    assert "| Methodological Gap | 250 | 2464 | 2714 |" in text
    assert "| null | 250 | 2134 | 2384 |" in text
    assert "Only `3` canonical labels appear" in text
    assert "no record maps to `Application Gap` or `Future Scope Gap`" in text
    assert "`CC-BY-4.0` with evidence `https://arxiv.org/abs/2507.02694`" in text
    assert "`permits.evaluation=true`: `true`" in text
    assert "`11` section files and `1000` records" in text
    assert "`1` file(s) and `6046` records" in text
    assert "| syn | citation | 84 | null |" in text
    assert "| human | experimental design | 2134 | null |" in text
    assert "three of the five" not in text


def test_recent_test_cutoff_gate_q07_and_contamination_caveats(
    cards: dict[str, str], summary: dict
) -> None:
    text = cards["recent_test.md"]
    entry = next(c for c in summary["cards"] if c["key"] == "recent_test")
    facts = entry["facts"]
    assert facts["rows"] == 50 and facts["accepted_count"] == 50
    assert facts["split_counts"] == {"test": 50}
    assert facts["category_counts"] == {"cs.AI": 17, "cs.CL": 23, "cs.IR": 3, "cs.LG": 7}
    assert facts["cutoff_timestamp_utc"] == "2026-10-30T04:34:32Z"
    assert facts["cutoff_date"] == "2026-10-30"
    assert facts["valid_for_all_evaluated_models"] is False
    assert facts["all_evaluated_model_cutoffs_recorded"] is False
    assert facts["gate_status"] == "PARTIAL"
    assert facts["full_contamination_validity"] is False
    assert facts["m3_112_full_claim_permitted"] is False
    assert facts["require_full_raised"] is True
    assert facts["reference_pdf_count"] == 37
    assert facts["pairwise_8gram_overlap_pairs"] == 25
    assert facts["active_sizes"] == {"recent_test": {"train": 0, "val": 0, "test": 50}}

    assert "cutoff timestamp `2026-10-30T04:34:32Z` (`2026-10-30`)" in text
    assert "base `2026-10-28T04:34:32Z` plus a `48`-hour margin" in text
    assert "Gate status `PARTIAL`" in text
    assert "full_contamination_validity=false" in text
    assert "valid_for_all_evaluated_models=false" in text
    assert "m3_112_full_claim_permitted=false" in text
    assert "ContaminationGateError" in text
    assert "The Ollama model tag is not selected yet (Q-07)." in text
    assert "`valid_for_all_evaluated_models=false`" in text
    assert "does not prove zero contamination in closed-corpus/closed-model" in text
    assert "local overlap checks" in text.lower()
    assert "cannot exclude contamination in closed pretraining corpora" in text
    assert "All rows `licence_status=OK`: `true`" in text
    assert "`50` distinct evidence URLs across `50` rows" in text
    assert "| CC BY 4.0 | 48 | 0.9600 |" in text
    assert "| CC BY-SA 4.0 | 1 | 0.0200 |" in text
    assert "| CC0 1.0 | 1 | 0.0200 |" in text
    assert "| Accepted into recent_test (target reached) | 50 |" in text
    assert "| Not checked because target reached | 100 |" in text
    assert "| Reference PDFs | 37 |" in text
    assert "| Max overlap count among accepted pairs | 4 |" in text
    assert "`2612.14279` vs `2612.19880` (overlap count 4)" in text
    assert "five documented" not in text


def test_no_fabricated_approval_or_non_unknown_licence_claims(
    cards: dict[str, str], summary: dict
) -> None:
    raw_summary = SUMMARY_PATH.read_text(encoding="utf-8")
    assert not re.search(r'"approved"\s*:\s*true', raw_summary)
    assert not re.search(r'"approval_status"\s*:\s*"APPROVED"', raw_summary)
    for name, text in cards.items():
        assert not re.search(r"approved\s*[:=]\s*true", text, re.IGNORECASE), name
        assert "No team or guide approval is claimed." in text
        assert "Q-06b" in text and "Q-10" in text
        if name in BLOCKED_CARDS:
            assert "not approved" in text or "not an approval" in text or "not approved or active" in text or "not active and not approved" in text
            assert "M1-006 decision is use=none" in text
    # The cards are derived from the registry: blocked datasets remain UNKNOWN there
    # and only LimitGen permits evaluation.
    registry = load_registry(REGISTRY_PATH)
    for blocked in ("arxiv", "pubmed", "scitldr", "multixscience", "bagels"):
        assert registry[blocked].licence_spdx == "UNKNOWN"
        assert registry[blocked].commercial_ok is None
        assert registry[blocked].redistribution_ok is None
        assert registry[blocked].derivative_ok is None
    assert registry["limitgen"].licence_spdx == "CC-BY-4.0"
    assert registry["limitgen"].commercial_ok is True
