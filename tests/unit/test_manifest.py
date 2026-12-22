"""Contract tests for the frozen M1-005 seed corpus manifest."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from csmc07.manifest import (
    DEFAULT_MANIFEST_PATH,
    MANIFEST_FIELDS,
    TOPICS,
    ManifestError,
    assign_splits,
    assign_topic,
    load_manifest,
    manifest_summary,
    parse_bool,
    split_key,
    synthesis_topic_counts,
    validate_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
M1_004_CHECKS = REPO_ROOT / "results" / "M1-004" / "fulltext_checks.json"
M1_005_FETCH = REPO_ROOT / "results" / "M1-005" / "pdf_fetch.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    return load_manifest()


def test_manifest_columns_and_validate(rows):
    assert list(rows[0].keys()) == MANIFEST_FIELDS
    assert len(rows) == 26
    validate_manifest(rows)


def test_no_duplicate_arxiv_corpus_or_doi(rows):
    assert len({r["corpus_id"] for r in rows}) == len(rows)
    assert len({r["arxiv_id"] for r in rows}) == len(rows)
    dois = [r["doi"].strip().lower() for r in rows if r["doi"].strip() not in {"", "N/A"}]
    assert len(dois) == len(set(dois))


def test_split_sizes_and_gap_disjointness(rows):
    summary = manifest_summary(rows)
    assert summary["parser_test_count"] >= 15
    assert summary["gap_eval_total"] >= 20
    assert summary["gap_dev_test_overlap"] == 0
    dev = {r["arxiv_id"] for r in rows if parse_bool(r["in_gap_dev"])}
    test = {r["arxiv_id"] for r in rows if parse_bool(r["in_gap_test"])}
    assert dev and test and dev.isdisjoint(test)
    assert len(dev) + len(test) == summary["gap_eval_total"]


def test_three_synthesis_topics_each_5_to_8(rows):
    counts = synthesis_topic_counts(rows)
    assert set(counts) == set(TOPICS) == {
        "limitations_and_gaps",
        "summarization_evaluation",
        "scientific_literature",
    }
    for topic, count in counts.items():
        assert 5 <= count <= 8, f"{topic}: {count}"
    assert all(r["topic_tag"] in TOPICS for r in rows)


def test_all_rows_licensed_ok_with_sha256(rows):
    assert {r["licence_status"] for r in rows} == {"OK"}
    for r in rows:
        assert SHA256_RE.match(r["pdf_sha256"]), r["arxiv_id"]
        assert r["licence_evidence_url"].startswith(("http://", "https://"))
        assert r["licence_found"].strip()
        assert r["pdf_local_path"] == f"data/corpus_pdfs/{r['arxiv_id']}.pdf"
        assert r["year"] == r["published"][:4]


def test_hashes_match_m1_004_and_m1_005_reports(rows):
    by_id = {r["arxiv_id"]: r for r in rows}
    m1_004 = json.loads(M1_004_CHECKS.read_text(encoding="utf-8"))
    checked = 0
    for rec in m1_004["records"]:
        if rec["final_decision"] == "Y" or rec["arxiv_id"] in by_id:
            if rec["arxiv_id"] in by_id and by_id[rec["arxiv_id"]]["licence_status"] == "OK":
                assert by_id[rec["arxiv_id"]]["pdf_sha256"] == rec["pdf_sha256"]
                checked += 1
    assert checked >= 19

    fetch = json.loads(M1_005_FETCH.read_text(encoding="utf-8"))
    assert fetch["failures"] == 0 and fetch["sha256_mismatches"] == 0
    verified = {r["arxiv_id"]: r for r in fetch["records"] if r["state"] == "verified"}
    assert len(verified) == len(rows)
    for arxiv_id, rec in verified.items():
        assert by_id[arxiv_id]["pdf_sha256"] == rec["pdf_sha256"]
    assert any(r["fetch_source"] == "download" for r in fetch["records"])
    assert any(r["fetch_source"] == "cache_copy" for r in fetch["records"])


def test_assignment_is_reproducible_from_hash_seed(rows):
    base = [{"corpus_id": r["corpus_id"], "matched_groups": r["matched_groups"]} for r in rows]
    reassigned = assign_splits(base, seed=42)
    for expected, actual in zip(rows, reassigned):
        assert actual["corpus_id"] == expected["corpus_id"]
        assert actual["topic_tag"] == expected["topic_tag"] == assign_topic(expected["matched_groups"])
        for field in ("in_parser_testset", "in_gap_dev", "in_gap_test", "in_synthesis_set"):
            assert actual[field] is parse_bool(expected[field]), (expected["corpus_id"], field)
    assert split_key("C07-2609.05505", "parser", 42) != split_key("C07-2609.05505", "gap", 42)


def test_different_seed_changes_assignment(rows):
    base = [{"corpus_id": r["corpus_id"], "matched_groups": r["matched_groups"]} for r in rows]
    base_flag = [(r["in_parser_testset"], r["in_gap_dev"], r["in_gap_test"], r["in_synthesis_set"]) for r in rows]
    other = assign_splits(base, seed=43)
    other_flag = [(r["in_parser_testset"], r["in_gap_dev"], r["in_gap_test"], r["in_synthesis_set"]) for r in other]
    assert base_flag != other_flag


def _flags(rows):
    return [{k: r[k] for k in ("corpus_id", "matched_groups")} for r in rows]


def test_validation_rejects_overlap_duplicates_and_missing_sha(rows):
    overlap = [dict(r) for r in rows]
    both = next(r for r in overlap if parse_bool(r["in_gap_dev"]))
    both["in_gap_test"] = "true"
    with pytest.raises(ManifestError, match="both gap dev and gap test"):
        validate_manifest(overlap)

    dup_arxiv = [dict(r) for r in rows]
    dup_arxiv[1]["arxiv_id"] = dup_arxiv[0]["arxiv_id"]
    with pytest.raises(ManifestError, match="Duplicate arxiv_id"):
        validate_manifest(dup_arxiv)

    dup_doi = [dict(r) for r in rows]
    dup_doi[0]["doi"] = "10.1234/example"
    dup_doi[1]["doi"] = "10.1234/EXAMPLE"
    with pytest.raises(ManifestError, match="Duplicate doi"):
        validate_manifest(dup_doi)

    bad_sha = [dict(r) for r in rows]
    bad_sha[0]["pdf_sha256"] = ""
    with pytest.raises(ManifestError, match="pdf_sha256"):
        validate_manifest(bad_sha)


def test_validation_rejects_too_small_parser_and_synthesis(rows):
    small_parser = [dict(r) for r in rows]
    for r in small_parser:
        r["in_parser_testset"] = "false"
    with pytest.raises(ManifestError, match="Parser test set"):
        validate_manifest(small_parser)

    small_synth = [dict(r) for r in rows]
    for r in small_synth:
        if r["topic_tag"] == "scientific_literature":
            r["in_synthesis_set"] = "false"
    with pytest.raises(ManifestError, match="Synthesis"):
        validate_manifest(small_synth)

    too_many_synth = [dict(r) for r in rows]
    for r in too_many_synth:
        if r["topic_tag"] == "limitations_and_gaps":
            r["in_synthesis_set"] = "true"
    with pytest.raises(ManifestError, match="Synthesis topic"):
        validate_manifest(too_many_synth)


def test_parse_bool_and_topic_priority():
    assert parse_bool("true") is True and parse_bool("1") is True and parse_bool("yes") is True
    assert parse_bool("false") is False and parse_bool("") is False
    with pytest.raises(ManifestError):
        parse_bool("maybe")
    assert assign_topic("limitations_and_gaps; summarization; scientific_literature") == "limitations_and_gaps"
    assert assign_topic("summarization; scientific_literature") == "summarization_evaluation"
    assert assign_topic("scientific_literature; retrieval_and_multi_document") == "scientific_literature"
