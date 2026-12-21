"""Heading normaliser shared by all parsers (M2-020; DATA_AND_API_CONTRACTS §5).

Rules (case-insensitive, numbering stripped):
  references|bibliography -> "references" (special token used by cutters)
  contains "limitation" -> "limitations" (also when combined with future work)
  future work|outlook|future direction|future scope -> "future_work"
  abstract -> "abstract"
  introduction|background -> "introduction"
  related work|literature (review) -> "related_work"
  conclusion -> "conclusion"
  discussion|analysis -> "discussion"
  result* -> "results"
  experiment*|setup|evaluation -> "experiments"
  method*|approach|model|architecture|proposed -> "method"
  acknowledg*|appendix -> "other"
  else -> "other"; empty/None -> None
"""
from __future__ import annotations

import re

# Arabic (1, 1.2, 1.2.3), roman (I., II., IV.), or single letter (A., B.) numbering prefixes.
_NUMBERING_RE = re.compile(
    r"^\s*(?:"
    r"(?:\d+(?:\.\d+)*\.?)"
    r"|(?:[A-Za-z](?:\.\d+)+\.?)"
    r"|(?:[IVXLCDM]+\.)"
    r"|(?:[A-Za-z]\.)"
    r")\s+",
)

_PUNCT_RE = re.compile(r"[^a-z0-9\s]+")
_WS_RE = re.compile(r"\s+")


def strip_numbering(raw: str) -> str:
    """Remove a leading section number such as ``1``, ``5.2``, ``II.`` or ``A.``."""
    s = raw.strip()
    prev = None
    # apply repeatedly for forms like "II. A. Introduction" (rare)
    while prev != s:
        prev = s
        s = _NUMBERING_RE.sub("", s, count=1).strip()
    return s


def normalize_heading(raw: str | None) -> str | None:
    """Map a raw section heading to a canonical ``heading_norm`` label.

    Returns ``None`` for empty input. Never raises on odd strings.
    """
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    text = strip_numbering(text)
    text = text.lower().replace("&", " and ")
    text = _PUNCT_RE.sub(" ", text)
    text = _WS_RE.sub(" ", text).strip()
    if not text:
        return None

    if "reference" in text or "bibliograph" in text or "works cited" in text:
        return "references"
    if "limitation" in text:
        return "limitations"
    if re.search(r"\bfuture\b", text) and re.search(
        r"\b(work|works|direction|directions|scope|research|study|studies|line|lines)\b", text
    ):
        return "future_work"
    if text == "outlook" or text.startswith("outlook"):
        return "future_work"
    if text == "abstract" or text.startswith("abstract "):
        return "abstract"
    if "introduction" in text or text.startswith("background"):
        return "introduction"
    if "related work" in text or "literature" in text:
        return "related_work"
    if "conclusion" in text or "concluding" in text or "summary and" in text:
        return "conclusion"
    if "result" in text:
        return "results"
    if "discussion" in text or "analysis" in text:
        return "discussion"
    if "experiment" in text or "setup" in text or "evaluation" in text or "evaluat" in text:
        return "experiments"
    if ("method" in text or "approach" in text or "model" in text or "architecture" in text
            or "proposed" in text or "framework" in text):
        return "method"
    return "other"
