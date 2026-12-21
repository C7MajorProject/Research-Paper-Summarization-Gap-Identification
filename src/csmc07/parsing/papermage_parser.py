"""Papermage VILA parser adapter (M2-031).

This adapter wraps papermage's ``PDFPlumberParser`` and the official
``IVILATokenClassificationPredictor`` (VILA, ``allenai/ivila-row-layoutlm-finetuned-s2vl-v2``)
and maps the predicted entities onto the canonical ``ParsedPaper`` schema.

Two implementation notes are intentional and must be documented in any report
that uses this adapter:

* ``papermage.recipes.CoreRecipe`` is not used directly.  Its PubLayNet layout
  model URL is dead upstream and its ``iopath`` cache path fails on Windows for
  the ``?dl=1`` Download URL.  Instead the VILA predictor that ``CoreRecipe``
  itself uses for Title/Author/Abstract/Section/Paragraph/Bibliography labels
  is invoked directly.
* VILA expects a ``blocks`` layer as a visual grouping feature.  Because the
  PubLayNet block predictor cannot be instantiated, a deterministic heuristic
  row-grouping block layer is attached before prediction.  It is *not* the
  stock PubLayNet model and must not be described as stock ``CoreRecipe``.

All papermage imports are lazy so importing this module (and its pure mapping
helpers) works in the main environment where ``papermage[predictors]`` is not
installed.  The predictor requires the isolated pinned environment
(``transformers==4.31.0``, ``tokenizers==0.13.3``, ``smashed==0.1.10``) because
the main environment's ``transformers``/``tokenizers`` conflict with smashed.
"""
from __future__ import annotations

import base64
import importlib.metadata
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from csmc07.parsing.base import ParserError
from csmc07.parsing.headings import normalize_heading
from csmc07.parsing.pymupdf_parser import (
    _citation_contexts,
    _looks_like_affiliation_or_address,
    _parse_references,
    _resolved_citation_markers,
)
from csmc07.parsing.text_clean import clean_heading, clean_paragraph
from csmc07.schemas import (
    Author,
    Box,
    PaperRecord,
    Paragraph,
    ParsedPaper,
    ParserInfo,
    Reference,
    Section,
    utcnow,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL_NAME = "allenai/ivila-row-layoutlm-finetuned-s2vl-v2"
PAPERMAGE_PARSER_NAME = "papermage"

# VILA entity labels that carry body text in reading order.  Metadata layers
# (Title/Author/Abstract/Keywords), headings (Section) and references
# (Bibliography) are mapped separately; Header/Footer/Figure are dropped.
_BODY_LABELS = frozenset(
    {"Paragraph", "List", "Equation", "Footnote", "Caption", "Table"}
)


class PapermageUnavailable(ParserError):
    """Papermage predictor dependencies are not importable in this environment."""


@dataclass(frozen=True)
class PapermageEntity:
    """Plain, papermage-independent view of one predicted VILA entity.

    ``box`` is an optional absolute-page coordinate box ``(x0, y0, x1, y1)``.
    Keeping this dataclass independent of papermage lets the mapping logic be
    unit-tested without installing the predictor stack.
    """

    label: str
    text: str
    page: int = 1
    box: tuple[float, float, float, float] | None = None
    start: int = 0
    end: int = 0


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _heading_text(text: str) -> str:
    # VILA often emits a newline between a section number and title
    # ("1\nIntroduction"); clean_heading collapses whitespace and maps
    # punctuation while preserving casing for provenance.
    return clean_heading(text)


def _parse_author_texts(texts: Sequence[str]) -> list[Author]:
    """Map VILA Author entity texts to ``Author`` records.

    Each non-empty line becomes a candidate name; affiliation/address-like
    lines (emails, URLs, university/department markers) are ignored, trailing
    superscript digits are stripped, and exact case-insensitive duplicates are
    removed while preserving order.
    """
    authors: list[Author] = []
    seen: set[str] = set()
    for raw in texts:
        for line in (raw or "").splitlines():
            name = _collapse(line).strip(" ,;")
            if not name:
                continue
            if (
                "@" in name
                or "http" in name.lower()
                or "www." in name.lower()
                or _looks_like_affiliation_or_address(name)
            ):
                continue
            # Strip superscript/footnote digits glued to the end of a name
            # (e.g. "Ashish Vaswani1") without touching years/numbers inside.
            name = re.sub(r"(?<=\w)\d+$", "", name).strip()
            if not name or len(name) > 120:
                continue
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            authors.append(Author(name=name))
    return authors


def _parse_bibliography(entities: Sequence[PapermageEntity]) -> list[Reference]:
    """Parse VILA Bibliography entity texts into resolved ``Reference`` records."""
    parts = [e.text.strip() for e in entities if (e.text or "").strip()]
    if not parts:
        return []
    refs = _parse_references(["\n".join(parts)])
    cleaned: list[Reference] = []
    for ref in refs:
        # Drop punctuation-only fragments (e.g. a stray "," chunk emitted when
        # a bibliography span starts on a separator) and renumber sequentially.
        if len(re.sub(r"[^0-9A-Za-z]", "", ref.raw or "")) < 4:
            continue
        cleaned.append(ref.model_copy(update={"ref_id": f"b{len(cleaned)}"}))
    return cleaned


def _schema_box(page: int, box: tuple[float, float, float, float] | None) -> list[Box]:
    if box is None:
        return []
    x0, y0, x1, y1 = box
    return [
        Box(
            page=int(page),
            x=round(float(x0), 2),
            y=round(float(y0), 2),
            w=round(max(0.0, float(x1) - float(x0)), 2),
            h=round(max(0.0, float(y1) - float(y0)), 2),
        )
    ]


def entities_to_parsed(
    entities: Sequence[PapermageEntity],
    *,
    paper_id: str,
    pdf_path: str,
    version: str | None = None,
    duration_ms: int = 0,
) -> ParsedPaper:
    """Map ordered VILA entities onto a canonical ``ParsedPaper``.

    Mapping rules (documented for M2-031 comparison):

    * ``Title`` -> ``metadata.title`` (falls back to the PDF stem only when no
      title entity was predicted, matching ``PyMuPdfParser``).
    * ``Author`` -> ``metadata.authors`` via :func:`_parse_author_texts`.
    * ``Abstract`` -> ``metadata.abstract`` plus an ``Abstract`` section at the
      front of ``sections`` so the section structure matches the other parsers.
    * ``Section`` -> section headings (raw text cleaned, numbered headings kept,
      ``heading_norm`` from the shared normaliser).
    * ``Paragraph``/``List``/``Equation``/``Footnote``/``Caption``/``Table`` ->
      paragraphs in the current section, with coordinates when available.
    * ``Bibliography`` -> ``references`` only; bibliography text is never added
      to ``full_text`` (prevents reference leakage).
    * Citation markers/contexts are populated after reference parsing using the
      same canonical contract as ``PyMuPdfParser``: ``Paragraph.citation_markers``
      holds resolved ``ref_id`` tokens, ``CitationContext.marker`` holds the raw
      display marker and ``ref_id`` the resolution (or ``None``).
    """
    title_entities = [e for e in entities if e.label == "Title"]
    author_entities = [e for e in entities if e.label == "Author"]
    abstract_entities = [e for e in entities if e.label == "Abstract"]
    bibliography_entities = [e for e in entities if e.label == "Bibliography"]

    title = next((_heading_text(e.text) for e in title_entities if _heading_text(e.text)), "")
    authors = _parse_author_texts([e.text for e in author_entities])
    abstract_blocks = [
        (e, clean_paragraph(e.text))
        for e in abstract_entities
        if clean_paragraph(e.text)
    ]
    abstract_text = " ".join(text for _, text in abstract_blocks) or None
    references = _parse_bibliography(bibliography_entities)

    sections: list[Section] = []
    para_counts: dict[str, int] = {}
    full_parts: list[str] = []
    char_cursor = 0
    section_counter = 0
    errors: list[str] = []

    def new_section(heading: str | None, heading_norm: str | None, page_no: int) -> Section:
        nonlocal section_counter
        if heading is None:
            for existing in sections:
                if existing.section_id == "front":
                    return existing
            sec = Section(
                section_id="front",
                heading=None,
                heading_norm=None,
                page_start=page_no,
                page_end=page_no,
            )
            sections.append(sec)
            return sec
        section_counter += 1
        sec = Section(
            section_id=f"s{section_counter}",
            heading=heading,
            heading_norm=heading_norm,
            page_start=page_no,
            page_end=page_no,
        )
        sections.append(sec)
        return sec

    def add_paragraph(sec: Section, entity: PapermageEntity) -> None:
        nonlocal char_cursor
        text = clean_paragraph(entity.text)
        if not text:
            return
        n = para_counts.get(sec.section_id, 0)
        para_counts[sec.section_id] = n + 1
        start = char_cursor
        end = start + len(text)
        sec.paragraphs.append(
            Paragraph(
                para_id=f"{sec.section_id}.p{n}",
                page=entity.page,
                text=text,
                citation_markers=[],
                coords=_schema_box(entity.page, entity.box),
                char_start=start,
                char_end=end,
                citation_contexts=[],
            )
        )
        if sec.page_start is None:
            sec.page_start = entity.page
        if entity.page is not None:
            sec.page_end = (
                entity.page
                if sec.page_end is None
                else max(sec.page_end, entity.page)
            )
        full_parts.append(text)
        char_cursor = end + 2  # "\n\n" separator between paragraphs

    current_section: Section | None = None

    # Abstract section first (metadata abstract entities are predicted before
    # the first numbered Section entity).
    if abstract_blocks:
        first_page = abstract_blocks[0][0].page
        abstract_section = new_section("Abstract", "abstract", first_page)
        for entity, _text in abstract_blocks:
            add_paragraph(abstract_section, entity)
        current_section = abstract_section

    for entity in entities:
        label = entity.label
        if label == "Section":
            heading = _heading_text(entity.text)
            if not heading:
                continue
            norm = normalize_heading(heading)
            current_section = new_section(heading, norm, entity.page)
            continue
        if label in _BODY_LABELS:
            if current_section is None:
                current_section = new_section(None, None, entity.page)
            add_paragraph(current_section, entity)
            continue
        # Title/Author/Abstract/Bibliography/Keywords/Header/Footer/Figure are
        # intentionally not added to body paragraphs.

    # Citation contract (same as PyMuPdfParser).  Apply after references are
    # known so markers resolve to b<n> ref_ids.
    for sec in sections:
        for para in sec.paragraphs:
            para.citation_markers = _resolved_citation_markers(para.text, references)
            para.citation_contexts = _citation_contexts(para.text, references)

    sections = [s for s in sections if s.paragraphs or s.heading]
    full_text = "\n\n".join(full_parts)
    if not sections:
        errors.append("NO_SECTIONS")

    metadata = PaperRecord(
        paper_id=paper_id,
        title=title or (Path(pdf_path).stem if pdf_path else ""),
        authors=authors,
        abstract=abstract_text,
        provider="parsed",
        retrieved_at=utcnow(),
    )
    info = ParserInfo(
        name=PAPERMAGE_PARSER_NAME,
        version=version,
        status="ok",
        duration_ms=duration_ms,
        errors=errors,
    )
    return ParsedPaper(
        paper_id=paper_id,
        metadata=metadata,
        sections=sections,
        references=references,
        full_text=full_text,
        parser=info,
        pdf_path=str(pdf_path),
    )


def _metadata_version(distribution: str) -> str | None:
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def _adapter_version(model_name: str) -> str:
    parts = []
    for pkg in ("papermage", "vila", "smashed", "transformers", "tokenizers"):
        ver = _metadata_version(pkg)
        if ver:
            parts.append(f"{pkg}={ver}")
    parts.append(f"model={model_name}")
    return "; ".join(parts)


def _attach_heuristic_blocks(doc: Any) -> int:
    """Attach a deterministic row-grouping ``blocks`` layer to a papermage doc.

    Deviation from stock ``CoreRecipe``: PubLayNet block predictor weights are
    unavailable (dead upstream URL / Windows iopath bug).  VILA only uses the
    block layer as a visual grouping feature.  Rows on each page are grouped
    when they overlap horizontally and are vertically adjacent, producing a
    deterministic block id per visual text block.
    """
    from papermage.magelib import BlocksFieldName, Entity

    rows = list(doc.rows)
    by_page: dict[int, list[Any]] = {}
    for row in rows:
        if not row.boxes:
            continue
        box = row.boxes[0]
        pg = int(getattr(box, "page", 0) or 0)
        by_page.setdefault(pg, []).append(row)

    blocks: list[Any] = []
    for _pg, page_rows in sorted(by_page.items()):
        page_rows.sort(
            key=lambda r: (
                r.boxes[0].xy_coordinates[1],
                r.boxes[0].xy_coordinates[0],
            )
        )
        current_spans: list[Any] | None = None
        current_box: list[float] | None = None
        last_row: Any = None
        for row in page_rows:
            x0, y0, x1, y1 = row.boxes[0].xy_coordinates
            spans = list(row.spans or [])
            if current_spans is None or current_box is None:
                current_spans = list(spans)
                current_box = [x0, y0, x1, y1]
                last_row = row
                continue
            cx0, cy0, cx1, cy1 = current_box
            height = max(cy1 - cy0, 1e-6)
            overlap = max(0.0, min(cx1, x1) - max(cx0, x0))
            min_width = max(1e-6, min(cx1 - cx0, x1 - x0))
            gap = y0 - cy1
            same_col = (overlap / min_width) > 0.35 and abs(x0 - cx0) < 0.06
            if same_col and -0.01 <= gap <= 1.6 * height:
                current_spans.extend(spans)
                current_box = [
                    min(cx0, x0),
                    min(cy0, y0),
                    max(cx1, x1),
                    max(cy1, y1),
                ]
                last_row = row
            else:
                blocks.append(
                    Entity(spans=current_spans, boxes=[last_row.boxes[0]])
                )
                current_spans = list(spans)
                current_box = [x0, y0, x1, y1]
                last_row = row
        if current_spans is not None and last_row is not None:
            blocks.append(Entity(spans=current_spans, boxes=[last_row.boxes[0]]))
    doc.annotate_layer(name=BlocksFieldName, entities=blocks)
    return len(blocks)


class PapermageParser:
    """VILA-based papermage adapter implementing the ``PdfParser`` protocol.

    Predictor loading is lazy and cached per instance.  ``parse`` never raises:
    dependency/import failures produce a failed ``ParsedPaper`` with
    ``PAPERMAGE_UNAVAILABLE`` so callers can record the blocker without
    crashing.
    """

    name = PAPERMAGE_PARSER_NAME

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        predictor: Any | None = None,
        *,
        predictor_cache: bool = True,
    ) -> None:
        self.model_name = model_name
        self._predictor = predictor
        self._predictor_cache = predictor_cache
        self._version: str | None = None
        self.last_timings: dict[str, float] = {}
        self.last_entity_counts: dict[str, int] = {}
        self.last_n_blocks: int | None = None

    def version(self) -> str | None:
        if self._version is None:
            self._version = _adapter_version(self.model_name)
        return self._version

    def load(self) -> float:
        """Load the VILA predictor if needed; returns load time in ms."""
        if self._predictor is not None:
            return 0.0
        t0 = time.perf_counter()
        try:
            from papermage.predictors import IVILATokenClassificationPredictor
        except Exception as exc:  # missing smashed/predictors extra or conflict
            raise PapermageUnavailable(
                f"papermage VILA predictor unavailable: {type(exc).__name__}: {exc}"
            ) from exc
        try:
            self._predictor = IVILATokenClassificationPredictor.from_pretrained(
                self.model_name
            )
        except Exception as exc:
            raise PapermageUnavailable(
                f"papermage VILA predictor load failed: {type(exc).__name__}: {exc}"
            ) from exc
        return round((time.perf_counter() - t0) * 1000, 2)

    def _predict_entities(self, pdf_path: str) -> tuple[list[PapermageEntity], dict[str, float]]:
        """Run PDFPlumberParser + VILA and return plain ``PapermageEntity`` records."""
        try:
            import fitz  # PyMuPDF
            from papermage.magelib import Image
            from papermage.parsers.pdfplumber_parser import PDFPlumberParser
            from papermage.rasterizers.rasterizer import Rasterizer
        except Exception as exc:
            raise PapermageUnavailable(
                f"papermage runtime unavailable: {type(exc).__name__}: {exc}"
            ) from exc

        # Ensure predictor is loaded before starting per-parse timing unless the
        # caller already called load(); load time is tracked separately.
        t_load0 = time.perf_counter()
        self.load()
        load_ms = round((time.perf_counter() - t_load0) * 1000, 2)

        t_parse0 = time.perf_counter()
        doc = PDFPlumberParser().parse(input_pdf_path=pdf_path)
        parse_ms = round((time.perf_counter() - t_parse0) * 1000, 2)

        # Rasterize pages at 72 dpi with PyMuPDF for VILA image features.
        images = []
        fdoc = fitz.open(pdf_path)
        try:
            for page in fdoc:
                pix = page.get_pixmap(dpi=72)
                img = Image.from_base64(
                    base64.b64encode(pix.tobytes("png")).decode("ascii")
                )
                images.append(img)
        finally:
            fdoc.close()
        doc.annotate_images(images=images)
        Rasterizer.attach_images(images=images, doc=doc)

        n_blocks = _attach_heuristic_blocks(doc)
        self.last_n_blocks = n_blocks

        t_pred0 = time.perf_counter()
        raw_entities = self._predictor.predict(doc=doc)
        predict_ms = round((time.perf_counter() - t_pred0) * 1000, 2)

        symbols = doc.symbols
        if not isinstance(symbols, str):
            symbols = "".join(
                getattr(sym, "symbol", str(sym)) for sym in symbols
            )

        # Precompute token spans/absolute boxes per page for entity page/box
        # derivation (VILA returns spans only, no boxes).
        from papermage.magelib import TokensFieldName

        page_sizes: list[tuple[float, float]] = []
        for i, page in enumerate(doc.pages):
            w = float(getattr(doc.images[i].pilimage, "width", 0) or 0)
            h = float(getattr(doc.images[i].pilimage, "height", 0) or 0)
            if w <= 0 or h <= 0:
                # Fallback: normalized page box has no pixel size; use 1.0
                w = h = 1.0
            page_sizes.append((w, h))

        page_tokens: list[list[tuple[int, int, tuple[float, float, float, float]]]] = []
        for p_idx, page in enumerate(doc.pages):
            w, h = page_sizes[p_idx]
            tokens_info: list[tuple[int, int, tuple[float, float, float, float]]] = []
            for tok in page.intersect_by_span(name=TokensFieldName):
                if not tok.boxes:
                    continue
                x0, y0, x1, y1 = (
                    tok.boxes[0].to_absolute(page_width=w, page_height=h).xy_coordinates
                )
                tokens_info.append(
                    (int(tok.start), int(tok.end), (float(x0), float(y0), float(x1), float(y1)))
                )
            page_tokens.append(tokens_info)

        def page_for_span(start: int, end: int) -> int:
            best_page, best_overlap = 0, -1
            for p_idx, tokens_info in enumerate(page_tokens):
                overlap = 0
                for ts, te, _box in tokens_info:
                    if te > start and ts < end:
                        overlap += 1
                if overlap > best_overlap:
                    best_page, best_overlap = p_idx, overlap
            return best_page

        result_entities: list[PapermageEntity] = []
        label_counts: dict[str, int] = {}
        for raw in raw_entities:
            label = getattr(getattr(raw, "metadata", None), "label", None)
            if not label:
                continue
            spans = list(getattr(raw, "spans", None) or [])
            if not spans:
                continue
            start = min(int(s.start) for s in spans)
            end = max(int(s.end) for s in spans)
            if end <= start:
                continue
            text = symbols[start:end]
            p_idx = page_for_span(start, end)
            x0 = y0 = float("inf")
            x1 = y1 = float("-inf")
            found_box = False
            for ts, te, (tx0, ty0, tx1, ty1) in page_tokens[p_idx]:
                if te > start and ts < end:
                    x0, y0 = min(x0, tx0), min(y0, ty0)
                    x1, y1 = max(x1, tx1), max(y1, ty1)
                    found_box = True
            box = (x0, y0, x1, y1) if found_box else None
            result_entities.append(
                PapermageEntity(
                    label=str(label),
                    text=text,
                    page=p_idx + 1,
                    box=box,
                    start=start,
                    end=end,
                )
            )
            label_counts[str(label)] = label_counts.get(str(label), 0) + 1
        self.last_entity_counts = label_counts
        timings = {
            "load_ms": round(load_ms, 2),
            "parse_ms": round(parse_ms, 2),
            "predict_ms": round(predict_ms, 2),
            "n_blocks": float(n_blocks),
        }
        return result_entities, timings

    def parse(self, pdf_path: str, paper_id: str) -> ParsedPaper:
        """Parse ``pdf_path`` into ``ParsedPaper``; never raises."""
        t0 = time.perf_counter()
        version = self.version()
        self.last_timings = {}
        self.last_entity_counts = {}
        try:
            entities, timings = self._predict_entities(pdf_path)
        except PapermageUnavailable as exc:
            logger.warning("papermage unavailable for %s: %s", pdf_path, exc)
            self.last_timings = {}
            return ParsedPaper(
                paper_id=paper_id,
                metadata=PaperRecord(
                    paper_id=paper_id, title="", provider="parsed", retrieved_at=utcnow()
                ),
                pdf_path=str(pdf_path),
                parser=ParserInfo(
                    name=self.name,
                    version=version,
                    status="failed",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    errors=[f"PAPERMAGE_UNAVAILABLE: {exc}"],
                ),
            )
        except Exception as exc:  # per-file failure isolation
            logger.warning("papermage parse failed for %s: %s", pdf_path, exc)
            self.last_timings = {}
            return ParsedPaper(
                paper_id=paper_id,
                metadata=PaperRecord(
                    paper_id=paper_id, title="", provider="parsed", retrieved_at=utcnow()
                ),
                pdf_path=str(pdf_path),
                parser=ParserInfo(
                    name=self.name,
                    version=version,
                    status="failed",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    errors=[f"PAPERMAGE_PARSE_FAILED: {type(exc).__name__}: {exc}"],
                ),
            )
        self.last_timings = timings
        ms = int((time.perf_counter() - t0) * 1000)
        try:
            parsed = entities_to_parsed(
                entities,
                paper_id=paper_id,
                pdf_path=str(pdf_path),
                version=version,
                duration_ms=ms,
            )
            # Preserve full wall time including mapping.
            parsed.parser.duration_ms = ms
            return parsed
        except Exception as exc:
            logger.warning("papermage mapping failed for %s: %s", pdf_path, exc)
            return ParsedPaper(
                paper_id=paper_id,
                metadata=PaperRecord(
                    paper_id=paper_id, title="", provider="parsed", retrieved_at=utcnow()
                ),
                pdf_path=str(pdf_path),
                parser=ParserInfo(
                    name=self.name,
                    version=version,
                    status="failed",
                    duration_ms=ms,
                    errors=[f"PAPERMAGE_MAPPING_FAILED: {type(exc).__name__}: {exc}"],
                ),
            )
