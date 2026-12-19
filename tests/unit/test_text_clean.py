"""Tests for parsing/text_clean.py (M2-021): equivalence with legacy cleaning."""
from __future__ import annotations

import re
import unicodedata

import pytest

from csmc07.parsing.text_clean import (
    clean_heading,
    clean_paragraph,
    collapse_whitespace,
    dehyphenate,
    legacy_clean_text,
    map_punctuation,
    normalize_unicode,
)


def _legacy_clean_text_oracle(text: str) -> str:
    """Exact copy of Pavan/gap_engine.py clean_pdf lines 49-52 (string part only)."""
    full = unicodedata.normalize("NFKD", text)
    full = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", full)
    full = re.sub(r"[\u2022\u2013\u2014\u2012\u2019]", "'", full)
    return re.sub(r"\s+", " ", full).strip()


@pytest.mark.parametrize(
    "text",
    [
        "Hello world",
        "First line\n\nSecond   line\twith tabs",
        "classifica-\ntion accuracy",
        "multi-\n  line hyphen",
        "bullet \u2022 point \u2013 dash \u2014 em \u2012 figure \u2019 quote",
        "Caf\u00e9 na\u00efve r\u00e9sum\u00e9",
        "no-break-\u00a0space and\ufb01nal ligature",
        "  leading and trailing   ",
        "",
    ],
)
def test_legacy_clean_text_matches_legacy_oracle(text: str):
    assert legacy_clean_text(text) == _legacy_clean_text_oracle(text)


def test_normalize_unicode_nfkd():
    assert normalize_unicode("Caf\u00e9") == "Cafe\u0301"


def test_dehyphenate_joins_line_break_words():
    assert dehyphenate("exam-\nple") == "example"
    assert dehyphenate("exam- \n  ple") == "example"
    assert dehyphenate("well-known") == "well-known"  # no line break -> untouched


def test_map_punctuation():
    assert map_punctuation("a \u2022 b \u2013 c \u2014 d \u2019e") == "a ' b ' c ' d 'e"


def test_collapse_whitespace():
    assert collapse_whitespace(" a \n\t b ") == "a b"


def test_clean_paragraph_joins_lines():
    assert clean_paragraph("First line\n\nSecond   line") == "First line Second line"
    assert clean_paragraph("classifica-\ntion") == "classification"


def test_clean_heading():
    assert clean_heading("  1  Introduction \u2022 ") == "1 Introduction '"
    assert clean_heading("Abstract") == "Abstract"
