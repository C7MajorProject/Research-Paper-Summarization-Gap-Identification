"""Single text-cleaning module shared by parsers (ported from legacy clean_pdf).

The legacy behaviour (Pavan/gap_engine.py ``clean_pdf`` lines 49–52) is preserved:
NFKD normalisation, de-hyphenation across line breaks, punctuation map for
bullet/dash/curly-quote characters, whitespace collapse.
"""
from __future__ import annotations

import re
import unicodedata

_HYPHEN_BREAK_RE = re.compile(r"(\w+)-\s*\n\s*(\w+)")
_PUNCT_MAP_RE = re.compile(r"[\u2022\u2013\u2014\u2012\u2019]")
_WS_RE = re.compile(r"\s+")


def normalize_unicode(text: str) -> str:
    """NFKD-normalise unicode (as legacy did)."""
    return unicodedata.normalize("NFKD", text)


def dehyphenate(text: str) -> str:
    """Join words split by a hyphen at a line break (``exam-\\nple`` -> ``example``)."""
    return _HYPHEN_BREAK_RE.sub(r"\1\2", text)


def map_punctuation(text: str) -> str:
    """Replace bullet/dash/curly-quote characters with an apostrophe (legacy map)."""
    return _PUNCT_MAP_RE.sub("'", text)


def collapse_whitespace(text: str) -> str:
    """Collapse all whitespace runs to single spaces and strip."""
    return _WS_RE.sub(" ", text).strip()


def legacy_clean_text(text: str) -> str:
    """Exactly the legacy ``gap_engine.clean_pdf`` string transformation."""
    full = normalize_unicode(text)
    full = dehyphenate(full)
    full = map_punctuation(full)
    return collapse_whitespace(full)


def clean_paragraph(text: str) -> str:
    """Clean a single paragraph while preserving its internal line structure."""
    lines = [collapse_whitespace(normalize_unicode(ln)) for ln in text.splitlines()]
    joined = "\n".join(ln for ln in lines if ln)
    joined = dehyphenate(joined)
    joined = map_punctuation(joined)
    return collapse_whitespace(joined)


def clean_heading(text: str) -> str:
    """Clean a heading line (whitespace collapsed, punctuation map, no de-hyphenation)."""
    s = collapse_whitespace(normalize_unicode(text))
    return map_punctuation(s).strip()
