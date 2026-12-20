"""Unit and evidence tests for the M1-009 contamination-controlled recent test set."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from csmc07.data.recent import (
    ALLOWED_CATEGORIES,
    MIN_RECENT_TEST_PAPERS,
    OK_LICENCE_LABELS,
    RECENT_TEST_FIELDS,
    TARGET_RECENT_TEST_PAPERS,
    ContaminationGateError,
    RecentTestSetError,
    build_identity_index,
    classify_licence_url,
    compute_cutoff,
    contamination_validity_status,
    dedupe_candidate_records,
    duplicate_report,
    eight_gram_overlap_sets,
    eight_grams,
    filter_ok_licensed,
    filter_recent_by_cutoff,
    find_duplicate_values,
    format_utc_z,
    identity_conflicts,
    is_after_cutoff,
    is_relevant_screening,
    licence_status_ok,
    load_recent_test_set,
    looks_english,
    normalize_arxiv_id,
    normalize_doi,
    normalize_title,
    parse_abs_metadata,
    parse_bool,
    parse_utc_timestamp,
    require_full_contamination_validity,
    screen_relevance,
    serialize_recent_rows,
    strip_publisher_boilerplate,
    strip_reference_section,
    substantive_eight_grams,
    substantive_text,
    summarize_recent_rows,
    validate_recent_rows,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = REPO_ROOT / "m1" / "data" / "recent_test_set.csv"
CUTOFF_PATH = REPO_ROOT / "results" / "M1-009" / "model_cutoffs.json"
SUMMARY_PATH = REPO_ROOT / "results" / "M1-009" / "summary.json"
SCREENING_PATH = REPO_ROOT / "results" / "M1-009" / "screening_log.json"
LICENCE_PATH = REPO_ROOT / "results" / "M1-009" / "licence_checks.json"
PDF_PATH = REPO_ROOT / "results" / "M1-009" / "pdf_checks.json"
CONTAMINATION_PATH = REPO_ROOT / "results" / "M1-009" / "contamination_check.json"
REPORT_PATH = REPO_ROOT / "m1" / "reports" / "CONTAMINATION_CONTROL.md"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CUTOFF_TS = "2026-10-30T04:34:32Z"
CUTOFF_DATE = "2026-10-30"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _valid_row(**overrides) -> dict[str, str]:
    row = {
        "arxiv_id": "2612.21019",
        "doi": "10.48550/arXiv.2612.21019",
        "title": "APREC: Adaptive Preservation with Residual Evidence-Grounded Correction",
        "submitted_date": "2026-12-13T18:00:11Z",
        "category": "cs.CL",
        "licence_status": "OK",
        "pdf_sha256": "a" * 64,
        "has_abstract": "true",
        "n_pages": "15",
        "versioned_id": "2612.21019v1",
        "licence_found": "CC BY 4.0",
        "licence_evidence_url": "https://arxiv.org/abs/2612.21019",
        "source_url": "https://arxiv.org/abs/2612.21019v1",
        "pdf_url": "https://arxiv.org/pdf/2612.21019v1",
        "pdf_local_path": "data/recent_pdfs/2612.21019.pdf",
        "text_chars": "70999",
        "abstract_chars": "1820",
        "relevance_score": "4",
        "matched_groups": "summarization; limitations_and_gaps",
        "matched_keywords": "benchmark; limitations; multi-document; summarization",
        "doi_source": "arxiv_issued",
        "split": "test",
        "selection_rank": "1",
    }
    row.update({k: str(v) for k, v in overrides.items()})
    return row


# ---------------------------------------------------------------------------
# Date cutoff helpers
# ---------------------------------------------------------------------------


def test_compute_cutoff_adds_explicit_margin_and_rejects_negative():
    result = compute_cutoff("2026-10-28T04:34:32Z", safety_margin_hours=48)
    assert result["cutoff_timestamp_utc"] == CUTOFF_TS
    assert result["cutoff_date"] == CUTOFF_DATE
    assert result["safety_margin_hours"] == 48
    assert result["base_utc"] == "2026-10-28T04:34:32Z"
    with pytest.raises(ValueError, match="non-negative"):
        compute_cutoff("2026-10-28T04:34:32Z", safety_margin_hours=-1)


def test_parse_and_format_utc_timestamps():
    parsed = parse_utc_timestamp("2026-10-30T04:34:32Z")
    assert parsed.tzinfo == timezone.utc
    assert format_utc_z(parsed) == "2026-10-30T04:34:32Z"
    assert format_utc_z(parse_utc_timestamp("2026-10-30T10:04:32+05:30")) == "2026-10-30T04:34:32Z"
    with pytest.raises(ValueError):
        parse_utc_timestamp("")
    with pytest.raises(ValueError):
        format_utc_z(datetime(2026, 10, 30, 4, 34, 32))


def test_date_filtering_is_strict_on_timestamp_and_date():
    kwargs = {"cutoff_timestamp_utc": CUTOFF_TS, "cutoff_date": CUTOFF_DATE}
    assert is_after_cutoff("2026-10-31T00:00:00Z", **kwargs) is True
    assert is_after_cutoff("2026-10-30T04:34:32Z", **kwargs) is False  # equal timestamp
    assert is_after_cutoff("2026-10-30T04:34:33Z", **kwargs) is False  # same cutoff date
    assert is_after_cutoff("2026-10-30T23:59:59Z", **kwargs) is False
    assert is_after_cutoff("2026-10-30T04:34:31Z", **kwargs) is False
    assert is_after_cutoff("2026-10-29T00:00:00Z", **kwargs) is False

    rows = [
        {"arxiv_id": "before", "submitted_date": "2026-10-30T04:34:31Z"},
        {"arxiv_id": "equal", "submitted_date": "2026-10-30T04:34:32Z"},
        {"arxiv_id": "same-day", "submitted_date": "2026-10-30T23:59:59Z"},
        {"arxiv_id": "after", "submitted_date": "2026-10-31T00:00:00Z"},
        {"published": "2026-12-01T00:00:00Z", "arxiv_id": "published-field"},
    ]
    kept = filter_recent_by_cutoff(rows, **kwargs)
    assert [r["arxiv_id"] for r in kept] == ["after", "published-field"]
    kept[0]["arxiv_id"] = "mutated"
    assert rows[3]["arxiv_id"] == "after"


# ---------------------------------------------------------------------------
# Licence classification and fail-closed filtering
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "label", "status"),
    [
        ("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0", "OK"),
        ("http://creativecommons.org/licenses/by-sa/4.0/", "CC BY-SA 4.0", "OK"),
        ("https://creativecommons.org/publicdomain/zero/1.0/", "CC0 1.0", "OK"),
        ("https://creativecommons.org/licenses/by-nc-nd/4.0/", "CC BY-NC-ND 4.0", "RESTRICTED"),
        ("https://creativecommons.org/licenses/by-nc-sa/4.0/", "CC BY-NC-SA 4.0", "RESTRICTED"),
        ("https://arxiv.org/licenses/nonexclusive-distrib/1.0/", "arXiv non-exclusive distribution 1.0", "RESTRICTED"),
        ("https://arxiv.org/licenses/assumed-1991-2003/", "arXiv assumed licence (1991-2003)", "RESTRICTED"),
    ],
)
def test_classify_licence_url_known(url, label, status):
    assert classify_licence_url(url) == (label, status)


def test_classify_licence_url_fails_closed_for_unknown_and_missing():
    assert classify_licence_url(None) == ("NONE_FOUND", "UNKNOWN")
    label, status = classify_licence_url("https://example.org/custom-licence", "<b>Some terms</b>")
    assert status == "UNKNOWN"
    assert label.startswith("UNRECOGNISED: https://example.org/custom-licence")
    assert "Some terms" in label


def test_filter_ok_licensed_only_keeps_status_ok_and_returns_copies():
    rows = [
        {"arxiv_id": "a", "licence_status": "OK"},
        {"arxiv_id": "b", "licence_status": "RESTRICTED"},
        {"arxiv_id": "c", "licence_status": "UNKNOWN"},
        {"arxiv_id": "d", "licence_status": "ok"},
        {"arxiv_id": "e", "licence_status": ""},
        {"arxiv_id": "f"},
    ]
    kept = filter_ok_licensed(rows)
    assert [r["arxiv_id"] for r in kept] == ["a", "d"]
    kept[0]["licence_status"] = "RESTRICTED"
    assert rows[0]["licence_status"] == "OK"
    assert licence_status_ok("OK") is True
    assert licence_status_ok("RESTRICTED") is False
    assert licence_status_ok(None) is False


def test_parse_abs_metadata_extracts_title_abstract_and_licence():
    page = (
        '<html><body>'
        '<h1 class="title mathjax"><span class="descriptor">Title:</span> A Test Paper</h1>'
        '<blockquote class="abstract mathjax"><span class="descriptor">Abstract:</span> '
        'We study scientific literature &amp; gap identification.</blockquote>'
        '<div class="abs-license">'
        '<a href="https://creativecommons.org/licenses/by/4.0/" rel="license">view license</a>'
        '</div></body></html>'
    )
    parsed = parse_abs_metadata(page)
    assert parsed["title"] == "A Test Paper"
    assert parsed["abstract"] == "We study scientific literature & gap identification."
    assert parsed["licence_url"] == "https://creativecommons.org/licenses/by/4.0/"
    found, status = classify_licence_url(parsed["licence_url"], parsed["licence_text"] or "")
    assert (found, status) == ("CC BY 4.0", "OK")
    empty = parse_abs_metadata("<html><body>no metadata</body></html>")
    assert empty == {"title": None, "abstract": None, "licence_url": None, "licence_text": None}


# ---------------------------------------------------------------------------
# Identity normalisation, duplicates and revised-version collapse
# ---------------------------------------------------------------------------


def test_normalizers_and_identity_conflicts():
    assert normalize_arxiv_id("https://arxiv.org/abs/2612.21019v2") == "2612.21019"
    assert normalize_arxiv_id("https://arxiv.org/pdf/2612.21019v1.pdf") == "2612.21019"
    assert normalize_title("  APREC: A Test—Paper! ") == "aprec a test paper"
    assert normalize_doi("https://doi.org/10.48550/arXiv.2612.21019") == "10.48550/arxiv.2612.21019"
    assert normalize_doi("N/A") == ""

    refs = [
        {
            "arxiv_id": "2611.00001",
            "title": "Reference Paper on Summarization",
            "doi": "10.1000/ref.1",
        }
    ]
    assert identity_conflicts({"arxiv_id": "2611.00001v3"}, refs) == ["arxiv_id"]
    assert identity_conflicts({"title": "reference paper on summarization"}, refs) == ["normalized_title"]
    assert identity_conflicts({"doi": "10.1000/REF.1"}, refs) == ["doi"]
    assert identity_conflicts(
        {
            "arxiv_id": "2612.99999",
            "title": "Different paper",
            "doi": "10.1000/other",
        },
        refs,
    ) == []
    # A pre-built index gives the same result as a row list.
    built = build_identity_index(refs)
    assert identity_conflicts({"title": "Reference Paper on Summarization"}, built) == [
        "normalized_title"
    ]


def test_duplicate_detection_across_id_title_and_doi():
    rows = [
        {"arxiv_id": "2612.00001v1", "title": "Same: Title", "doi": "10.1000/x"},
        {"arxiv_id": "2612.00001", "title": "same title", "doi": "https://doi.org/10.1000/X"},
        {"arxiv_id": "2612.00002", "title": "Unique Paper", "doi": "N/A"},
    ]
    report = duplicate_report(rows)
    assert list(report["arxiv_id"].values()) == [["2612.00001", "2612.00001"]]
    assert list(report["normalized_title"].values()) == [["2612.00001", "2612.00001"]]
    assert report["doi"] == {"10.1000/x": ["2612.00001", "2612.00001"]}
    assert find_duplicate_values(rows, "normalized_title") == {
        "same title": ["2612.00001", "2612.00001"]
    }
    with pytest.raises(ValueError, match="Unsupported identity field"):
        find_duplicate_values(rows, "unknown")


def test_dedupe_collapses_revised_versions_to_latest_version():
    records = [
        {
            "arxiv_id": "2612.00001",
            "versioned_id": "2612.00001v1",
            "title": "Early Title",
            "updated": "2026-11-01T00:00:00Z",
            "source_queries": ["query_a"],
        },
        {
            "arxiv_id": "2612.00001v2",
            "versioned_id": "2612.00001v2",
            "title": "Final Title",
            "updated": "2026-11-05T00:00:00Z",
            "source_queries": ["query_b", "query_a"],
        },
        {
            "arxiv_id": "2612.00002",
            "versioned_id": "2612.00002v1",
            "title": "Unchanged",
            "updated": "2026-11-02T00:00:00Z",
            "source_queries": ["query_c"],
        },
    ]
    deduped = dedupe_candidate_records(records)
    assert [r["arxiv_id"] for r in deduped] == ["2612.00001", "2612.00002"]
    first = deduped[0]
    assert first["versioned_id"] == "2612.00001v2"
    assert first["title"] == "Final Title"
    assert first["versioned_aliases"] == ["2612.00001v1", "2612.00001v2"]
    assert first["collapsed_version_rows"] == 1
    assert first["source_queries"] == ["query_a", "query_b"]
    assert first["title_changed_across_versions"] is True
    assert deduped[1]["collapsed_version_rows"] == 0
    assert deduped[1]["title_changed_across_versions"] is False

    with pytest.raises(RecentTestSetError, match="without arXiv id"):
        dedupe_candidate_records([{"title": "missing id"}])


# ---------------------------------------------------------------------------
# Relevance / English / metadata
# ---------------------------------------------------------------------------


def test_relevance_screening_requires_two_groups_including_core_group():
    result = screen_relevance(
        "Scientific literature summarization",
        "We identify limitations and research gaps and evaluate retrieval-augmented LLMs.",
    )
    assert result["relevance_score"] == len(result["matched_groups"])
    assert result["relevance_score"] >= 2
    assert result["matched_keywords"]
    assert is_relevant_screening(result["matched_groups"]) is True

    assert is_relevant_screening([]) is False
    assert is_relevant_screening(["evaluation_and_benchmarking"]) is False
    assert (
        is_relevant_screening(
            ["evaluation_and_benchmarking", "transformers_and_language_models"]
        )
        is False
    )
    assert is_relevant_screening(["summarization", "evaluation_and_benchmarking"]) is True
    assert is_relevant_screening(["limitations_and_gaps", "retrieval_and_multi_document"]) is True


def test_looks_english_heuristic():
    english = (
        "This paper summarizes the evidence in the literature and the results of the "
        "evaluation for the model that is used in the pipeline with the data from the "
        "benchmark and the comparison of the methods in this study of the problem."
    )
    assert looks_english(english) is True
    chinese = "本文提出了一种用于科学文献摘要和局限性识别的检索增强大语言模型方法，并在多个基准数据集上进行了评估。" * 10
    assert looks_english(chinese) is False


def test_parse_bool_values_and_errors():
    assert parse_bool("true") is True and parse_bool("1") is True and parse_bool(True) is True
    assert parse_bool("false") is False and parse_bool("") is False and parse_bool(False) is False
    with pytest.raises(RecentTestSetError, match="Invalid boolean"):
        parse_bool("maybe")


# ---------------------------------------------------------------------------
# 8-gram and substantive contamination checks
# ---------------------------------------------------------------------------

_REF_MAIN = (
    "We present a new method for scientific document summarization using retrieval. "
    "The method identifies limitations and research gaps in the available evidence."
)
_BOILERPLATE_AND_REFERENCES = (
    "Permission to make digital or hard copies of all or part of this work for personal or\n"
    "classroom use is granted without fee provided that copies are not made or distributed\n"
    "for profit or commercial advantage and that copies bear this notice and the full citation\n"
    "on the first page. Copyrights for components of this work owned by others than the\n"
    "author(s) must be honored.\n"
    "Conference acronym 'XX, Woodstock, NY\n"
    "© 2026 Copyright held by the owner/author(s). Publication rights licensed to ACM.\n"
    "ACM ISBN 978-x-xxxx-xxxx-x/YYYY/MM\n"
    "https://doi.org/XXXXXXX.XXXXXXX\n"
    "Keywords\n"
    "References\n"
    "Smith, J. 2020. A prior paper about scientific document summarization. In Proceedings.\n"
)


def test_eight_grams_normalize_and_handle_boundaries():
    grams = eight_grams("Alpha, beta! Gamma delta epsilon zeta eta theta iota.")
    assert grams == {
        "alpha beta gamma delta epsilon zeta eta theta",
        "beta gamma delta epsilon zeta eta theta iota",
    }
    assert eight_grams("too short text") == set()
    with pytest.raises(ValueError, match="n must be >= 1"):
        eight_grams("some text here", n=0)


def test_substantive_cleaning_removes_boilerplate_and_references_only():
    cleaned = substantive_text(_REF_MAIN + "\n" + _BOILERPLATE_AND_REFERENCES)
    assert "We present a new method for scientific document summarization" in cleaned
    assert "Permission to make digital" not in cleaned
    assert "Conference acronym" not in cleaned
    assert "ACM ISBN" not in cleaned
    assert "Smith, J. 2020" not in cleaned
    assert strip_reference_section("Body text\nReferences\nA. Citation 2020").strip() == "Body text"
    # A permission line without any template end marker only drops that one line.
    plain = "Before line\nPermission to make digital or hard copies of all or part of this work\nAfter line"
    stripped = strip_publisher_boilerplate(plain)
    assert "Permission" not in stripped
    assert "Before line" in stripped and "After line" in stripped


def test_substantive_eight_grams_ignore_numeric_noise_and_shared_boilerplate():
    numeric = " ".join(str(i) for i in range(1, 40))
    assert eight_grams(numeric)
    assert substantive_eight_grams(numeric) == set()

    substantive_ref = substantive_eight_grams(_REF_MAIN + "\n" + _BOILERPLATE_AND_REFERENCES)
    boilerplate_only = substantive_eight_grams(_BOILERPLATE_AND_REFERENCES)
    assert eight_gram_overlap_sets(substantive_ref, boilerplate_only)["overlap_count"] == 0
    # Raw full-text n-grams do flag the shared template/reference boilerplate.
    raw_ref = eight_grams(_REF_MAIN + "\n" + _BOILERPLATE_AND_REFERENCES)
    raw_boiler = eight_grams(_BOILERPLATE_AND_REFERENCES)
    assert eight_gram_overlap_sets(raw_ref, raw_boiler)["overlap_count"] > 0

    copied = substantive_eight_grams(_REF_MAIN + "\n" + _BOILERPLATE_AND_REFERENCES)
    assert eight_gram_overlap_sets(substantive_ref, copied)["overlap_count"] == len(
        substantive_ref
    )


def test_eight_gram_overlap_statistics_and_hash():
    text_a = "one two three four five six seven eight nine ten"
    text_b = "one two three four five six seven eight eleven twelve"
    overlap = eight_gram_overlap_sets(eight_grams(text_a), eight_grams(text_b))
    assert overlap["overlap_count"] == 1
    assert overlap["fraction_of_a"] == pytest.approx(1 / 3)
    assert overlap["fraction_of_b"] == pytest.approx(1 / 3)
    assert SHA256_RE.match(overlap["overlap_sha256"])
    disjoint = eight_gram_overlap_sets(eight_grams(text_a), eight_grams("completely other words"))
    assert disjoint["overlap_count"] == 0
    assert disjoint["overlap_sha256"] == ""


# ---------------------------------------------------------------------------
# validate_recent_rows policy rejection cases
# ---------------------------------------------------------------------------


def test_valid_row_passes_validation_without_minimum():
    validate_recent_rows(
        [_valid_row()],
        cutoff_timestamp_utc=CUTOFF_TS,
        cutoff_date=CUTOFF_DATE,
        min_papers=1,
        require_minimum=False,
    )


def test_validation_rejects_shortfall_and_never_lowers_minimum():
    with pytest.raises(RecentTestSetError, match="below the required minimum 30"):
        validate_recent_rows(
            [_valid_row()],
            cutoff_timestamp_utc=CUTOFF_TS,
            cutoff_date=CUTOFF_DATE,
        )
    assert MIN_RECENT_TEST_PAPERS == 30
    assert TARGET_RECENT_TEST_PAPERS == 50


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"submitted_date": "2026-10-30T04:34:32Z"}, "not strictly after cutoff"),
        ({"submitted_date": "2026-10-30T23:59:59Z"}, "not strictly after cutoff"),
        ({"submitted_date": "not-a-date"}, "invalid submitted_date"),
        ({"category": "cs.CV"}, "category"),
        ({"licence_status": "RESTRICTED"}, "licence_status must be OK"),
        ({"licence_status": "UNKNOWN"}, "licence_status must be OK"),
        ({"licence_found": "CC BY-NC-ND 4.0"}, "licence_found"),
        ({"licence_found": "UNKNOWN"}, "licence_found"),
        ({"pdf_sha256": "xyz"}, "pdf_sha256"),
        ({"has_abstract": "false"}, "has_abstract must be true"),
        ({"has_abstract": "maybe"}, "invalid has_abstract"),
        ({"n_pages": "0"}, "n_pages must be > 0"),
        ({"text_chars": "3000"}, "text_chars"),
        ({"abstract_chars": "149"}, "abstract_chars"),
        ({"relevance_score": "1"}, "relevance screening failed"),
        ({"matched_groups": "evaluation_and_benchmarking"}, "relevance screening failed"),
        ({"matched_groups": "unknown_group"}, "unknown matched_groups"),
        ({"matched_keywords": ""}, "matched_keywords must be non-empty"),
        ({"split": "train"}, "split must be 'test'"),
        ({"split": "dev"}, "split must be 'test'"),
        ({"selection_rank": "0"}, "selection_rank must be positive"),
        ({"versioned_id": "2612.99999v1"}, "versioned_id"),
        ({"pdf_local_path": "data/corpus_pdfs/2612.21019.pdf"}, "pdf_local_path"),
        ({"pdf_local_path": "data/recent_pdfs/2612.21019.txt"}, "pdf_local_path"),
        ({"doi_source": "manual"}, "doi_source"),
        ({"doi_source": "arxiv_issued", "doi": "10.48550/arXiv.2612.99999"}, "arxiv_issued DOI"),
        ({"arxiv_id": "2612.21019v1", "versioned_id": "2612.21019v1"}, "arxiv_id must be lowercase versionless"),
        ({"title": "   "}, "empty title"),
        ({"licence_evidence_url": "ftp://example.org/x"}, "licence_evidence_url must be an http"),
    ],
)
def test_validation_rejects_policy_violations(overrides, match):
    with pytest.raises(RecentTestSetError, match=match):
        validate_recent_rows(
            [_valid_row(**overrides)],
            cutoff_timestamp_utc=CUTOFF_TS,
            cutoff_date=CUTOFF_DATE,
            min_papers=1,
        )


def test_validation_rejects_missing_columns_and_duplicates():
    row = _valid_row()
    missing = dict(row)
    missing.pop("pdf_sha256")
    # validate_recent_rows indexes required fields; load_recent_test_set checks headers.
    broken_csv = REPO_ROOT / "results" / "M1-009" / "_synthetic_missing_columns.csv"
    try:
        broken_csv.write_text("arxiv_id,title\n2612.21019,Only title\n", encoding="utf-8")
        with pytest.raises(RecentTestSetError, match="missing columns"):
            load_recent_test_set(broken_csv)
    finally:
        broken_csv.unlink(missing_ok=True)

    with pytest.raises(RecentTestSetError, match="missing columns"):
        validate_recent_rows(
            [missing],
            cutoff_timestamp_utc=CUTOFF_TS,
            cutoff_date=CUTOFF_DATE,
            min_papers=1,
        )

    # Duplicate arxiv id.
    dup_id = _valid_row()
    dup_id["title"] = "Different title"
    dup_id["doi"] = "10.1000/other"
    with pytest.raises(RecentTestSetError, match="Duplicate arxiv_id"):
        validate_recent_rows(
            [row, dup_id],
            cutoff_timestamp_utc=CUTOFF_TS,
            cutoff_date=CUTOFF_DATE,
            min_papers=1,
        )

    # Duplicate normalized title.
    dup_title = _valid_row(
        arxiv_id="2612.21020",
        versioned_id="2612.21020v1",
        doi="10.1000/other",
        title="  APREC:  adaptive preservation with residual evidence-grounded correction! ",
    )
    with pytest.raises(RecentTestSetError, match="Duplicate normalized title"):
        validate_recent_rows(
            [row, dup_title],
            cutoff_timestamp_utc=CUTOFF_TS,
            cutoff_date=CUTOFF_DATE,
            min_papers=1,
        )

    # Duplicate DOI.
    dup_doi = _valid_row(
        arxiv_id="2612.21020",
        versioned_id="2612.21020v1",
        title="A completely different title",
        doi="10.48550/arXiv.2612.21019",
    )
    with pytest.raises(RecentTestSetError, match="Duplicate DOI"):
        validate_recent_rows(
            [row, dup_doi],
            cutoff_timestamp_utc=CUTOFF_TS,
            cutoff_date=CUTOFF_DATE,
            min_papers=1,
        )


def test_serialize_and_summary_round_trip():
    rows = [_valid_row(), _valid_row(arxiv_id="2612.21020", versioned_id="2612.21020v1", title="Second paper", doi="10.1000/second", split="test", selection_rank="2")]
    text = serialize_recent_rows(rows)
    parsed = list(csv.DictReader(text.splitlines()))
    assert list(parsed[0].keys()) == RECENT_TEST_FIELDS
    assert [r["arxiv_id"] for r in parsed] == ["2612.21019", "2612.21020"]
    summary = summarize_recent_rows(parsed)
    assert summary["papers"] == 2
    assert summary["paper_counts_by_category"] == {"cs.CL": 2}
    assert summary["paper_counts_by_licence_found"] == {"CC BY 4.0": 2}
    assert summary["paper_counts_by_relevance_score"] == {"4": 2}


# ---------------------------------------------------------------------------
# Tracked deliverable and evidence consistency
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    return load_recent_test_set(CSV_PATH)


@pytest.fixture(scope="module")
def cutoffs() -> dict:
    return _load_json(CUTOFF_PATH)


@pytest.fixture(scope="module")
def summary() -> dict:
    return _load_json(SUMMARY_PATH)


@pytest.fixture(scope="module")
def screening() -> dict:
    return _load_json(SCREENING_PATH)


@pytest.fixture(scope="module")
def licences() -> dict:
    return _load_json(LICENCE_PATH)


@pytest.fixture(scope="module")
def pdfs() -> dict:
    return _load_json(PDF_PATH)


@pytest.fixture(scope="module")
def contamination() -> dict:
    return _load_json(CONTAMINATION_PATH)


def test_tracked_csv_schema_policy_and_minimums(rows, cutoffs, summary):
    assert list(rows[0].keys()) == RECENT_TEST_FIELDS
    assert len(rows) == 50
    assert len(rows) >= MIN_RECENT_TEST_PAPERS
    assert len(rows) >= TARGET_RECENT_TEST_PAPERS
    cutoff_ts = cutoffs["cutoff_timestamp_utc"]
    cutoff_date = cutoffs["cutoff_date"]
    assert cutoff_ts == CUTOFF_TS and cutoff_date == CUTOFF_DATE
    validate_recent_rows(
        rows,
        cutoff_timestamp_utc=cutoff_ts,
        cutoff_date=cutoff_date,
        min_papers=MIN_RECENT_TEST_PAPERS,
        require_minimum=True,
    )
    assert all(r["category"] in ALLOWED_CATEGORIES for r in rows)
    assert {r["licence_status"] for r in rows} == {"OK"}
    assert {r["licence_found"] for r in rows} <= set(OK_LICENCE_LABELS)
    assert all(r["split"] == "test" for r in rows)
    assert all(SHA256_RE.match(r["pdf_sha256"]) for r in rows)
    assert all(r["versioned_id"].startswith(r["arxiv_id"] + "v") for r in rows)
    assert all(r["pdf_local_path"] == f"data/recent_pdfs/{r['arxiv_id']}.pdf" for r in rows)
    assert all(r["licence_evidence_url"] == f"https://arxiv.org/abs/{r['arxiv_id']}" for r in rows)
    assert all(r["source_url"] == f"https://arxiv.org/abs/{r['versioned_id']}" for r in rows)
    assert all(r["pdf_url"] == f"https://arxiv.org/pdf/{r['versioned_id']}" for r in rows)
    assert [r["selection_rank"] for r in rows] == [str(i) for i in range(1, 51)]
    assert not any(any(v for v in group.values()) for group in duplicate_report(rows).values())
    for row in rows:
        if row["doi_source"] == "arxiv_issued":
            assert normalize_doi(row["doi"]) == f"10.48550/arxiv.{row['arxiv_id']}"
        else:
            assert row["doi_source"] == "arxiv_api"
            assert normalize_doi(row["doi"]) != f"10.48550/arxiv.{row['arxiv_id']}"
    assert summary["accepted_count"] == len(rows) == 50
    assert summary["row_summary"] == summarize_recent_rows(rows)
    assert summary["duplicate_identity"] == {}


def test_cutoff_evidence_recomputation_and_ollama_blocker(cutoffs, summary):
    base = max(
        parse_utc_timestamp(cutoffs["max_documented_model_cutoff_utc"]),
        parse_utc_timestamp(cutoffs["max_training_dataset_published_utc"]),
    )
    recomputed = compute_cutoff(
        format_utc_z(base), safety_margin_hours=cutoffs["safety_margin_hours"]
    )
    assert cutoffs["cutoff_base_utc"] == format_utc_z(base) == "2026-10-28T04:34:32Z"
    assert cutoffs["cutoff_timestamp_utc"] == recomputed["cutoff_timestamp_utc"] == CUTOFF_TS
    assert cutoffs["cutoff_date"] == recomputed["cutoff_date"] == CUTOFF_DATE
    assert cutoffs["safety_margin_hours"] == 48
    assert cutoffs["max_documented_model_cutoff_utc"] == "2021-12-15T06:35:29Z"
    assert cutoffs["max_training_dataset_published_utc"] == "2026-10-28T04:34:32Z"

    models = {m["id"]: m for m in cutoffs["models"]}
    assert set(models) == {"t5", "bart", "pegasus", "led", "longt5", "ollama_local_llm"}
    for model_id in ("t5", "bart", "pegasus", "led", "longt5"):
        model = models[model_id]
        assert model["cutoff_status"] == "PROXY"
        assert model["cutoff_used_utc"] == model["source_paper_published_utc"]
        assert model["cutoff_source_url"].startswith("https://arxiv.org/abs/")
        assert model["cutoff_used_utc"] <= cutoffs["max_documented_model_cutoff_utc"]
        assert model["checkpoint_metadata"]
        assert all(
            card["http_status"] == 200 and SHA256_RE.match(card["readme_sha256"])
            for card in model["checkpoint_metadata"]
        )
    ollama = models["ollama_local_llm"]
    assert ollama["cutoff_status"] == "PENDING-EXTERNAL"
    assert ollama["cutoff_used_utc"] is None
    assert "Q-07" in ollama["blocker"]
    assert cutoffs["valid_for_all_evaluated_models"] is False
    assert cutoffs["all_evaluated_model_cutoffs_recorded"] is False
    assert summary["cutoff"]["valid_for_all_evaluated_models"] is False
    assert any("closed-model" in c or "closed-corpus" in c for c in summary["caveats"])


def test_tracked_csv_traceability_and_evidence_counts(
    rows, summary, screening, licences, pdfs, contamination
):
    assert summary["outputs"]["csv_sha256"] == _sha256(CSV_PATH)
    assert summary["outputs"]["csv_bytes"] == CSV_PATH.stat().st_size
    assert summary["outputs"]["csv_path"] == "m1/data/recent_test_set.csv"
    for name, meta in summary["evidence_files"].items():
        path = REPO_ROOT / "results" / "M1-009" / name
        assert meta["sha256"] == _sha256(path), name
        assert meta["bytes"] == path.stat().st_size

    prefilter = screening["prefilter"]
    checked = screening["checked_candidates"]
    accepted = [e for e in checked if e["accepted"]]
    rejected = [e for e in checked if not e["accepted"]]
    assert prefilter["counts"] == {
        "category_not_allowed": 210,
        "passed_prefilter": 231,
        "relevance_screening_failed": 324,
    }
    assert prefilter["records_total"] == 765
    assert prefilter["passed"] == 231 == len(checked) + screening["not_checked_due_to_target_reached"]
    assert len(checked) == len(screening["checked_candidates"]) == summary["checked_candidates"] == 131
    assert screening["not_checked_due_to_target_reached"] == summary["not_checked_due_to_target_reached"] == 100
    assert len(accepted) == len(rows) == screening["accepted_count"] == 50
    assert screening["minimum_required"] == 30 and screening["target"] == 50
    assert screening["minimum_met"] is True and screening["target_met"] is True
    assert screening["validation_error"] is None and screening["accepted_csv_sha256"] == _sha256(CSV_PATH)
    rejected_counts = {}
    for entry in rejected:
        rejected_counts[entry["rejection_reason"]] = rejected_counts.get(entry["rejection_reason"], 0) + 1
    assert rejected_counts == {"licence_restricted": 68, "reference_8gram_overlap": 13}
    assert screening["rejected_reason_counts"] == summary["rejected_reason_counts"] == rejected_counts
    assert [e["arxiv_id"] for e in accepted] == [r["arxiv_id"] for r in rows]
    assert [int(e["selection_rank"]) for e in accepted] == list(range(1, 51))

    assert licences["checked_count"] == len(licences["records"]) == 131
    assert licences["status_counts"] == {"OK": 63, "RESTRICTED": 68}
    assert licences["licence_found_counts"] == {
        "CC BY 4.0": 61,
        "CC BY-NC-ND 4.0": 9,
        "CC BY-NC-SA 4.0": 4,
        "CC BY-SA 4.0": 1,
        "CC0 1.0": 1,
        "arXiv non-exclusive distribution 1.0": 55,
    }
    assert pdfs["downloaded_count"] == len(pdfs["records"]) == 63
    lic_by_id = {r["arxiv_id"]: r for r in licences["records"]}
    pdf_by_id = {r["arxiv_id"]: r for r in pdfs["records"]}
    cont_by_id = {r["arxiv_id"]: r for r in contamination["candidate_checks"]}
    # Every PDF check belongs to an OK-licensed candidate; restricted candidates never got one.
    assert all(lic_by_id[r["arxiv_id"]]["licence_status"] == "OK" for r in pdfs["records"])
    for row in rows:
        aid = row["arxiv_id"]
        lic = lic_by_id[aid]
        pdf = pdf_by_id[aid]
        assert lic["licence_status"] == "OK"
        assert lic["licence_found"] == row["licence_found"]
        assert lic["title_matches_snapshot"] is True
        assert lic["abstract_matches_snapshot"] is True
        assert lic["http_status"] == 200 and lic["error"] is None
        assert pdf["pdf_sha256"] == row["pdf_sha256"]
        assert str(pdf["n_pages"]) == row["n_pages"]
        assert str(pdf["text_chars"]) == row["text_chars"]
        assert pdf["magic_ok"] is True and pdf["english"] is True
        assert cont_by_id[aid]["identity_conflicts"] == []
        assert cont_by_id[aid]["reference_8gram_overlap_count"] == 0
        assert cont_by_id[aid]["raw_reference_8gram_overlap_count"] is not None


def test_contamination_gate_blocks_full_validity_until_all_model_cutoffs_recorded(
    cutoffs, summary
):
    status = contamination_validity_status(cutoffs)
    assert status["status"] == "PARTIAL"
    assert status["full_contamination_validity"] is False
    assert status["m3_112_full_claim_permitted"] is False
    assert status["valid_for_all_evaluated_models"] is False
    assert status["all_evaluated_model_cutoffs_recorded"] is False
    assert [m["id"] for m in status["pending_model_cutoffs"]] == ["ollama_local_llm"]
    assert any("Q-07" in blocker for blocker in status["blockers"])
    assert status["closed_model_caveat_required"] is True
    with pytest.raises(ContaminationGateError, match="Q-07"):
        require_full_contamination_validity(cutoffs)
    # The summarized cutoff block also fails closed (no all-recorded flag).
    assert contamination_validity_status(summary["cutoff"])["full_contamination_validity"] is False
    with pytest.raises(ContaminationGateError):
        require_full_contamination_validity(summary["cutoff"])


def test_contamination_gate_requires_complete_cutoffs_but_keeps_closed_model_caveat():
    complete = {
        "valid_for_all_evaluated_models": True,
        "all_evaluated_model_cutoffs_recorded": True,
        "pending_model_cutoffs": [],
    }
    status = require_full_contamination_validity(complete)
    assert status["status"] == "FULL"
    assert status["full_contamination_validity"] is True
    assert status["m3_112_full_claim_permitted"] is True
    assert status["blockers"] == []
    assert status["closed_model_caveat_required"] is True

    inconsistent = {
        "valid_for_all_evaluated_models": True,
        "all_evaluated_model_cutoffs_recorded": True,
        "pending_model_cutoffs": [{"id": "ollama_local_llm", "blocker": "Q-07"}],
    }
    with pytest.raises(ContaminationGateError, match="ollama_local_llm"):
        require_full_contamination_validity(inconsistent)
    for bad in (
        {"valid_for_all_evaluated_models": False, "pending_model_cutoffs": []},
        {"valid_for_all_evaluated_models": True, "all_evaluated_model_cutoffs_recorded": False},
        {"valid_for_all_evaluated_models": True},
    ):
        assert contamination_validity_status(bad)["full_contamination_validity"] is False


def test_contamination_gate_rejects_non_mapping():
    with pytest.raises(TypeError, match="mapping"):
        contamination_validity_status([])  # type: ignore[arg-type]


def test_contamination_evidence_and_report_caveats(contamination, summary):
    assert contamination["reference_pdfs"]["count"] == 37
    assert contamination["reference_identity"]["unique_arxiv_ids"] == 37
    assert contamination["reference_pdfs"]["ngram_union_size"] == 273462
    assert contamination["reference_pdfs"]["raw_ngram_union_size"] == 464180
    cross = contamination["accepted_cross_check"]
    assert cross["accepted_count"] == 50
    assert cross["accepted_vs_reference_identity_conflicts"] == {}
    assert cross["accepted_vs_reference_8gram_overlap_count"] == 0
    assert cross["accepted_duplicate_identity"] == {}
    assert cross["accepted_pairwise_8gram_overlap_pairs"] == 25
    assert len(cross["accepted_pairwise_8gram_overlap_pair_details"]) == 25
    assert max(x["overlap_count"] for x in cross["accepted_pairwise_8gram_overlap_pair_details"]) == 4
    assert summary["pairwise_8gram_overlap_pairs"] == 25
    assert "closed-corpus/closed-model" in contamination["caveat"]
    assert "closed" in (contamination["caveat"] or "").lower()

    report = REPORT_PATH.read_text(encoding="utf-8")
    for marker in (
        CUTOFF_TS,
        CUTOFF_DATE,
        "PENDING-EXTERNAL",
        "Q-07",
        "8-gram",
        "closed",
        "30",
        "50",
        "CC BY-SA 4.0",
        "CC0 1.0",
    ):
        assert marker in report
