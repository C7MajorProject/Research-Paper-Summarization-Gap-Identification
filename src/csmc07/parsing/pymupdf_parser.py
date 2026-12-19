"""PyMuPDF structured fallback parser (M2-021).

Implements ``PdfParser``: ``parse(pdf_path, paper_id) -> ParsedPaper``.
Never raises for bad PDFs: failures are reported through ``ParserInfo.status``
and ``ParserInfo.errors`` (``NO_TEXT_LAYER`` for scanned PDFs). Per-page
exceptions are recorded and the remaining pages are parsed.
"""
from __future__ import annotations

import logging
import re
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

from csmc07.parsing.headings import normalize_heading, strip_numbering
from csmc07.parsing.text_clean import clean_heading, clean_paragraph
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
_NUMBERED_HEADING_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?|[IVXLCDM]+\.|[A-Z]\.)\s+\S")
_REF_MARKER_RE = re.compile(r"(?=\[\d{1,4}\])")
_YEAR_RE = re.compile(r"\b(1[6-9]\d{2}|20\d{2}|2100)\b")
_PAGE_NUM_RE = re.compile(r"^(?:page\s*)?\d+(?:\s*(?:/|of)\s*\d+)?$", re.I)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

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
}
_KNOWN_PREFIX_RE = re.compile(
    r"^(?:abstract|introduction|background|related works?|literature review|"
    r"methods?|methodology|approach|proposed (?:method|approach|model|framework)|"
    r"experiments?(?: and (?:results|evaluation))?|experimental setup|evaluation|"
    r"results?(?: and (?:discussion|analysis))?|discussion|analysis|"
    r"conclusions?|concluding remarks|limitations?(?: and future work)?|"
    r"future works?|future directions?|future scope|outlook|references|bibliography|"
    r"acknowledg(?:e)?ments?|appendix(?:\s+[a-z0-9]+)?|author contributions|"
    r"data availability|funding|conflicts? of interest|ethics statement)\b"
)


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


def _parser_version() -> str:
    doc = fitz.__doc__ or ""
    m = re.search(r"PyMuPDF\s+([\d.]+)", doc)
    return m.group(1) if m else "unknown"


def _is_bold(span: dict) -> bool:
    flags = int(span.get("flags", 0) or 0)
    font = str(span.get("font", "") or "")
    return bool(flags & 16) or "bold" in font.lower() or "black" in font.lower()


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
            spans = [s for s in line.get("spans", []) if str(s.get("text", "")).strip()]
            if not spans:
                continue
            text = "".join(str(s.get("text", "")) for s in line.get("spans", []))
            text = re.sub(r"\s+", " ", text).strip()
            if not text:
                continue
            bbox = line.get("bbox") or block.get("bbox") or (0, 0, 0, 0)
            size = max(float(s.get("size", 0.0) or 0.0) for s in spans)
            bold = any(_is_bold(s) for s in spans)
            lines.append(
                _Line(
                    page=number, block_no=block_no,
                    x0=float(bbox[0]), y0=float(bbox[1]), x1=float(bbox[2]), y1=float(bbox[3]),
                    size=size, bold=bold, text=text,
                )
            )
    return _Page(number=number, width=width, height=height, lines=lines)


def _remove_repeated_headers_footers(pages: list[_Page]) -> None:
    """Drop repeated header/footer lines (>=2 pages) and page numbers (single page)."""
    n_pages = len(pages)
    if n_pages == 0:
        return
    band_pages: dict[str, set[int]] = {}
    for p in pages:
        for ln in p.lines:
            band = ln.y1 <= 0.08 * p.height or ln.y0 >= 0.92 * p.height
            if not band:
                continue
            key = re.sub(r"\d+", "#", ln.text.lower())
            band_pages.setdefault(key, set()).add(p.number)
    for p in pages:
        kept: list[_Line] = []
        for ln in p.lines:
            band = ln.y1 <= 0.08 * p.height or ln.y0 >= 0.92 * p.height
            if band:
                key = re.sub(r"\d+", "#", ln.text.lower())
                if n_pages >= 2 and len(band_pages.get(key, set())) >= 2:
                    continue  # repeated running header/footer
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
    sizes: list[float] = []
    for p in pages:
        for ln in p.lines:
            sizes.extend([ln.size] * max(1, len(ln.text)))
    return float(statistics.median(sizes)) if sizes else 0.0


def _is_known_heading(cleaned: str) -> bool:
    low = re.sub(r"\s+", " ", strip_numbering(cleaned).lower()).strip(" .:;-")
    low = re.sub(r"[^a-z0-9\s&-]", "", low).strip()
    if not low or len(low.split()) > 8:
        return False
    if low in _KNOWN_EXACT or low.rstrip("s") in _KNOWN_EXACT:
        return True
    return bool(_KNOWN_PREFIX_RE.match(low))


def _is_heading(ln: _Line, median_size: float) -> bool:
    cleaned = clean_heading(ln.text)
    if not cleaned or ln.words > 16 or len(cleaned) > 120:
        return False
    if _is_known_heading(cleaned):
        return True
    numbered = bool(_NUMBERED_HEADING_RE.match(cleaned)) and ln.words <= 12
    ends_sentence = cleaned.endswith((".", "!", "?"))
    if numbered and not ends_sentence:
        return True
    if median_size > 0 and ln.size >= 1.08 * median_size and ln.words <= 16 and not ends_sentence:
        return True
    return bool(ln.bold and ln.words < 12 and not ends_sentence)


def _extract_title(lines: list[_Line], page: _Page, median_size: float) -> tuple[str | None, int | None]:
    """Title = largest-font, non-heading text in the top 40% of page 1.

    Stops at the first heading line (so pages without a title, e.g. the two-column
    fixture starting with "1 Introduction", yield ``None``). Returns (title, last_idx).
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

    if explicit_heading(top[0][1]):
        return None, None
    leading: list[tuple[int, _Line]] = []
    for i, ln in top:
        if explicit_heading(ln):
            break
        leading.append((i, ln))
    if not leading:
        return None, None
    max_size = max(ln.size for _, ln in leading)
    parts: list[str] = []
    last_idx: int | None = None
    for i, ln in leading:
        if ln.size >= max_size - 0.6:
            parts.append(ln.text)
            last_idx = i
        elif parts:
            break
    title = clean_heading(" ".join(parts))
    return (title or None), last_idx


def _extract_authors(lines: list[_Line], start_idx: int, page: _Page, title_size: float) -> list[Author]:
    """Best-effort author line(s): lines after the title and before abstract/first heading."""
    if page.number != 1:
        return []
    cutoff = 0.45 * page.height
    collected: list[str] = []
    for ln in lines[start_idx + 1:]:
        if ln.y0 > cutoff:
            break
        cleaned = clean_heading(ln.text)
        if not cleaned:
            continue
        if _is_known_heading(cleaned):
            break
        if ln.size >= title_size - 0.3 and not collected:
            continue
        if "@" in cleaned or re.search(
            r"\b(universit|department|institute|laborator|school|college)\b", cleaned, re.I
        ):
            continue
        if re.search(r"\d{4,}", cleaned):
            continue
        collected.append(cleaned)
    if not collected:
        return []
    joined = re.sub(r"[\d*\u2020\u2021]+", "", " ".join(collected))
    parts = re.split(r"\s*(?:,|;|\band\b|&)\s*", joined)
    authors: list[Author] = []
    seen: set[str] = set()
    for part in parts:
        name = re.sub(r"\s+", " ", part).strip(" .")
        if not name or len(name.split()) > 5 or name.lower() in seen:
            continue
        seen.add(name.lower())
        authors.append(Author(name=name))
    return authors


def _citation_markers(text: str) -> list[str]:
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


def _sentence_for(text: str, start: int, end: int) -> str:
    left = 0
    for m in _SENT_SPLIT_RE.finditer(text, 0, start):
        left = m.end()
    right_match = _SENT_SPLIT_RE.search(text, end)
    right = right_match.start() if right_match else len(text)
    return text[left:right].strip()


def _citation_contexts(text: str) -> list[CitationContext]:
    contexts: list[CitationContext] = []
    for regex in (_NUM_CITE_RE, _AUTHOR_YEAR_RE):
        for m in regex.finditer(text):
            sentence = _sentence_for(text, m.start(), m.end())
            if sentence:
                contexts.append(CitationContext(marker=m.group(0), ref_id=None, sentence=sentence))
    return contexts


def _parse_references(lines: list[str]) -> list[Reference]:
    """Split raw reference blocks on ``[n]``, numbered lines, or author-year starts."""
    joined = "\n".join(t.strip() for t in lines if t.strip())
    if not joined:
        return []
    if re.search(r"\[\d{1,4}\]", joined):
        chunks = [c.strip() for c in _REF_MARKER_RE.split(joined) if c.strip()]
    elif re.search(r"(?m)^\s*\d{1,4}\.\s+", joined):
        chunks = [c.strip() for c in re.split(r"(?m)(?=^\s*\d{1,4}\.\s+)", joined) if c.strip()]
    elif re.search(r"(?m)^[A-Z][a-z]+,\s", joined):
        chunks = [c.strip() for c in re.split(r"(?m)(?=^[A-Z][a-z]+,\s)", joined) if c.strip()]
    else:
        chunks = [joined]
    refs: list[Reference] = []
    for chunk in chunks:
        raw = re.sub(r"\s+", " ", chunk).strip()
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
        metadata = PaperRecord(paper_id=paper_id, title="", provider="upload", retrieved_at=utcnow())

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

        # block numbers on page 1 that belong to the title/author header
        skip_blocks: set[int] = set()
        if pages and title_idx is not None:
            title_bottom = 0.0
            for ln in page1_lines[: title_idx + 1]:
                if ln.y1 <= 0.4 * pages[0].height:
                    skip_blocks.add(ln.block_no)
                    title_bottom = max(title_bottom, ln.y1)
            for ln in page1_lines[title_idx + 1:]:
                if ln.y0 > 0.45 * pages[0].height:
                    break
                cleaned = clean_heading(ln.text)
                if _is_known_heading(cleaned):
                    break
                if ln.y0 < title_bottom:
                    continue
                if any(a.name.split()[0].lower() in cleaned.lower() for a in authors):
                    skip_blocks.add(ln.block_no)

        # ---- body walk ----
        sections: list[Section] = []
        para_counts: dict[str, int] = {}
        full_parts: list[str] = []
        char_cursor = 0
        reference_lines: list[str] = []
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
                    citation_markers=_citation_markers(text),
                    coords=boxes, char_start=start, char_end=end,
                    citation_contexts=_citation_contexts(text),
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

        for page in pages:
            ordered = _order_page_lines(page)
            for ln in ordered:
                if page.number == 1 and ln.block_no in skip_blocks:
                    continue
                text_line = ln.text.strip()
                if not text_line:
                    continue

                if _is_heading(ln, median_size):
                    cleaned_h = clean_heading(text_line)
                    norm = normalize_heading(cleaned_h)
                    if norm == "references":
                        flush_paragraph()
                        in_references = True
                        current_section = None
                        continue
                    in_references = False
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

                if in_references:
                    reference_lines.append(text_line)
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
        full_text = "\n\n".join(full_parts)

        metadata = PaperRecord(
            paper_id=paper_id,
            title=title or (Path(pdf_path).stem if pdf_path else ""),
            authors=authors,
            abstract=abstract_text.strip() if abstract_text else None,
            provider="upload",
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
