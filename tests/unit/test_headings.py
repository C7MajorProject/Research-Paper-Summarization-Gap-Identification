"""Tests for heading normaliser (M2-020; DATA_AND_API_CONTRACTS §5)."""
from __future__ import annotations

import pytest

from csmc07.parsing.headings import normalize_heading, strip_numbering

# (raw heading, expected heading_norm)
CASES = [
    # Introduction family
    ("1 Introduction", "introduction"),
    ("1. Introduction", "introduction"),
    ("B.1 Introduction", "introduction"),
    ("I. Introduction", "introduction"),
    ("A. Introduction", "introduction"),
    ("INTRODUCTION", "introduction"),
    ("1 Background", "introduction"),
    ("Background and Motivation", "introduction"),
    # Related work
    ("2 Related Work", "related_work"),
    ("A.2 Related Work", "related_work"),
    ("II. RELATED WORK", "related_work"),
    ("2.1 Related Work", "related_work"),
    ("Related Works", "related_work"),
    ("3 Literature Review", "related_work"),
    # Method
    ("3 Method", "method"),
    ("3.1 Methodology", "method"),
    ("4 Proposed Approach", "method"),
    ("Model Architecture", "method"),
    ("IV. Our Framework", "method"),
    ("3.2 The Proposed Model", "method"),
    # Experiments / results / discussion
    ("4 Experiments", "experiments"),
    ("4.1 Experimental Setup", "experiments"),
    ("Evaluation", "experiments"),
    ("5 Results", "results"),
    ("5.1 Results and Analysis", "results"),  # "results" checked before "analysis"
    ("6 Discussion", "discussion"),
    ("6.1 Discussion and Analysis", "discussion"),
    # Limitations & future work
    ("5.2 Limitations and Future Work", "limitations"),
    ("Limitations", "limitations"),
    ("7 Limitations of the Study", "limitations"),
    ("6 Future Work", "future_work"),
    ("6.1 Future Directions", "future_work"),
    ("Future Scope", "future_work"),
    ("Outlook", "future_work"),
    # Conclusion
    ("7 Conclusion", "conclusion"),
    ("Conclusions", "conclusion"),
    ("VIII. Concluding Remarks", "conclusion"),
    # Abstract
    ("Abstract", "abstract"),
    ("ABSTRACT", "abstract"),
    # Other
    ("Acknowledgments", "other"),
    ("Acknowledgements", "other"),
    ("Appendix A", "other"),
    ("A. Appendix", "other"),
    ("Author Contributions", "other"),
    ("Data Availability", "other"),
    # References (special token)
    ("References", "references"),
    ("REFERENCES", "references"),
    ("8 References", "references"),
    ("Bibliography", "references"),
    ("Works Cited", "references"),
    # Punctuation/unicode tolerated
    ("5.2. Limitations & Future Work", "limitations"),
    ("3.  Method:  A Survey", "method"),
]


@pytest.mark.parametrize(("raw", "expected"), CASES)
def test_normalize_heading(raw: str, expected: str):
    assert normalize_heading(raw) == expected


def test_case_count_at_least_40():
    assert len(CASES) >= 40


@pytest.mark.parametrize("raw", ["", "   ", None, "\n\t"])
def test_empty_inputs_return_none(raw):
    assert normalize_heading(raw) is None


def test_unknown_heading_is_other():
    assert normalize_heading("Zebra Stripes") == "other"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1 Introduction", "Introduction"),
        ("1.2.3 Details", "Details"),
        ("II. RELATED WORK", "RELATED WORK"),
        ("IV. Evaluation", "Evaluation"),
        ("A. Introduction", "Introduction"),
        ("Introduction", "Introduction"),
        ("  5.2  Limitations ", "Limitations"),
        ("XII. Conclusion", "Conclusion"),
        ("A.1 Details", "Details"),
        ("A.1.2 Results", "Results"),
        ("B.5 Method", "Method"),
        ("C.1 Failure Case Study", "Failure Case Study"),
        ("A.1 Research Fields in IntraBench", "Research Fields in IntraBench"),
    ],
)
def test_strip_numbering(raw: str, expected: str):
    assert strip_numbering(raw) == expected


def test_normalize_heading_never_raises_on_weird_strings():
    for raw in ["###", "1.", "...", "123", "A.", "II.", "MixedCASE_123!"]:
        assert normalize_heading(raw) in {None, "other"} or isinstance(normalize_heading(raw), str)
