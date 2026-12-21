"""PyMuPDF structured fallback parser (M2-021).

Implements ``PdfParser``: ``parse(pdf_path, paper_id) -> ParsedPaper``.
Never raises for bad PDFs: failures are reported through ``ParserInfo.status``
and ``ParserInfo.errors`` (``NO_TEXT_LAYER`` for scanned PDFs). Per-page
exceptions are recorded and the remaining pages are parsed.
"""
from __future__ import annotations

import logging
import re
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

from csmc07.parsing.headings import normalize_heading, strip_numbering
from csmc07.parsing.text_clean import (
    clean_heading,
    clean_paragraph,
    dehyphenate,
    normalize_unicode,
)
from csmc07.schemas import (
    Author,
    Box,
    CitationContext,
    PaperRecord,
    Paragraph,
    ParsedPaper,
    ParserInfo,
    Reference,
    Section,
    utcnow,
)

logger = logging.getLogger(__name__)

# Citation markers (ALGORITHM_SELECTION / M2-021 spec)
_NUM_CITE_RE = re.compile(r"\[(\d+(?:\s*[,;\u2013-]\s*\d+)*)\]")
_AUTHOR_YEAR_RE = re.compile(
    r"\(([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?"
    r"(?:(?:,\s*|\s+and\s+[A-Z][A-Za-z\-]+,\s*)\d{4}[a-z]?"
    r"(?:;\s*[A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?(?:,\s*|\s+and\s+[A-Z][A-Za-z\-]+,\s*)\d{4}[a-z]?)*))\)"
)
_NUMBERED_HEADING_RE = re.compile(
    r"^\s*(?:\d{1,2}(?:\.\d{1,2}){0,3}\.?|[IVXLCDM]{1,6}\.|[A-Z]\.)\s+\S"
)
_REF_MARKER_RE = re.compile(r"(?=\[\d{1,4}\])")
_YEAR_RE = re.compile(r"\b(1[6-9]\d{2}|20\d{2}|2100)\b")
_PAGE_NUM_RE = re.compile(r"^(?:page\s*)?\d+(?:\s*(?:/|of)\s*\d+)?$", re.I)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"[^\W\d_][\w'’\-.]*|\d+(?:\.\d+)*", re.UNICODE)
_DIGIT_YEAR_RE = re.compile(r"\b\d{4,}\b")

# Known heading phrases (checked on the lowercased, numbering-stripped text)
_KNOWN_EXACT = {
    "abstract", "introduction", "background", "related work", "related works",
    "literature review", "method", "methods", "methodology", "approach", "proposed approach",
    "proposed method", "model", "model architecture", "experiments", "experimental setup",
    "setup", "evaluation", "results", "results and discussion", "discussion", "analysis",
    "conclusion", "conclusions", "concluding remarks", "limitations", "future work",
    "future directions", "future scope", "outlook", "references", "bibliography",
    "acknowledgments", "acknowledgements", "acknowledgment", "acknowledgement",
    "appendix", "author contributions", "data availability", "funding",
    "conflicts of interest", "conflict of interest", "ethics statement",
    "experiment", "experimental design", "experimental results", "experimental evaluation",
}
_KNOWN_PHRASES = sorted(_KNOWN_EXACT, key=lambda s: (-len(s.split()), s))

# Words that may qualify a known heading phrase without changing its meaning,
# e.g. "Limitations and Future Work" or "Results and Analysis". Body sentences
# such as "Results show that ..." contain words outside this vocabulary and
# are therefore rejected.
_QUALIFIER_WORDS = {
    "a", "an", "and", "and/or", "for", "in", "of", "on", "or", "our", "the",
    "to", "with", "new", "proposed", "general", "overall", "further", "more",
    "additional", "supplementary", "detailed", "main", "key", "final", "other",
    "analysis", "analyses", "comparison", "comparisons", "discussion", "discussions",
    "result", "results", "finding", "findings", "implication", "implications",
    "experiment", "experiments", "experimental", "evaluation", "evaluations",
    "method", "methods", "methodology", "approach", "approaches", "model", "models",
    "architecture", "framework", "frameworks", "setup", "design", "study", "studies",
    "work", "works", "future", "limitation", "limitations", "direction", "directions",
    "scope", "outlook", "review", "reviews", "remarks", "statement", "statements",
    "contribution", "contributions", "availability", "interest", "interests",
    "challenge", "challenges", "opportunity", "opportunities", "background",
    "related", "ablation", "ablations", "setting", "settings", "implementation",
    "implementations", "details", "dataset", "datasets", "data", "section", "sections",
    "appendix", "appendices", "materials", "proof", "proofs", "question", "questions",
    "abstract", "introduction", "conclusion", "conclusions", "references", "bibliography",
    "acknowledgments", "acknowledgements", "training", "inference", "efficiency",
    "robustness", "generalization", "scalability", "applications", "application",
    "case", "cases", "example", "examples", "overview", "summary", "outline",
}
_STOPWORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "is",
    "it", "its", "of", "on", "or", "the", "to", "via", "with", "we", "our", "this",
    "that", "these", "those", "are", "was", "were", "be", "been", "has", "have",
    "had", "can", "may", "will", "would", "should", "could", "not", "no", "than",
    "then", "when", "where", "which", "who", "whom", "whose", "how", "why", "what",
    "between", "among", "over", "under", "also", "such", "using", "used", "use",
    "based", "each", "per", "within", "without", "about", "after", "before",
}
# Single-word known headings that also occur as ordinary table/body words; they
# need typographic evidence before being accepted.
_GENERIC_SINGLE_KNOWN = {
    "model", "models", "approach", "setup", "evaluation", "analysis", "results",
    "discussion", "method", "methods", "outlook", "funding", "experiment",
}
_AFFILIATION_RE = re.compile(
    r"\b(universit\w*|univ\.?|department|dept\.?|dpto\.?|institute|institut|inst\.?|"
    r"fac\.?|faculty|laborator\w*|lab|school|college|academy|hospital|cent(?:er|re)|"
    r"research(?:er|ers)?|brain|google|microsoft|meta|facebook|amazon|deepmind|openai|"
    r"mercado\s*libre|tech|group|inc\.?|ltd\.?|corp\.?|company|gmbh|"
    r"street|road|avenue|blvd|email|http|www)\b",
    re.I,
)
# Strong affiliation markers used to stop title continuation: excludes broad
# title/body words such as "Research", "Tech", or "Group".
_STRONG_AFFILIATION_RE = re.compile(
    r"\b(universit\w*|univ\.?|department|dept\.?|dpto\.?|institute|institut|"
    r"inst\.?|fac\.?|faculty|laborator\w*|school|college|academy|hospital|"
    r"cent(?:er|re)|inc\.?|ltd\.?|corp\.?|company|gmbh|email|http|www)\b",
    re.I,
)
# Generic place names used only to reject affiliation/address lines during
# front-matter extraction (not paper-specific).
_LOCATION_RE = re.compile(
    r"\b(?:USA|U\.S\.A\.?|United States|UK|United Kingdom|Brazil|South Korea|"
    r"Korea|China|Japan|Germany|France|Spain|Italy|Canada|Australia|India|"
    r"Singapore|Switzerland|Netherlands|Sweden|Norway|Finland|Denmark|Belgium|"
    r"Austria|Poland|Portugal|Ireland|New Zealand|Israel|Turkey|Mexico|Argentina|"
    r"Chile|Colombia|Egypt|South Africa|Taiwan|Hong Kong|Greece|Czech Republic|"
    r"Russia|Ukraine|Iran|Iraq|Saudi Arabia|United Arab Emirates|"
    r"Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|"
    r"Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|"
    r"Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|"
    r"Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|"
    r"New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|"
    r"Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|"
    r"Virginia|Washington|West Virginia|Wisconsin|Wyoming)\b",
    re.I,
)
_PARTICLE_WORDS = {
    "van", "von", "de", "del", "della", "der", "den", "da", "di", "la", "le", "el",
    "al", "bin", "ibn", "ben", "dos", "das", "ten", "ter",
}


@dataclass
class _Line:
    page: int
    block_no: int
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    bold: bool
    text: str
    words: int = field(init=False, default=0)

    def __post_init__(self) -> None:
        self.words = len(self.text.split())


@dataclass
class _Page:
    number: int
    width: float
    height: float
    lines: list[_Line]
    error: str | None = None
    figure_boxes: list[tuple[float, float, float, float]] = field(default_factory=list)


def _parser_version() -> str:
    doc = fitz.__doc__ or ""
    m = re.search(r"PyMuPDF\s+([\d.]+)", doc)
    return m.group(1) if m else "unknown"


def _is_bold(span: dict) -> bool:
    flags = int(span.get("flags", 0) or 0)
    font = str(span.get("font", "") or "")
    return bool(flags & 16) or "bold" in font.lower() or "black" in font.lower()


def _is_script_span(span: dict, max_size: float) -> bool:
    """Sub/superscript spans (e.g. ``R`` + subscript ``2`` + ``AG``)."""
    flags = int(span.get("flags", 0) or 0)
    size = float(span.get("size", 0.0) or 0.0)
    return bool(flags & 1) or (max_size > 0 and size < max_size * 0.8)


def _line_is_bold(spans: list[dict]) -> bool:
    """A line is bold only when all regular-size visible spans are bold.

    Math/chemical notation may set a subscript/superscript glyph in a regular
    font inside an otherwise bold heading (e.g. ``R₂AG``); those script spans
    must not defeat bold detection. A body line with one emphasized word still
    has regular-size non-bold spans and is not bold.
    """
    if not spans:
        return False
    max_size = max(float(s.get("size", 0.0) or 0.0) for s in spans)
    regular = [s for s in spans if not _is_script_span(s, max_size)]
    return all(_is_bold(s) for s in (regular or spans))


def _merge_baseline_fragments(lines: list[_Line]) -> list[_Line]:
    """Merge adjacent fragments of one visual line that PyMuPDF split into
    separate ``line`` objects (e.g. mixed fonts or justified prose).

    Fragments must belong to the same PDF block, share a baseline, and be
    separated by no more than a word-space-sized gap. Table columns, figure
    labels in separate blocks, and two-column prose are left untouched.
    """
    by_block: dict[int, list[_Line]] = {}
    for ln in lines:
        by_block.setdefault(ln.block_no, []).append(ln)
    merged_all: list[_Line] = []
    for block_no, block_lines in by_block.items():
        ordered = sorted(block_lines, key=lambda l: (l.y0, l.x0))
        merged: list[_Line] = []
        for ln in ordered:
            cur = merged[-1] if merged else None
            if (
                cur is not None
                and abs(ln.y0 - cur.y0) <= 2.2
                and abs(ln.y1 - cur.y1) <= max(3.0, 0.35 * max(ln.size, cur.size))
                and abs(ln.size - cur.size) <= 0.8
            ):
                gap = ln.x0 - cur.x1
                if -2.0 <= gap <= max(4.0, 1.8 * max(ln.size, cur.size)):
                    merged[-1] = _Line(
                        page=cur.page,
                        block_no=block_no,
                        x0=min(cur.x0, ln.x0),
                        y0=min(cur.y0, ln.y0),
                        x1=max(cur.x1, ln.x1),
                        y1=max(cur.y1, ln.y1),
                        size=max(cur.size, ln.size),
                        bold=cur.bold and ln.bold,
                        text=f"{cur.text} {ln.text}".strip(),
                    )
                    continue
            merged.append(ln)
        merged_all.extend(merged)
    return merged_all


_HEADING_NUM_TOKEN_RE = re.compile(
    r"^(?:\d{1,2}(?:\.\d{1,2}){0,3}\.?|[A-Z]\.?(?:\d+(?:\.\d+)*)?\.?|[IVXLCDM]+\.)$"
)


def _merge_heading_number_tokens(lines: list[_Line]) -> list[_Line]:
    """Join a heading number typeset as its own line/block with its title.

    Some PDF producers emit ``6.4`` (or ``A.1`` / ``D``) as a separate short
    line on the same baseline as the heading text. Treat the pair as one
    heading line so heading detection and continuation logic see the complete
    label.
    """
    tokens: list[tuple[int, str]] = []
    for idx, ln in enumerate(lines):
        text = clean_heading(ln.text).strip()
        if len(text) <= 6 and _HEADING_NUM_TOKEN_RE.match(text):
            tokens.append((idx, text))
    # Pair each number token with a same-baseline title line to its right.
    # Match by baseline proximity rather than list order because a title line
    # can start a fraction of a point higher than its number token.
    merged_at: dict[int, _Line] = {}
    removed: set[int] = set()
    for i, token in tokens:
        if i in removed or i in merged_at:
            continue
        src = lines[i]
        for j, nxt in enumerate(lines):
            if j == i or j in removed or j in merged_at:
                continue
            if abs(nxt.y0 - src.y0) > 2.5:
                continue
            if not (
                nxt.x0 >= src.x1 - 2.0
                and nxt.x0 - src.x1 <= max(20.0, 2.4 * max(src.size, nxt.size))
                and abs(nxt.size - src.size) <= 0.8
                and bool(nxt.bold) == bool(src.bold)
                and nxt.words > 0
                and _heading_text_like(
                    clean_heading(nxt.text),
                    allow_lowercase=True,
                    allow_connector=True,
                )
            ):
                continue
            merged_ln = _Line(
                page=src.page,
                block_no=nxt.block_no,
                x0=min(src.x0, nxt.x0),
                y0=min(src.y0, nxt.y0),
                x1=max(src.x1, nxt.x1),
                y1=max(src.y1, nxt.y1),
                size=max(src.size, nxt.size),
                bold=src.bold and nxt.bold,
                text=f"{token} {clean_heading(nxt.text)}".strip(),
            )
            first, second = (i, j) if i < j else (j, i)
            merged_at[first] = merged_ln
            removed.add(second)
            break
    out: list[_Line] = []
    for idx, ln in enumerate(lines):
        if idx in removed:
            continue
        out.append(merged_at.get(idx, ln))
    return out


def _extract_figure_boxes(
    page: fitz.Page, width: float, height: float
) -> list[tuple[float, float, float, float]]:
    """Cluster vector drawings and images into figure/diagram regions.

    Thin rules (table borders, underlines) and page-sized background fills are
    ignored. A figure region is a cluster of at least two visual primitives, or
    a single non-trivial image; this suppresses labels/typeset words placed
    inside diagrams while leaving ordinary text lanes untouched.
    """
    visuals: list[tuple[float, float, float, float, bool]] = []
    page_area = max(width * height, 1.0)
    try:
        drawings = page.get_drawings()
    except Exception:
        drawings = []
    for drawing in drawings:
        rect = drawing.get("rect")
        if rect is None:
            continue
        try:
            x0, y0, x1, y1 = (float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))
        except (TypeError, ValueError, IndexError):
            continue
        w, h = x1 - x0, y1 - y0
        if w < 4.0 or h < 4.0:
            continue
        if w * h > 0.65 * page_area:
            continue
        visuals.append((x0, y0, x1, y1, False))
    try:
        images = page.get_images(full=True)
    except Exception:
        images = []
    for image in images:
        try:
            rects = page.get_image_rects(image[0])
        except Exception:
            continue
        for rect in rects:
            x0, y0, x1, y1 = (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))
            w, h = x1 - x0, y1 - y0
            if w < 8.0 or h < 8.0 or w * h > 0.65 * page_area:
                continue
            visuals.append((x0, y0, x1, y1, True))

    clusters: list[dict] = []
    for x0, y0, x1, y1, is_image in visuals:
        match_idx: list[int] = []
        for idx, cl in enumerate(clusters):
            if not (
                x1 + 12.0 < cl["x0"]
                or cl["x1"] + 12.0 < x0
                or y1 + 12.0 < cl["y0"]
                or cl["y1"] + 12.0 < y0
            ):
                match_idx.append(idx)
        if not match_idx:
            clusters.append({
                "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                "items": 1, "has_image": is_image,
            })
            continue
        target = clusters[match_idx[0]]
        target["x0"] = min(target["x0"], x0)
        target["y0"] = min(target["y0"], y0)
        target["x1"] = max(target["x1"], x1)
        target["y1"] = max(target["y1"], y1)
        target["items"] += 1
        target["has_image"] = target["has_image"] or is_image
        for idx in reversed(match_idx[1:]):
            other = clusters.pop(idx)
            target["x0"] = min(target["x0"], other["x0"])
            target["y0"] = min(target["y0"], other["y0"])
            target["x1"] = max(target["x1"], other["x1"])
            target["y1"] = max(target["y1"], other["y1"])
            target["items"] += other["items"]
            target["has_image"] = target["has_image"] or other["has_image"]

    boxes: list[tuple[float, float, float, float]] = []
    for cl in clusters:
        w = cl["x1"] - cl["x0"]
        h = cl["y1"] - cl["y0"]
        if w < 60.0 or h < 48.0:
            continue
        if cl["items"] < 2 and not (cl["has_image"] and w >= 80.0 and h >= 50.0):
            continue
        boxes.append((cl["x0"], cl["y0"], cl["x1"], cl["y1"]))
    return boxes


def _extract_page(page: fitz.Page, number: int) -> _Page:
    width = float(page.rect.width) or 1.0
    height = float(page.rect.height) or 1.0
    raw = page.get_text("dict")
    lines: list[_Line] = []
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        block_no = int(block.get("number", 0))
        for line in block.get("lines", []):
            # Ignore rotated margin text (e.g. vertical arXiv stamps): it is
            # not part of the reading flow and must never terminate a section.
            direction = line.get("dir") or (1.0, 0.0)
            try:
                dx, dy = float(direction[0]), float(direction[1])
            except (TypeError, ValueError, IndexError):
                dx, dy = 1.0, 0.0
            if abs(dy) > 0.2 or dx < 0.8:
                continue
            spans = [s for s in line.get("spans", []) if str(s.get("text", "")).strip()]
            if not spans:
                continue
            text = "".join(str(s.get("text", "")) for s in line.get("spans", []))
            text = re.sub(r"\s+", " ", text).strip()
            if not text:
                continue
            bbox = line.get("bbox") or block.get("bbox") or (0, 0, 0, 0)
            size = max(float(s.get("size", 0.0) or 0.0) for s in spans)
            # A line is bold only when all of its regular-size visible spans are
            # bold; a body line with one emphasized word is not a bold heading,
            # while a bold heading containing a script/subscript glyph is bold.
            bold = _line_is_bold(spans)
            lines.append(
                _Line(
                    page=number, block_no=block_no,
                    x0=float(bbox[0]), y0=float(bbox[1]), x1=float(bbox[2]), y1=float(bbox[3]),
                    size=size, bold=bold, text=text,
                )
            )
    lines = _merge_baseline_fragments(lines)
    lines = _merge_heading_number_tokens(lines)
    figure_boxes = _extract_figure_boxes(page, width, height)
    return _Page(number=number, width=width, height=height, lines=lines,
                 figure_boxes=figure_boxes)


def _remove_repeated_headers_footers(pages: list[_Page]) -> None:
    """Drop repeated header/footer lines (>=2 pages) and page numbers (single page)."""
    n_pages = len(pages)
    if n_pages == 0:
        return

    median_size = _median_body_size(pages)

    def _in_margin_band(ln: _Line, p: _Page) -> bool:
        # Page 1 keeps the tighter 0.08 band so a title/author block near the
        # top is never mistaken for a running header; later pages commonly
        # place running headers around 10-12% of page height.
        top_limit = (0.08 if p.number == 1 else 0.14) * p.height
        return ln.y1 <= top_limit or ln.y0 >= 0.92 * p.height

    def _removable_repeated(ln: _Line) -> bool:
        # A repeated top-band string can coincide with a genuine section heading
        # (e.g. a table column titled "References" on later pages).  Running
        # headers/table furniture are body-size or smaller; never drop a
        # heading-sized line during repeated-header removal.
        if median_size > 0 and ln.size > median_size * 1.05:
            return False
        return True

    band_pages: dict[str, set[int]] = {}
    for p in pages:
        for ln in p.lines:
            if not _in_margin_band(ln, p):
                continue
            key = re.sub(r"\d+", "#", ln.text.lower())
            band_pages.setdefault(key, set()).add(p.number)
    for p in pages:
        kept: list[_Line] = []
        for ln in p.lines:
            band = _in_margin_band(ln, p)
            if band:
                key = re.sub(r"\d+", "#", ln.text.lower())
                if (
                    n_pages >= 2
                    and len(band_pages.get(key, set())) >= 2
                    and _removable_repeated(ln)
                ):
                    continue  # repeated running header/footer/table furniture
                if n_pages == 1 and _PAGE_NUM_RE.match(ln.text.strip()):
                    continue
            kept.append(ln)
        p.lines = kept


def _order_page_lines(page: _Page) -> list[_Line]:
    """Sort lines in reading order, handling two-column layouts."""
    if not page.lines:
        return []
    mid = page.width / 2.0
    left = [ln for ln in page.lines if ln.x0 < mid - 5]
    right = [ln for ln in page.lines if ln.x0 >= mid - 5]
    wide = [ln for ln in page.lines if ln.x0 < mid - 5 and ln.x1 > mid + 20]
    two_col = bool(right) and bool(left) and (len(wide) <= max(1, len(page.lines) // 4))
    if two_col:
        return sorted(page.lines, key=lambda ln: (0 if ln.x0 < mid - 5 else 1, round(ln.y0, 1), ln.x0))
    return sorted(page.lines, key=lambda ln: (round(ln.y0, 1), ln.x0))


def _median_body_size(pages: list[_Page]) -> float:
    """Robust body font size: char-weighted modal line size on the first pages.

    Body text dominates character count on the first pages; a global median over
    all pages is biased low by small-font appendices/references/tables.
    """
    hist: dict[float, int] = {}
    for p in pages[:3]:
        for ln in p.lines:
            key = round(ln.size * 2.0) / 2.0
            hist[key] = hist.get(key, 0) + max(1, len(ln.text))
    if not hist:
        return 0.0
    return float(max(hist.items(), key=lambda kv: kv[1])[0])


def _norm_heading_text(cleaned: str) -> str:
    s = strip_numbering(cleaned).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _known_heading_kind(cleaned: str) -> str | None:
    """Return ``"exact"``/``"qualified"`` for known heading phrases, else ``None``.

    Only the full line is matched (not arbitrary body sentences starting with a
    word such as "Results"), which prevents over-segmentation.
    """
    base = _norm_heading_text(cleaned)
    if not base or len(base.split()) > 10:
        return None
    if base in _KNOWN_EXACT:
        return "exact"
    for phrase in _KNOWN_PHRASES:
        if base == phrase:
            return "exact"
        if base.startswith(phrase + " "):
            rest = base[len(phrase) + 1:].split()
            if rest and len(rest) <= 5 and all(w in _QUALIFIER_WORDS for w in rest):
                return "qualified"
    return None


def _is_known_heading(cleaned: str) -> bool:
    return _known_heading_kind(cleaned) is not None


_REFERENCES_HEADINGS = {
    "reference", "references", "bibliography", "references cited",
    "reference list", "works cited", "literature cited",
}

_NON_SECTION_LABEL_RE = re.compile(
    r"^(?:key\s*words?|key\s+words|index\s+terms|ccs\s+concepts?|"
    r"additional\s+key\s+words\s+and\s+phrases|general\s+terms|"
    r"acm\s+reference\s+format)\s*[:.]?$",
    re.I,
)


def _is_references_heading(cleaned: str) -> bool:
    """True only for a real References/Bibliography section heading.

    ``normalize_heading`` intentionally maps any heading containing the word
    "reference" to the ``references`` label, but this parser must not enter
    reference mode on template labels such as "ACM Reference Format:".
    """
    return _norm_heading_text(cleaned) in _REFERENCES_HEADINGS


def _inline_abstract_rest(cleaned: str) -> str | None:
    """Return abstract body text for ``Abstract—text`` / ``Abstract. text`` lines."""
    m = re.match(r"^abstract\b\s*(?:[\u2014\u2013:.\-'’])\s*(.+)$", cleaned, re.I)
    return m.group(1).strip() if m and m.group(1).strip() else None


def _title_like(cleaned: str) -> bool:
    """Heuristic: line looks like a title/heading, not a sentence fragment."""
    if not cleaned or not (cleaned[0].isupper() or cleaned[0].isdigit()):
        return False
    flags: list[bool] = []
    for word in _WORD_RE.findall(cleaned):
        if word[0].isdigit():
            continue
        low = word.lower().strip(".")
        if len(low) <= 2 or low in _STOPWORDS:
            continue
        flags.append(word[0].isupper() or word.isupper())
    if not flags:
        return False
    return sum(flags) / len(flags) >= 0.6


_APPENDIX_NUM_PREFIX_RE = re.compile(r"^\s*[A-Z](?:\.\d+)+\.?\s+")
_LETTERED_HEADING_RE = re.compile(r"^\s*[A-Z](?:\.\d+)*\.?\s+[A-Z0-9]")


def _heading_text_like(
    cleaned: str,
    *,
    allow_lowercase: bool = False,
    allow_connector: bool = False,
) -> bool:
    """Heading text check that also allows sentence-case styled headings.

    Callers must already have typographic evidence (bold / larger / numbered /
    all-caps) and table/front-matter suppression; this guards against obvious
    prose fragments, citations and dangling connector words.

    ``allow_lowercase`` accepts headings such as ``4.2 eolas extraction
    pipeline`` where the style, not capitalisation, carries the signal.
    ``allow_connector`` accepts a heading line that wraps after a connector
    (``4.5 Benchmarking ... for``); the continuation is merged by the caller.
    """
    core = strip_numbering(cleaned)
    core = _APPENDIX_NUM_PREFIX_RE.sub("", core).strip()
    if not core:
        return False
    if not (core[0].isupper() or core[0].isdigit()):
        if not allow_lowercase:
            return False
        if not core[0].isalpha():
            return False
    words = core.split()
    if not words:
        return False
    if core.endswith((".", "!", "?", ",", ";", ":")):
        return False
    last = words[-1].lower().strip(")]}'\"")
    title_like = _title_like(core)
    if last in _STOPWORDS and not (
        title_like or (allow_connector and last in _HEADING_CONNECTORS)
    ):
        return False
    if last in _HEADING_CONNECTORS and not (allow_connector or title_like):
        return False
    if re.search(r"\bet\s+al\.", core):
        return False
    if re.search(r"\(\s*(?:19|20)\d{2}[a-z]?\s*\)", core):
        return False
    if title_like:
        return True
    return core[0].isupper() or (allow_lowercase and core[0].islower())


_MATH_SYMBOL_RE = re.compile(
    r"[\u2190-\u21ff\u2200-\u22ff\u00b7\u2022\u00d7\u00f7\u00b1\u221a\u221e\u2248\u2260\u2225]"
)
_FUNC_NOTATION_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]{0,5}\([A-Za-z]")
_ABBREV_DOT_RE = re.compile(r"\b(?:e\.g|i\.e|vs|etc|Fig|Tab|Eq|Sec|No|Dr|Prof)\.", re.I)


def _looks_like_math_or_caption_fragment(cleaned: str) -> bool:
    """Reject formula/label fragments and prose-caption continuation lines."""
    if _MATH_SYMBOL_RE.search(cleaned):
        return True
    if _FUNC_NOTATION_RE.search(cleaned):
        return True
    if cleaned.count(")") > cleaned.count("(") or cleaned.count("]") > cleaned.count("["):
        return True
    probe = _ABBREV_DOT_RE.sub("", cleaned)
    if re.search(r"[a-z]\.\s+[A-Z]", probe):
        return True
    return False


def _looks_like_code_label(cleaned: str) -> bool:
    """All-caps labels such as ``PB2 PB1 NP M1`` or ``LR 9A`` are not headings."""
    words = [w.strip(".,:;()[]") for w in cleaned.split() if w.strip(".,:;()[]")]
    if not words:
        return True
    numeric_tokens = sum(1 for w in words if any(c.isdigit() for c in w))
    if numeric_tokens >= 3:
        return True
    has_word = any(
        len(w) >= 3 and any(c in "AEIOUYaeiouy" for c in w) for w in words
    )
    return not has_word


def _looks_like_heading_affiliation(cleaned: str) -> bool:
    """Affiliation/address check for numbered heading candidates.

    Deliberately narrower than ``_looks_like_affiliation_or_address``:
    ordinary headings commonly contain words such as "Research" or "Group",
    which must not disqualify them.
    """
    if "@" in cleaned or re.search(r"https?://|www\.", cleaned, re.I):
        return True
    if _STRONG_AFFILIATION_RE.search(cleaned) and not _title_like(cleaned):
        return True
    if "," in cleaned and _LOCATION_RE.search(cleaned) and not _title_like(cleaned):
        return True
    return False


def _is_heading(
    ln: _Line,
    median_size: float,
    table_boxes: list[tuple[float, float, float, float]] | None = None,
    figure_boxes: list[tuple[float, float, float, float]] | None = None,
) -> bool:
    cleaned = clean_heading(ln.text)
    if not cleaned or ln.words > 24 or len(cleaned) > 180:
        return False
    if _NON_SECTION_LABEL_RE.match(cleaned):
        return False
    if cleaned.endswith(("-", ",", ";", ".", "!", "?")):
        return False
    if _looks_like_math_or_caption_fragment(cleaned):
        return False
    kind = _known_heading_kind(cleaned)
    base = _norm_heading_text(cleaned)
    if median_size > 0:
        size_factor = 0.78 if kind in {"exact", "qualified"} else 0.85
        if ln.size < median_size * size_factor:
            return False
    numbered = bool(
        _NUMBERED_HEADING_RE.match(cleaned) or _LETTERED_HEADING_RE.match(cleaned)
    )
    bigger = median_size > 0 and ln.size >= median_size * 1.12
    # A bold, visibly larger structured/appendix heading is a strong signal
    # even when it sits in a region the heuristic table/figure detector
    # over-covered. Ordinary table/figure labels and numbers are not
    # structured headings, so they stay suppressed.
    strong_style = bool(
        ln.bold and median_size > 0 and ln.size >= median_size * 1.08
    )
    structured_strong = bool(
        numbered and ln.bold and median_size > 0 and ln.size >= median_size * 0.95
    )
    # Labels/typeset words inside vector figures or images are not headings.
    if figure_boxes:
        cx = (ln.x0 + ln.x1) / 2.0
        cy = (ln.y0 + ln.y1) / 2.0
        for fx0, fy0, fx1, fy1 in figure_boxes:
            if fx0 <= cx <= fx1 and fy0 <= cy <= fy1:
                if not structured_strong:
                    return False
                break
    # Table cells and captions.
    if re.match(r"^(?:table|tab\.?|figure|fig\.?)\s*[A-Z]?\d+", cleaned, re.I):
        return False
    if re.match(r"^TABLE\s+[IVXLCDM\d]+\b", cleaned):
        return False
    if re.match(r"^(?:acm\s+)?reference\s+format\b", cleaned, re.I):
        return False
    if ";" in cleaned or "=" in cleaned or "©" in cleaned:
        return False
    if re.search(r"\b(?:doi|arxiv)\s*:?", cleaned, re.I):
        return False
    all_caps = cleaned.isupper() and any(c.isalpha() for c in cleaned)
    title_like = _title_like(cleaned)
    known_safe = kind in {"exact", "qualified"} and base not in _GENERIC_SINGLE_KNOWN
    # "References" is also a common table column header; a table cell must not
    # open the references block.
    if (
        base in _REFERENCES_HEADINGS
        and table_boxes
        and _line_in_table(ln, table_boxes)
    ):
        return False
    if (
        table_boxes
        and not known_safe
        and _line_in_table(ln, table_boxes)
        and not (strong_style or structured_strong)
    ):
        return False
    if all_caps and not (structured_strong or kind in {"exact", "qualified"}):
        if _looks_like_code_label(cleaned):
            return False
    if numbered and _looks_like_heading_affiliation(cleaned):
        return False
    style = bigger or ln.bold or numbered or all_caps
    if kind == "exact":
        if base in _GENERIC_SINGLE_KNOWN and not style:
            return False
        return bool(ln.words <= 10 and (style or title_like))
    if kind == "qualified":
        return bool(ln.words <= 10 and (title_like or style))
    text_like = _heading_text_like(
        cleaned,
        allow_lowercase=bool(numbered and (ln.bold or bigger)),
        allow_connector=bool(numbered or strong_style),
    )
    # Unstyled (body-size, non-bold) lines need title-case structure; a
    # numbered sentence-case line is prose (or a list item), not a heading.
    # Unnumbered, body-size bold lines must also be title-like: bold wrapped
    # caption lines read as prose and are not headings.
    needs_title_like = (
        (not (ln.bold or bigger or all_caps))
        or (ln.bold and not numbered and not bigger and not all_caps)
    )
    if needs_title_like and not _title_like(cleaned):
        return False
    if text_like and (
        (bigger and ln.words <= 14)
        or (numbered and ln.bold and ln.words <= 24)
        or (numbered and ln.words <= 12)
        or (ln.bold and ln.words <= 16)
        or (all_caps and 2 <= ln.words <= 8)
    ):
        if ln.words == 1:
            core = cleaned.strip(".")
            if (
                len(core) < 2
                or re.search(r"\d", core)
                or (len(core) <= 5 and core.isupper())
            ):
                return False
        return True
    return False


_HEADING_CONNECTORS = {
    "a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of",
    "on", "or", "the", "to", "via", "with", "without", "under", "over",
}


def _heading_continuation(
    prev: _Line,
    heading_cleaned: str,
    nxt: _Line,
    median_size: float,
    table_boxes: list[tuple[float, float, float, float]] | None,
    figure_boxes: list[tuple[float, float, float, float]] | None = None,
) -> bool:
    """Whether ``nxt`` wraps the current heading onto a second line."""
    if abs(nxt.size - prev.size) > 0.8 or bool(nxt.bold) != bool(prev.bold):
        return False
    if table_boxes and _line_in_table(nxt, table_boxes):
        return False
    if figure_boxes:
        cx = (nxt.x0 + nxt.x1) / 2.0
        cy = (nxt.y0 + nxt.y1) / 2.0
        for fx0, fy0, fx1, fy1 in figure_boxes:
            if fx0 <= cx <= fx1 and fy0 <= cy <= fy1:
                return False
    cleaned = clean_heading(nxt.text)
    if not cleaned or cleaned.endswith((".", "!", "?", ":", ";", ",")):
        return False
    if ";" in cleaned or "=" in cleaned or "©" in cleaned:
        return False
    if _is_known_heading(cleaned) or _NUMBERED_HEADING_RE.match(cleaned):
        return False
    if _LETTERED_HEADING_RE.match(cleaned) or _APPENDIX_NUM_PREFIX_RE.match(cleaned):
        return False
    if _inline_abstract_rest(cleaned) is not None:
        return False
    if _looks_like_affiliation_or_address(cleaned):
        return False
    if _is_known_heading(heading_cleaned):
        return False
    words = cleaned.split()
    if not words or len(words) > 8:
        return False
    if nxt.x0 >= prev.x1 or nxt.x1 <= prev.x0:
        return False
    line_height = max(prev.y1 - prev.y0, 1.0)
    gap = nxt.y0 - prev.y1
    if gap < -2.0 or gap > max(1.25 * line_height, 8.0):
        return False
    prev_words = heading_cleaned.rstrip().split()
    ends_connector = bool(prev_words) and prev_words[-1].lower().strip(":") in _HEADING_CONNECTORS
    starts_lower = bool(words[0]) and words[0][0].islower()
    indented_continuation = abs(nxt.x0 - prev.x0) <= 36.0
    prev_numbered = bool(
        _NUMBERED_HEADING_RE.match(heading_cleaned)
        or _LETTERED_HEADING_RE.match(heading_cleaned)
        or _APPENDIX_NUM_PREFIX_RE.match(heading_cleaned)
    )
    title_continuation = bool(
        len(words) <= 5
        and _title_like(cleaned)
        and abs(nxt.x0 - prev.x0) <= 36.0
        # A numbered heading wraps into its hanging title indent. A same-margin
        # title-like bold line under a numbered heading is a sibling heading or
        # run-in label, not a wrap.
        and (not prev_numbered or nxt.x0 > prev.x0 + 2.0)
    )
    # Same-style continuation lines directly under a heading are wrapped
    # heading text. Accept a dangling connector (the canonical wrap point), a
    # lowercase continuation within the heading's indentation range, or a
    # short title-case continuation. This prevents a bold run-in body sentence
    # from being absorbed as a heading line.
    return bool(
        ends_connector
        or (starts_lower and indented_continuation)
        or title_continuation
    )


def _line_in_table(ln: _Line, boxes: list[tuple[float, float, float, float]]) -> bool:
    for x0, y0, x1, y1 in boxes:
        if ln.y0 >= y0 and ln.y1 <= y1 and ln.x1 > x0 and ln.x0 < x1:
            return True
    return False


def _merge_row_cells(segs: list[_Line]) -> list[tuple[float, float, float, float, str, float, bool]]:
    """Merge split heading numbers (``2`` + ``Related Work``) into one cell.

    Only a pure numbering token immediately to the left of a title-like cell
    with matching size/bold is merged; genuine numeric table columns stay as
    separate cells.
    """
    cells = [
        (l.x0, l.y0, l.x1, l.y1, l.text.strip(), l.size, l.bold)
        for l in sorted(segs, key=lambda l: l.x0)
    ]
    merged: list[tuple[float, float, float, float, str, float, bool]] = []
    i = 0
    while i < len(cells):
        x0, y0, x1, y1, text, size, bold = cells[i]
        if (
            re.fullmatch(r"(?:\d{1,2}(?:\.\d{1,2}){0,3}\.?|[A-Z]\.)", text)
            and i + 1 < len(cells)
        ):
            nx0, ny0, nx1, ny1, ntext, nsize, nbold = cells[i + 1]
            gap = nx0 - x1
            if (
                0 <= gap <= 18
                and abs(ny0 - y0) <= 1.5
                and abs(nsize - size) <= 0.8
                and bool(nbold) == bool(bold)
                and re.search(r"[A-Za-z]{2,}", ntext)
                and not _NUMBERED_HEADING_RE.match(ntext)
            ):
                merged.append((x0, y0, nx1, max(y1, ny1), f"{text} {ntext}", size, bold))
                i += 2
                continue
        merged.append((x0, y0, x1, y1, text, size, bold))
        i += 1
    return merged


def _table_boxes(page: _Page) -> list[tuple[float, float, float, float]]:
    """Approximate table/figure-cell regions from same-baseline horizontal peers.

    Two-column prose produces two long lines per baseline; tables produce >=3
    cells, repeated short cells, or a multi-row grid of a short left label
    column aligned with a wider right column. Each detected row suppresses
    heading detection in its horizontal span and a small vertical band around
    it (wrapped headers / captions). Strong rows are widened slightly to include
    row-label cells sitting just left of the numeric grid.
    """
    if not page.lines:
        return []
    ordered = sorted(page.lines, key=lambda l: (l.y0, l.x0))
    groups: list[list[_Line]] = []
    for ln in ordered:
        if groups and abs(ln.y0 - groups[-1][0].y0) <= 2.0:
            groups[-1].append(ln)
        else:
            groups.append([ln])

    def short_cell(cell: tuple[float, float, float, float, str, float, bool]) -> bool:
        x0, _y0, x1, _y1, text, _size, _bold = cell
        width = x1 - x0
        words = len(text.split())
        return width < page.width * 0.28 or (
            words <= 3 and width < page.width * 0.36
        )

    def label_cell(cell: tuple[float, float, float, float, str, float, bool]) -> bool:
        x0, _y0, x1, _y1, _text, _size, _bold = cell
        return (x1 - x0) < page.width * 0.25

    rows: list[tuple[float, float, float, float, bool]] = []
    grid_candidates: list[tuple[int, float, float]] = []
    for group in groups:
        if len(group) < 2:
            continue
        cells = _merge_row_cells(group)
        if len(cells) < 2:
            continue
        disjoint = all(cells[i][2] <= cells[i + 1][0] + 2 for i in range(len(cells) - 1))
        if not disjoint:
            continue
        if len(cells) >= 3:
            table_row = True
        else:
            table_row = short_cell(cells[0]) and short_cell(cells[1])
        is_grid_candidate = (
            len(cells) == 2
            and label_cell(cells[0])
            and cells[0][2] < cells[1][0]
        )
        if not table_row and not is_grid_candidate:
            continue
        x0 = min(c[0] for c in cells)
        x1 = max(c[2] for c in cells)
        y0 = min(c[1] for c in cells)
        y1 = max(c[3] for c in cells)
        row_idx = len(rows)
        rows.append((x0, y0, x1, y1, len(cells) >= 3))
        if is_grid_candidate:
            grid_candidates.append((row_idx, cells[0][0], cells[1][0]))

    # Detect multi-row two-column tables: repeated rows whose left label and
    # right description start at stable x positions. A lone aligned row is
    # ignored (two-column prose can align one short line with another column).
    grid_rows: set[int] = set()
    for i, (row_idx, left_x0, right_x0) in enumerate(grid_candidates):
        aligned = {
            ridx
            for _j, (ridx, ox0, orx0) in enumerate(grid_candidates)
            if abs(ox0 - left_x0) <= 8.0 and abs(orx0 - right_x0) <= 10.0
        }
        if len(aligned) >= 3:
            grid_rows.update(aligned)

    # A lone 2-cell row is too weak (two-column prose can align a short
    # heading/last line with another column). Keep 2-cell rows only when they
    # repeat as an aligned grid or sit next to a >=3-cell row.
    boxes: list[tuple[float, float, float, float]] = []
    xpad_strong = page.width * 0.045
    for i, (x0, y0, x1, y1, strong) in enumerate(rows):
        if i in grid_rows:
            boxes.append((x0 - 4.0, y0 - 18.0, x1 + 4.0, y1 + 10.0))
            continue
        if not strong:
            neighbors = 0
            has_strong = False
            for j, (ox0, oy0, ox1, _oy1, ostrong) in enumerate(rows):
                if i == j:
                    continue
                if abs(oy0 - y0) > 36:
                    continue
                if min(x1, ox1) - max(x0, ox0) <= 0:
                    continue
                if ostrong:
                    has_strong = True
                else:
                    neighbors += 1
            if neighbors < 2 and not has_strong:
                continue
        xpad = xpad_strong if strong else 4.0
        boxes.append((x0 - xpad, y0 - 18.0, x1 + xpad, y1 + 10.0))
    return boxes


def _looks_like_author_line(cleaned: str) -> bool:
    """Strong evidence that a top-of-page line is an author/affiliation line.

    Deliberately narrower than ``_AFFILIATION_RE``: title lines can contain
    ordinary words such as "Research" without being author metadata.
    """
    if "@" in cleaned or _STRONG_AFFILIATION_RE.search(cleaned):
        return True
    return bool(re.search(r"[A-Za-z]\d", cleaned))


def _clean_title_text(text: str) -> str:
    """Title cleaning that preserves en/em dashes and apostrophes."""
    s = normalize_unicode(text)
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip()


def _extract_title(lines: list[_Line], page: _Page, median_size: float) -> tuple[str | None, int | None]:
    """Title = largest-font lines in the top 40% of page 1.

    The title may itself contain a phrase such as "Literature Review" or be
    followed by same-size author lines; continuation stops at a large vertical
    gap, author/affiliation evidence, or a size drop. When a paper sets its
    title at body size (bold/all-caps banner), a bold/all-caps title-like
    fallback is used. If the page starts with an explicit section heading of
    body-like size (no title, e.g. the two-column fixture), returns ``None``.
    """
    if page.number != 1 or not lines:
        return None, None
    cutoff = 0.4 * page.height
    top = [(i, ln) for i, ln in enumerate(lines) if ln.y1 <= cutoff]
    if not top:
        return None, None

    def explicit_heading(ln: _Line) -> bool:
        # Do not use the font-size rule here: the title itself is the largest font.
        cleaned = clean_heading(ln.text)
        if not cleaned or ln.words > 16:
            return False
        if _is_known_heading(cleaned):
            return True
        return bool(
            _NUMBERED_HEADING_RE.match(cleaned)
            and ln.words <= 12
            and not cleaned.endswith((".", "!", "?"))
        )

    first = top[0][1]
    title_sized = median_size > 0 and first.size >= median_size * 1.15
    if explicit_heading(first):
        numbered_first = bool(_NUMBERED_HEADING_RE.match(clean_heading(first.text)))
        if numbered_first or not title_sized:
            return None, None

    max_size = max(ln.size for _, ln in top)
    # Titles can wrap onto lines set in a somewhat smaller display size
    # (e.g. 17.2pt first line followed by 13.8pt continuation lines). Require
    # continuation lines to stay well above body size and close enough to the
    # largest title line. If no line is title-sized, accept a bold/all-caps
    # title-like banner set at body size.
    large = median_size > 0 and max_size >= median_size * 1.15
    if large:
        threshold = max(median_size * 1.15, max_size * 0.75)

        def is_candidate(ln: _Line, cleaned: str) -> bool:
            return ln.size >= threshold
    else:
        threshold = max(median_size * 0.95, 1.0)

        def is_candidate(ln: _Line, cleaned: str) -> bool:
            if ln.size < threshold or not _title_like(cleaned):
                return False
            return bool(ln.bold or (cleaned.isupper() and len(cleaned) > 8))

    parts: list[str] = []
    last_idx: int | None = None
    prev_ln: _Line | None = None
    for i, ln in top:
        cleaned = clean_heading(ln.text)
        if not cleaned:
            continue
        if is_candidate(ln, cleaned) and (parts or not explicit_heading(ln)):
            if parts and prev_ln is not None:
                line_height = max(prev_ln.y1 - prev_ln.y0, 1.0)
                gap = ln.y0 - prev_ln.y1
                if gap > 1.6 * line_height or _looks_like_author_line(cleaned):
                    break
            parts.append(ln.text)
            last_idx = i
            prev_ln = ln
        elif parts:
            break
    title = _clean_title_text(" ".join(parts))
    return (title or None), last_idx


def _strip_author_marks(text: str) -> str:
    """Remove ORCID brackets, superscript markers and decorative glyphs from
    author lines without touching accented Latin names."""
    s = text.replace("\u2217", "*")
    # ORCID-style bracketed identifiers before any digit check.
    s = re.sub(
        r"\[\s*\d{4}\s*[-\u2212\u2013\u2014]\s*\d{4}\s*[-\u2212\u2013\u2014]\s*\d{4}\s*"
        r"[-\u2212\u2013\u2014]\s*\d{3}[\dXx]\s*\]",
        " ",
        s,
    )
    s = re.sub(r"\[[\d\s\-\u2212\u2013\u2014,]+\]", " ", s)
    # Affiliation symbols rendered as Greek/Cyrillic/technical glyphs appended
    # to a Latin name (e.g. "LiuΩΘ" -> "Liu").
    s = re.sub(r"(?<=[A-Za-z])[\u0370-\u03ff\u0400-\u04ff\u2190-\u21ff\u2200-\u22ff\u25a0-\u25ff]+", "", s)
    s = re.sub(r"(?<=\s)[\u0370-\u03ff\u0400-\u04ff\u2190-\u21ff\u2200-\u22ff\u25a0-\u25ff](?=\s|,|$)", " ", s)
    s = re.sub(r"[*\u2020\u2021\u00a7\u00b6]+", " ", s)
    s = "".join(
        " " if unicodedata.category(ch) in {"So", "Sk", "Sm", "Sc"} else ch
        for ch in s
    )
    return re.sub(r"\s+", " ", s).strip()


def _split_author_candidates(text: str) -> list[str]:
    s = _strip_author_marks(text)
    s = re.sub(r"(?<=\w)\d+", ";", s)               # superscript digits attached to a name
    s = re.sub(r"\b\d+(?:\s*,\s*\d+)*\b", ";", s)   # standalone superscript digits
    parts = re.split(r"[;,]|\s+(?:and|&)\s+", s)
    return [p.strip(" .") for p in parts if p.strip(" .")]


def _valid_person_name(candidate: str) -> bool:
    if not candidate or len(candidate) > 48:
        return False
    if re.search(r"[\d@/\\]", candidate):
        return False
    if _AFFILIATION_RE.search(candidate):
        return False
    words = candidate.split()
    if not 2 <= len(words) <= 4:
        return False
    for i, word in enumerate(words):
        core = word.strip(".")
        if not core:
            return False
        if core.lower() in _PARTICLE_WORDS:
            continue
        if not core[0].isalpha() or not core[0].isupper():
            return False
        # All-uppercase multi-letter tokens are acronyms, not given/family names.
        if len(core) > 1 and core.isupper():
            return False
        if len(core) == 1:
            if i == len(words) - 1:
                return False
            if not (word.endswith(".") or core.isupper()):
                return False
    return words[-1].lower() not in _PARTICLE_WORDS


def _looks_like_affiliation_or_address(cleaned: str) -> bool:
    if _AFFILIATION_RE.search(cleaned) or "@" in cleaned:
        return True
    if re.search(r"https?://|www\.", cleaned, re.I):
        return True
    if "," in cleaned and _LOCATION_RE.search(cleaned):
        return True
    # A line composed solely of place-name words plus punctuation.
    tokens = [w for w in re.findall(r"[A-Za-z][A-Za-z.]*", cleaned) if w.lower() not in {"of"}]
    if tokens and _LOCATION_RE.search(cleaned) and all(
        _LOCATION_RE.search(w) or w.lower() in {"city", "state", "university"} for w in tokens
    ):
        return True
    return False


def _is_front_matter_support_line(cleaned: str) -> bool:
    """Affiliation / address / email line belonging to a page-1 author block."""
    if not cleaned:
        return False
    if "@" in cleaned or re.search(r"https?://|www\.", cleaned, re.I):
        return True
    if _is_known_heading(cleaned) or _NUMBERED_HEADING_RE.match(cleaned):
        return False
    if cleaned.endswith((".", "!", "?", ";", ":")):
        return False
    words = cleaned.split()
    if not words or len(words) > 8 or not _title_like(cleaned):
        return False
    return bool(_AFFILIATION_RE.search(cleaned) or _LOCATION_RE.search(cleaned))


def _front_matter_author_blocks(
    lines: list[_Line], page: _Page
) -> tuple[set[int], list[str]]:
    """Locate page-1 author blocks in every column.

    Multi-column papers often set author blocks side by side below the title.
    Reading-order extraction stops at the left-column Abstract and misses the
    right-column authors (and their affiliations would then leak into body
    paragraphs). Only plausible person-name lines above the first content
    heading that are followed in the same column by affiliation/address/email
    evidence are treated as front matter.
    """
    if page.number != 1 or not lines:
        return set(), []
    cutoff = 0.45 * page.height
    content_tops: list[float] = []
    for ln in lines:
        c = clean_heading(ln.text)
        if not c or ln.y1 > cutoff:
            continue
        if (
            _is_known_heading(c)
            or _inline_abstract_rest(c) is not None
            or re.match(r"^\s*1(?:\.\d+)*\.?\s+\S", c)
        ):
            content_tops.append(ln.y0)
    if content_tops:
        cutoff = min(cutoff, min(content_tops))
    skip: set[int] = set()
    names: list[str] = []
    seen: set[str] = set()
    for ln in lines:
        if ln.y0 > cutoff - 2.0:
            continue
        cleaned = clean_heading(ln.text)
        if not cleaned or _is_known_heading(cleaned):
            continue
        candidates = _split_author_candidates(_strip_author_marks(cleaned))
        if not candidates or not all(_valid_person_name(c) for c in candidates):
            continue
        support: list[_Line] = []
        for o in lines:
            if o is ln or o.y0 > cutoff + 5.0:
                continue
            dy = o.y0 - ln.y1
            if not (-2.0 <= dy <= 60.0):
                continue
            if min(ln.x1, o.x1) - max(ln.x0, o.x0) <= 0:
                continue
            if _is_front_matter_support_line(clean_heading(o.text)):
                support.append(o)
        if not support:
            continue
        skip.add(id(ln))
        for o in support:
            skip.add(id(o))
        for candidate in candidates:
            name = re.sub(r"\s+", " ", candidate).strip(" .")
            if name.lower() not in seen:
                seen.add(name.lower())
                names.append(name)
    return skip, names


def _extract_authors(lines: list[_Line], start_idx: int, page: _Page, title_size: float) -> list[Author]:
    """Best-effort author names between the title and the first heading/abstract."""
    if page.number != 1:
        return []
    cutoff = 0.45 * page.height
    authors: list[Author] = []
    seen: set[str] = set()
    name_size: float | None = None
    pending: str | None = None
    for ln in lines[start_idx + 1:]:
        if ln.y0 > cutoff:
            break
        cleaned = clean_heading(ln.text)
        if not cleaned:
            continue
        if _is_known_heading(cleaned) or _inline_abstract_rest(cleaned) is not None:
            break
        if re.match(r"^abstract\b", cleaned, re.I):
            break
        marked = _strip_author_marks(cleaned)
        if not marked:
            continue
        if _looks_like_affiliation_or_address(marked):
            pending = None
            continue
        if _DIGIT_YEAR_RE.search(marked) and pending is None:
            continue
        if name_size is not None and ln.size < name_size - 1.0:
            pending = None
            continue
        if pending:
            marked = f"{pending} {marked}"
            pending = None
        candidates = _split_author_candidates(marked)
        for idx, candidate in enumerate(candidates):
            if not _valid_person_name(candidate):
                # A wrapped author name can leave the first name at the end of
                # one line and the surname at the start of the next.
                if (
                    idx == len(candidates) - 1
                    and re.fullmatch(r"[A-Z][A-Za-z\-']{1,}", candidate.strip(" ."))
                ):
                    pending = candidate.strip(" .")
                continue
            name = re.sub(r"\s+", " ", candidate).strip(" .")
            key = name.lower()
            if name_size is None:
                name_size = ln.size
            if key in seen:
                continue
            seen.add(key)
            authors.append(Author(name=name))
    return authors


def _citation_markers(text: str) -> list[str]:
    """Raw display markers in ``text`` (e.g. ``"[1]"``, ``"(Smith et al., 2020)"``)."""
    markers: list[str] = []
    for m in _NUM_CITE_RE.finditer(text):
        for piece in re.split(r"[,;]", m.group(1)):
            piece = piece.strip()
            if not piece:
                continue
            rng = re.match(r"^(\d+)\s*[\u2013-]\s*(\d+)$", piece)
            if rng:
                a, b = int(rng.group(1)), int(rng.group(2))
                if 0 < a <= b <= a + 30:
                    markers.extend(f"[{n}]" for n in range(a, b + 1))
                continue
            if piece.isdigit():
                markers.append(f"[{piece}]")
    for m in _AUTHOR_YEAR_RE.finditer(text):
        markers.append(m.group(0))
    return list(dict.fromkeys(markers))


def _resolve_marker_to_refs(marker: str, references: list[Reference]) -> list[str]:
    """Resolve one raw display marker to ``Reference.ref_id`` tokens (may be empty)."""
    if not references:
        return []
    numeric = re.fullmatch(r"\[([^\]]+)\]", marker.strip())
    if numeric:
        numbers: list[int] = []
        for piece in re.split(r"[,;]", numeric.group(1)):
            piece = piece.strip()
            if not piece:
                continue
            rng = re.match(r"^(\d+)\s*[\u2013-]\s*(\d+)$", piece)
            if rng:
                a, b = int(rng.group(1)), int(rng.group(2))
                if 0 < a <= b <= a + 30:
                    numbers.extend(range(a, b + 1))
            elif piece.isdigit():
                numbers.append(int(piece))
        return [references[n - 1].ref_id for n in numbers if 1 <= n <= len(references)]
    if marker.startswith("(") and marker.endswith(")"):
        resolved: list[str] = []
        for segment in marker.strip("()").split(";"):
            m = re.search(r"([A-Z][A-Za-z\-]+).*?((?:1[6-9]\d{2}|20\d{2}|2100))", segment)
            if not m:
                continue
            surname, year = m.group(1).lower(), int(m.group(2))
            for ref in references:
                ref_year = ref.year
                if ref_year is None and ref.raw:
                    years = _YEAR_RE.findall(ref.raw)
                    ref_year = int(years[-1]) if years else None
                if ref_year != year:
                    continue
                raw = ref.raw or ""
                author_match = any(
                    a.split() and a.split()[-1].lower() == surname for a in (ref.authors or [])
                )
                if re.search(rf"\b{re.escape(surname)}\b", raw, re.I) or author_match:
                    resolved.append(ref.ref_id)
                    break
        return resolved
    return []


def _resolved_citation_markers(text: str, references: list[Reference]) -> list[str]:
    """``Paragraph.citation_markers`` contract: resolved ``ref_id`` tokens only."""
    out: list[str] = []
    for marker in _citation_markers(text):
        out.extend(_resolve_marker_to_refs(marker, references))
    return list(dict.fromkeys(out))


def _sentence_for(text: str, start: int, end: int) -> str:
    left = 0
    for m in _SENT_SPLIT_RE.finditer(text, 0, start):
        left = m.end()
    right_match = _SENT_SPLIT_RE.search(text, end)
    right = right_match.start() if right_match else len(text)
    return text[left:right].strip()


def _citation_contexts(text: str, references: list[Reference] | None = None) -> list[CitationContext]:
    """Citation contexts: raw display ``marker`` + resolved ``ref_id`` (or None)."""
    contexts: list[CitationContext] = []
    for regex in (_NUM_CITE_RE, _AUTHOR_YEAR_RE):
        for m in regex.finditer(text):
            sentence = _sentence_for(text, m.start(), m.end())
            if not sentence:
                continue
            marker = m.group(0)
            ref_ids = _resolve_marker_to_refs(marker, references) if references else []
            if ref_ids:
                for ref_id in ref_ids:
                    contexts.append(CitationContext(marker=marker, ref_id=ref_id, sentence=sentence))
            else:
                contexts.append(CitationContext(marker=marker, ref_id=None, sentence=sentence))
    return contexts


_REF_ENTRY_PATTERNS = (
    # "Bai, Y.; ..." / "Alikaniotis, D., ..." / "Belfrage, M., ..."
    re.compile(r"^\s*[A-Z][\w'’\-]+,\s+[A-Z]\."),
    # "J. L. Ba, ..." / "D.-A. Clevert, ..." / "Y. Ji and ..."
    re.compile(r"^\s*[A-Z]\.(?:[- ]?[A-Z]\.)*\s+[A-Z][\w'’\-]+(?=\s*[,.]|\s+and\b)"),
    # "Eneko Agirre, Llu'is ..." / "Josh Achiam, Steven ..."
    re.compile(r"^\s*[A-Z][\w'’\-]*(?:\s+[A-Z][\w'’\-]*)+,\s+[A-Z]"),
    # Numbered flush-left entries: "1. Amershi, S., ..." / "12) Author ..."
    re.compile(r"^\s*\d{1,3}[.)]\s+[A-Z]"),
    # Bracket-numbered entries: "[12] Author ..."
    re.compile(r"^\s*\[\d{1,4}\]\s+[A-Z]"),
)

_NUMBERED_REF_ENTRY_RE = re.compile(r"^\s*(?:\d{1,3}[.)]|\[\d{1,4}\])\s+[A-Z]")


def _looks_like_reference_entry_start(text: str) -> bool:
    return any(pattern.match(text) for pattern in _REF_ENTRY_PATTERNS)


def _is_reference_terminator(ln: _Line, median_size: float) -> bool:
    """Whether a line ends the reference block (e.g. an appendix heading).

    References are the last back-matter block in many papers, but appendices
    and supplementary sections often follow them. Only strong typographic
    headings with appendix/section structure qualify; reference entries
    themselves are never treated as terminators.
    """
    cleaned = clean_heading(ln.text)
    if not cleaned or not cleaned[0].isupper() or len(cleaned.split()) > 12:
        return False
    if len(cleaned) > 120 or cleaned.endswith((".", ",", ";", ":")):
        return False
    if re.match(r"^\[?\d{1,4}[\].)]\s", cleaned):
        return False
    if _looks_like_reference_entry_start(cleaned):
        return False
    stronger = ln.bold or (median_size > 0 and ln.size >= median_size * 1.03)
    if not stronger:
        return False
    if not (
        re.match(r"^(?:Appendix\b|[A-Z](?:\.\d+)*\.?\s+[A-Z])", cleaned)
        or re.match(r"^\d+(?:\.\d+)*\.?\s+[A-Z]", cleaned)
        or _is_known_heading(cleaned)
        or (
            median_size > 0
            and ln.size >= median_size * 0.95
            and (ln.bold or ln.size >= median_size * 1.1)
            and _title_like(cleaned)
            and len(cleaned.split()) <= 8
        )
    ):
        return False
    return _heading_text_like(cleaned)


def _merge_baseline_reference_fragments(lines: list[_Line]) -> list[_Line]:
    """Join fragments of one visual reference line that are adjacent in the
    reading-order line list (e.g. a right-flushed ``Preprint,`` fragment).
    """
    merged: list[_Line] = []
    for ln in lines:
        if merged:
            prev = merged[-1]
            if (
                ln.page == prev.page
                and abs(ln.y0 - prev.y0) <= 2.0
                and abs(ln.size - prev.size) <= 1.0
            ):
                if ln.x0 >= prev.x0:
                    text = f"{prev.text} {ln.text}".strip()
                else:
                    text = f"{ln.text} {prev.text}".strip()
                merged[-1] = _Line(
                    page=prev.page,
                    block_no=prev.block_no,
                    x0=min(prev.x0, ln.x0),
                    y0=min(prev.y0, ln.y0),
                    x1=max(prev.x1, ln.x1),
                    y1=max(prev.y1, ln.y1),
                    size=max(prev.size, ln.size),
                    bold=prev.bold and ln.bold,
                    text=text,
                )
                continue
        merged.append(ln)
    return merged


def _parse_references(lines: list[_Line] | list[str]) -> list[Reference]:
    """Split reference lines into ``Reference`` records.

    Numeric ``[n]`` lists are split on markers. Author-year lists use line
    geometry when available (hanging indents, page/column shifts) plus generic
    author-start patterns; no document- or venue-specific rules are used.
    """
    if not lines:
        return []
    line_objs: list[_Line] = [ln for ln in lines if isinstance(ln, _Line)]
    if line_objs:
        line_objs = _merge_baseline_reference_fragments(line_objs)
    if line_objs:
        joined = "\n".join(ln.text.strip() for ln in line_objs if ln.text.strip())
    else:
        joined = "\n".join(str(t).strip() for t in lines if str(t).strip())
    if not joined:
        return []
    chunks: list[str]
    if re.search(r"\[\d{1,4}\]", joined):
        chunks = [c.strip() for c in _REF_MARKER_RE.split(joined) if c.strip()]
    elif line_objs:
        entries: list[list[str]] = []
        entry_x0: float | None = None
        prev: _Line | None = None
        for ln in line_objs:
            text = ln.text.strip()
            if not text:
                continue
            new_entry = False
            if not entries:
                new_entry = True
            elif prev is not None and entry_x0 is not None:
                if ln.page != prev.page:
                    # A page break starts a new entry unless the first line is
                    # clearly indented relative to the current entry start.
                    new_entry = not (ln.x0 > entry_x0 + 3.5)
                elif ln.x0 > entry_x0 + 150.0:
                    # Jump to a new column on the same page.
                    new_entry = True
                elif ln.x0 < entry_x0 - 2.0:
                    # Hanging indent: the next entry returns to the left margin.
                    new_entry = True
                elif ln.x0 <= entry_x0 + 2.5 and _looks_like_reference_entry_start(text):
                    # Flush-left reference style (no hanging indent).
                    new_entry = True
                elif _NUMBERED_REF_ENTRY_RE.match(text):
                    # Numbered entries stay flush-left even when the number sits
                    # a few points right of the first entry after a page break.
                    new_entry = True
            if new_entry:
                entries.append([text])
                entry_x0 = ln.x0
            else:
                entries[-1].append(text)
            prev = ln
        chunks = ["\n".join(entry) for entry in entries]
    else:
        # Plain string fallback: split on line starts that look like entries.
        best = [joined]
        for pattern in (
            r"(?m)(?=^\s*\(?\d{1,4}[.)]\s+\S)",
            r"(?m)(?=^\s*[A-Z][\w'’\-]+,\s+[A-Z]\.)",
            r"(?m)(?=^\s*[A-Z]\.(?:[- ]?[A-Z]\.)*\s+[A-Z][\w'’\-]+(?=\s*[,.]|\s+and\b))",
            r"(?m)(?=^\s*[A-Z][\w'’\-]*(?:\s+[A-Z][\w'’\-]*)+,\s+[A-Z])",
        ):
            candidate = [c.strip() for c in re.split(pattern, joined) if c.strip()]
            if len(candidate) > len(best):
                best = candidate
        chunks = best
    refs: list[Reference] = []
    for chunk in chunks:
        raw = re.sub(r"\s+", " ", dehyphenate(chunk)).strip()
        if not raw:
            continue
        years = _YEAR_RE.findall(raw)
        refs.append(Reference(ref_id=f"b{len(refs)}", raw=raw, year=int(years[-1]) if years else None))
    return refs


class PyMuPdfParser:
    """Structured PyMuPDF parser implementing the ``PdfParser`` protocol."""

    name = "pymupdf"

    def __init__(self, max_pages: int | None = None) -> None:
        self.max_pages = max_pages

    def parse(self, pdf_path: str, paper_id: str) -> ParsedPaper:
        """Parse ``pdf_path`` into a ``ParsedPaper``; never raises."""
        t0 = time.perf_counter()
        errors: list[str] = []
        version = _parser_version()
        metadata = PaperRecord(paper_id=paper_id, title="", provider="parsed", retrieved_at=utcnow())

        try:
            doc = fitz.open(pdf_path)
        except Exception as exc:  # missing / unreadable / corrupt
            logger.warning("pymupdf open failed for %s: %s", pdf_path, exc)
            return ParsedPaper(
                paper_id=paper_id, metadata=metadata, pdf_path=str(pdf_path),
                parser=ParserInfo(
                    name=self.name, version=version, status="failed",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    errors=[f"OPEN_FAILED: {exc}"],
                ),
            )

        pages: list[_Page] = []
        try:
            page_count = int(doc.page_count)
            if self.max_pages is not None:
                page_count = min(page_count, self.max_pages)
            for idx in range(page_count):
                try:
                    pages.append(_extract_page(doc[idx], idx + 1))
                except Exception as exc:  # per-page isolation
                    logger.warning("pymupdf page %d failed in %s: %s", idx + 1, pdf_path, exc)
                    errors.append(f"PAGE_{idx + 1}_FAILED: {exc}")
                    pages.append(_Page(number=idx + 1, width=1.0, height=1.0, lines=[], error=str(exc)))
        finally:
            doc.close()

        _remove_repeated_headers_footers(pages)
        total_chars = sum(len(ln.text) for p in pages for ln in p.lines)
        if total_chars == 0:
            return ParsedPaper(
                paper_id=paper_id, metadata=metadata, pdf_path=str(pdf_path),
                parser=ParserInfo(
                    name=self.name, version=version, status="failed",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    errors=errors + ["NO_TEXT_LAYER"],
                ),
            )

        median_size = _median_body_size(pages)

        # ---- front matter (page 1): title, authors ----
        page1_lines = _order_page_lines(pages[0]) if pages else []
        title, title_idx = (
            _extract_title(page1_lines, pages[0], median_size) if pages else (None, None)
        )
        title_size = 0.0
        if title and title_idx is not None and title_idx < len(page1_lines):
            title_size = max(ln.size for ln in page1_lines[: title_idx + 1])
        authors = (
            _extract_authors(page1_lines, title_idx, pages[0], title_size)
            if pages and title_idx is not None
            else []
        )
        extra_front_skip: set[int] = set()
        if pages and title_idx is not None:
            extra_front_skip, extra_names = _front_matter_author_blocks(page1_lines, pages[0])
            seen_names = {a.name.lower() for a in authors}
            for name in extra_names:
                if name.lower() not in seen_names:
                    authors.append(Author(name=name))
                    seen_names.add(name.lower())

        # page-1 title/author/affiliation lines that belong to the front-matter
        # metadata rather than body paragraphs. Track exact lines (not PDF
        # block numbers, which can cover an entire column and hide headings).
        skip_lines: set[int] = set(extra_front_skip)
        if pages and title_idx is not None:
            title_bottom = 0.0
            for ln in page1_lines[: title_idx + 1]:
                if ln.y1 <= 0.4 * pages[0].height:
                    skip_lines.add(id(ln))
                    title_bottom = max(title_bottom, ln.y1)
            author_tokens = {
                tok.lower()
                for a in authors
                for tok in a.name.split()
                if len(tok) > 2
            }
            for ln in page1_lines[title_idx + 1:]:
                if ln.y0 > 0.45 * pages[0].height:
                    break
                cleaned = clean_heading(ln.text)
                if _is_known_heading(cleaned) or _inline_abstract_rest(cleaned) is not None:
                    break
                if ln.y0 < title_bottom:
                    continue
                marked = _strip_author_marks(cleaned)
                low = marked.lower()
                if (
                    "@" in low
                    or "http" in low
                    or "www." in low
                    or _looks_like_affiliation_or_address(marked)
                    or any(tok in low.split() for tok in author_tokens)
                ):
                    skip_lines.add(id(ln))

        # ---- body walk ----
        # Running headers/page numbers can sit just below the 0.08 band used by
        # _remove_repeated_headers_footers (e.g. y~93pt on A4/Letter with page
        # numbers or author names).  Inside the references block such furniture
        # must not become a reference entry, so precompute repeated margin keys.
        ref_margin_keys: dict[str, set[int]] = {}
        for pg in pages:
            for pl in pg.lines:
                if pl.y1 <= 0.14 * pg.height:
                    key = re.sub(r"\d+", "#", pl.text.strip().lower())
                    ref_margin_keys.setdefault(key, set()).add(pg.number)
        repeated_ref_margin = {
            key for key, seen in ref_margin_keys.items() if len(seen) >= 2
        }
        sections: list[Section] = []
        para_counts: dict[str, int] = {}
        full_parts: list[str] = []
        char_cursor = 0
        reference_lines: list[_Line] = []
        in_references = False
        abstract_text: str | None = None
        abstract_words = 0
        in_abstract_section = False
        section_counter = 0

        current_section: Section | None = None
        buf_lines: list[str] = []
        buf_page: int | None = None
        buf_box: tuple[float, float, float, float] | None = None
        buf_block: int | None = None
        buf_section_id: str | None = None

        def new_section(heading: str | None, heading_norm: str | None, page_no: int) -> Section:
            nonlocal section_counter
            if heading is None:
                for existing in sections:
                    if existing.section_id == "front":
                        return existing
                sec = Section(section_id="front", heading=None, heading_norm=None,
                              page_start=page_no, page_end=page_no)
                sections.append(sec)
                return sec
            section_counter += 1
            sec = Section(section_id=f"s{section_counter}", heading=heading, heading_norm=heading_norm,
                          page_start=page_no, page_end=page_no)
            sections.append(sec)
            return sec

        def flush_paragraph() -> None:
            nonlocal buf_lines, buf_page, buf_box, buf_block, buf_section_id, char_cursor
            nonlocal abstract_text, abstract_words
            if not buf_lines or current_section is None or buf_section_id is None:
                buf_lines, buf_box, buf_block = [], None, None
                return
            text = clean_paragraph(" ".join(buf_lines))
            if text:
                n = para_counts.get(buf_section_id, 0)
                para_counts[buf_section_id] = n + 1
                boxes: list[Box] = []
                if buf_box is not None:
                    x0, y0, x1, y1 = buf_box
                    boxes.append(Box(page=buf_page or 1, x=round(x0, 2), y=round(y0, 2),
                                     w=round(max(0.0, x1 - x0), 2), h=round(max(0.0, y1 - y0), 2)))
                start = char_cursor
                end = start + len(text)
                current_section.paragraphs.append(Paragraph(
                    para_id=f"{buf_section_id}.p{n}", page=buf_page, text=text,
                    coords=boxes, char_start=start, char_end=end,
                ))
                if current_section.page_start is None:
                    current_section.page_start = buf_page
                if buf_page is not None:
                    current_section.page_end = (
                        buf_page if current_section.page_end is None
                        else max(current_section.page_end, buf_page)
                    )
                full_parts.append(text)
                char_cursor = end + 2  # "\n\n" separator between paragraphs
                if in_abstract_section and abstract_words < 260:
                    abstract_text = (abstract_text or "") + (" " if abstract_words else "") + text
                    abstract_words += len(text.split())
            buf_lines, buf_box, buf_block = [], None, None

        in_front_matter = True
        for page in pages:
            ordered = _order_page_lines(page)
            boxes = _table_boxes(page)
            figure_boxes = page.figure_boxes
            consumed: set[int] = set()
            if page.number != 1:
                in_front_matter = False
            for pos, ln in enumerate(ordered):
                if id(ln) in consumed:
                    continue
                if page.number == 1 and id(ln) in skip_lines:
                    continue
                text_line = ln.text.strip()
                if not text_line:
                    continue

                # Once the references block starts, never run heading detection
                # again: bold/short reference entries must not terminate it.
                # Only a strong appendix/section heading (e.g. "A Datasets")
                # ends the block so the appendix content is parsed normally.
                if in_references:
                    if not _is_reference_terminator(ln, median_size):
                        raw_line = ln.text.strip()
                        top_furniture = (
                            ln.y1 <= 0.14 * page.height
                            and (
                                bool(re.fullmatch(r"\d{1,4}", raw_line))
                                or re.sub(r"\d+", "#", raw_line.lower()) in repeated_ref_margin
                            )
                        )
                        if not top_furniture:
                            reference_lines.append(ln)
                        continue
                    in_references = False

                cleaned_h = clean_heading(text_line)
                inline_rest = _inline_abstract_rest(cleaned_h)
                heading = inline_rest is not None or _is_heading(
                    ln, median_size, boxes, figure_boxes
                )
                if heading and inline_rest is None:
                    # Merge wrapped heading continuation lines before deciding
                    # whether the line is a real heading/front-matter item.
                    merged = cleaned_h
                    last_ln = ln
                    while True:
                        # Find the next visual line directly below in the same
                        # column lane. Reading-order lists can interleave the
                        # other column between a heading and its wrapped line.
                        candidates = [
                            o
                            for o in ordered
                            if o is not last_ln
                            and id(o) not in consumed
                            and not (page.number == 1 and id(o) in skip_lines)
                            and o.y0 > last_ln.y0 + 1.0
                            and abs(o.x0 - last_ln.x0) <= 60.0
                        ]
                        if not candidates:
                            break
                        nxt = min(candidates, key=lambda o: (o.y0, o.x0))
                        if not _heading_continuation(
                            last_ln, merged, nxt, median_size, boxes, figure_boxes
                        ):
                            break
                        merged = f"{merged} {clean_heading(nxt.text)}"
                        consumed.add(id(nxt))
                        last_ln = nxt
                    cleaned_h = clean_heading(merged)
                if heading and in_front_matter and page.number == 1:
                    # Before the first real section heading, page-1 lines are
                    # title/author/affiliation metadata. Accept only a known
                    # heading (Abstract/Introduction/etc.) or a "1 ..." section
                    # heading; do not split on bold author or affiliation lines.
                    known = _is_known_heading(cleaned_h)
                    numbered_first = bool(
                        re.match(r"^\s*1(?:\.\d+)*\.?\s+\S", cleaned_h)
                    ) and _title_like(cleaned_h) and not _looks_like_affiliation_or_address(cleaned_h)
                    if inline_rest is None and not (known or numbered_first):
                        heading = False
                if heading:
                    in_front_matter = False
                    text_line = cleaned_h
                    if inline_rest is not None:
                        flush_paragraph()
                        current_section = new_section("Abstract", "abstract", page.number)
                        buf_section_id = current_section.section_id
                        in_abstract_section = True
                        buf_lines = [inline_rest]
                        buf_page = page.number
                        buf_box = (ln.x0, ln.y0, ln.x1, ln.y1)
                        buf_block = ln.block_no
                        continue
                    norm = normalize_heading(cleaned_h)
                    if _is_references_heading(cleaned_h):
                        flush_paragraph()
                        in_references = True
                        current_section = None
                        continue
                    flush_paragraph()
                    if norm == "abstract":
                        current_section = new_section(cleaned_h, "abstract", page.number)
                        buf_section_id = current_section.section_id
                        in_abstract_section = True
                        m_inline = re.match(r"^(?:abstract)\b[\s:.\u2014-]*(.*)$", cleaned_h, re.I)
                        if m_inline and m_inline.group(1).strip():
                            buf_lines = [m_inline.group(1).strip()]
                            buf_page = page.number
                            buf_box = (ln.x0, ln.y0, ln.x1, ln.y1)
                            buf_block = ln.block_no
                    else:
                        current_section = new_section(cleaned_h, norm, page.number)
                        buf_section_id = current_section.section_id
                        in_abstract_section = False
                    continue

                if current_section is None:
                    current_section = new_section(None, None, page.number)
                    buf_section_id = "front"

                # paragraph boundary: new block or large vertical gap
                new_para = buf_block is not None and ln.block_no != buf_block
                if not new_para and buf_box is not None and buf_lines:
                    gap = ln.y0 - buf_box[3]
                    if gap > max(ln.y1 - ln.y0, 1.0) * 1.2:
                        new_para = True
                if new_para:
                    flush_paragraph()
                if not buf_lines:
                    buf_page = page.number
                    buf_box = (ln.x0, ln.y0, ln.x1, ln.y1)
                    buf_block = ln.block_no
                    buf_section_id = current_section.section_id
                    buf_lines = [text_line]
                else:
                    buf_lines.append(text_line)
                    if buf_box is not None:
                        buf_box = (min(buf_box[0], ln.x0), min(buf_box[1], ln.y0),
                                   max(buf_box[2], ln.x1), max(buf_box[3], ln.y1))

        flush_paragraph()

        references = _parse_references(reference_lines)
        sections = [s for s in sections if s.paragraphs or s.heading]
        # Citation contract: Paragraph.citation_markers hold resolved Reference.ref_id
        # tokens; CitationContext.marker keeps the raw display marker.
        for sec in sections:
            for para in sec.paragraphs:
                para.citation_markers = _resolved_citation_markers(para.text, references)
                para.citation_contexts = _citation_contexts(para.text, references)
        full_text = "\n\n".join(full_parts)

        metadata = PaperRecord(
            paper_id=paper_id,
            title=title or (Path(pdf_path).stem if pdf_path else ""),
            authors=authors,
            abstract=abstract_text.strip() if abstract_text else None,
            provider="parsed",
            retrieved_at=utcnow(),
        )
        info = ParserInfo(
            name=self.name, version=version, status="ok",
            duration_ms=int((time.perf_counter() - t0) * 1000), errors=errors,
        )
        if not sections:
            info.errors.append("NO_SECTIONS")
        return ParsedPaper(
            paper_id=paper_id, metadata=metadata, sections=sections,
            references=references, full_text=full_text, parser=info,
            pdf_path=str(pdf_path),
        )
