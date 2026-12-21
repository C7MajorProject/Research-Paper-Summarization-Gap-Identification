"""GROBID TEI XML → ``ParsedPaper`` converter (M2-023).

Uses lxml. Missing optional parts become empty/None; malformed XML raises
:class:`TeiParseError` (the router falls back to PyMuPDF).
"""
from __future__ import annotations

import re
from pathlib import Path

from lxml import etree

from csmc07.parsing.base import TeiParseError
from csmc07.parsing.headings import normalize_heading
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

TEI_NS = "http://www.tei-c.org/ns/1.0"
NS = {"ns": TEI_NS}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
_WS_RE = re.compile(r"\s+")
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_YEAR_RE = re.compile(r"\b(1[6-9]\d{2}|20\d{2}|2100)\b")


def _norm(text: str | None) -> str:
    return _WS_RE.sub(" ", (text or "")).strip()


def _xp(node, expr: str) -> list:
    return node.xpath(expr, namespaces=NS)


def _pers_name_text(pers) -> str:
    """Join structured persName children (forename/surname/...) with spaces."""
    parts = [_norm(child.text or "") for child in pers if isinstance(child.tag, str)]
    parts = [p for p in parts if p]
    if parts:
        return " ".join(parts)
    return _norm("".join(pers.itertext()))


def _first_text(node, expr: str) -> str | None:
    hits = _xp(node, expr)
    for h in hits:
        txt = _norm("".join(h.itertext()) if hasattr(h, "itertext") else str(h))
        if txt:
            return txt
    return None


def parse_coords(coords: str | None, note: str = "") -> list[Box]:
    """Parse GROBID ``coords="p,x,y,w,h;..."`` strings into ``Box`` objects."""
    if not coords:
        return []
    boxes: list[Box] = []
    for part in str(coords).split(";"):
        tokens = [t.strip() for t in part.split(",")]
        if len(tokens) < 5:
            continue
        try:
            page = int(float(tokens[0]))
            x, y, w, h = (float(t) for t in tokens[1:5])
        except ValueError:
            continue
        if page <= 0:
            continue
        boxes.append(Box(page=page, x=x, y=y, w=w, h=h))
    return boxes


def _sentence_for(text: str, start: int, end: int) -> str:
    left = 0
    for m in _SENT_SPLIT_RE.finditer(text, 0, start):
        left = m.end()
    right_match = _SENT_SPLIT_RE.search(text, end)
    right = right_match.start() if right_match else len(text)
    return text[left:right].strip()


def _abstract_from_header(root) -> str | None:
    parts = [
        _norm("".join(p.itertext()))
        for p in _xp(root, "//ns:teiHeader//ns:profileDesc/ns:abstract//ns:p")
    ]
    parts = [p for p in parts if p]
    if not parts:
        whole = _first_text(root, "//ns:teiHeader//ns:profileDesc/ns:abstract")
        return whole or None
    return " ".join(parts)


def _authors_from_header(root) -> list[Author]:
    authors: list[Author] = []
    seen: set[str] = set()
    nodes = _xp(root, "//ns:sourceDesc//ns:analytic/ns:author")
    if not nodes:
        nodes = _xp(root, "//ns:teiHeader//ns:titleStmt/ns:author")
    for author in nodes:
        pers = _xp(author, "./ns:persName")
        name = _pers_name_text(pers[0]) if pers else _norm("".join(author.itertext()))
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        aff = _first_text(author, "./ns:affiliation/ns:orgName")
        authors.append(Author(name=name, affiliation=aff))
    return authors


def _parse_reference(bibl, idx: int) -> Reference:
    ref_id = bibl.get(XML_ID) or bibl.get("id") or f"b{idx}"
    ref_id = str(ref_id).lstrip("#")
    raw = _norm("".join(bibl.itertext())) or None
    title = (
        _first_text(bibl, "./ns:analytic/ns:title")
        or _first_text(bibl, "./ns:monogr/ns:title")
        or _first_text(bibl, ".//ns:title")
    )
    authors = []
    for a in _xp(bibl, "./ns:analytic/ns:author/ns:persName") + _xp(bibl, "./ns:monogr/ns:author/ns:persName"):
        name = _pers_name_text(a)
        if name and name not in authors:
            authors.append(name)
    year: int | None = None
    for date in _xp(bibl, ".//ns:date"):
        when = date.get("when") or _norm("".join(date.itertext()))
        m = _YEAR_RE.search(when or "")
        if m:
            year = int(m.group(1))
            break
    if year is None and raw:
        years = _YEAR_RE.findall(raw)
        year = int(years[-1]) if years else None
    venue = _first_text(bibl, "./ns:monogr/ns:title[@level='j']") or _first_text(bibl, "./ns:monogr/ns:title")
    doi = _first_text(bibl, ".//ns:idno[@type='DOI']")
    if doi:
        doi = doi.lower().strip()
    return Reference(ref_id=ref_id, raw=raw, title=title, authors=authors, year=year, venue=venue, doi=doi)


def tei_to_parsed(
    tei_xml: str,
    paper_id: str,
    pdf_path: str | None = None,
    parser_name: str = "grobid",
    parser_version: str | None = None,
) -> ParsedPaper:
    """Convert GROBID TEI XML into a validated ``ParsedPaper``.

    Raises ``TeiParseError`` for malformed XML or a document without a TEI ``text`` element.
    """
    if not tei_xml or not tei_xml.strip():
        raise TeiParseError("empty TEI XML")
    try:
        parser = etree.XMLParser(recover=False, resolve_entities=False, no_network=True)
        root = etree.fromstring(tei_xml.encode("utf-8"), parser=parser)
    except (etree.XMLSyntaxError, ValueError) as exc:
        raise TeiParseError(f"malformed TEI XML: {exc}") from exc
    if root is None or etree.QName(root).localname != "TEI":
        raise TeiParseError("root element is not TEI")
    body_nodes = _xp(root, "//ns:text/ns:body")
    if not body_nodes:
        raise TeiParseError("TEI has no text/body element")
    body = body_nodes[0]

    title = (
        _first_text(root, "//ns:teiHeader//ns:titleStmt/ns:title[@type='main']")
        or _first_text(root, "//ns:teiHeader//ns:titleStmt/ns:title")
        or ""
    )
    authors = _authors_from_header(root)
    abstract = _abstract_from_header(root)

    # ---- references (parsed first so citation markers can be validated) ----
    references: list[Reference] = []
    for i, bibl in enumerate(_xp(root, "//ns:back//ns:listBibl//ns:biblStruct")):
        references.append(_parse_reference(bibl, i))
    # if back has no biblStruct, check body listBibl
    if not references:
        for i, bibl in enumerate(_xp(body, ".//ns:listBibl//ns:biblStruct")):
            references.append(_parse_reference(bibl, i))
    valid_ref_ids = {r.ref_id for r in references}

    # ---- body sections ----
    sections: list[Section] = []
    full_parts: list[str] = []
    char_cursor = 0
    section_counter = 0

    def heading_path(div) -> list[str]:
        parts: list[str] = []
        node = div
        while node is not None and node.tag == f"{{{TEI_NS}}}div":
            head = _xp(node, "./ns:head")
            if head:
                h = _norm("".join(head[0].itertext()))
                if h:
                    parts.append(h)
            node = node.getparent()
        parts.reverse()
        return parts

    for div in _xp(body, ".//ns:div"):
        heads = _xp(div, "./ns:head")
        own_head = _norm("".join(heads[0].itertext())) if heads else None
        div_type = (div.get("type") or "").lower()
        if own_head and normalize_heading(own_head) == "references":
            continue
        if div_type == "references":
            continue
        p_nodes = _xp(div, "./ns:p")
        if not p_nodes:
            continue
        path = heading_path(div)
        heading = " > ".join(path) if path else None
        heading_norm = normalize_heading(path[-1] if path else None)
        section_counter += 1
        sid = f"s{section_counter}"
        head_boxes = parse_coords(heads[0].get("coords") if heads else None)
        sec = Section(section_id=sid, heading=heading, heading_norm=heading_norm,
                      page_start=head_boxes[0].page if head_boxes else None,
                      page_end=head_boxes[-1].page if head_boxes else None)
        para_n = 0
        for p in p_nodes:
            text = _norm("".join(p.itertext()))
            if not text:
                continue
            boxes = parse_coords(p.get("coords"))
            # include sentence-level coords when present (kept for future evidence links)
            for s in _xp(p, ".//ns:s[@coords]"):
                boxes.extend(parse_coords(s.get("coords")))
            page = boxes[0].page if boxes else sec.page_start
            markers: list[str] = []
            contexts: list[CitationContext] = []
            ref_tags = _xp(p, ".//ns:ref[@type='bibr']")
            for ref in ref_tags:
                target = (ref.get("target") or "").strip()
                raw_ref_id = target.lstrip("#") if target else None
                ref_id = raw_ref_id if raw_ref_id in valid_ref_ids else None
                marker_text = _norm("".join(ref.itertext())) or (raw_ref_id or "")
                if ref_id and ref_id not in markers:
                    markers.append(ref_id)
                if marker_text and marker_text in text:
                    idx = text.find(marker_text)
                    sent = _sentence_for(text, idx, idx + len(marker_text))
                elif raw_ref_id and raw_ref_id in text:
                    idx = text.find(raw_ref_id)
                    sent = _sentence_for(text, idx, idx + len(raw_ref_id))
                else:
                    sent = _sentence_for(text, 0, 0)
                if sent:
                    contexts.append(CitationContext(marker=marker_text, ref_id=ref_id, sentence=sent))
            # capture numeric markers when no linked <ref> tags are present;
            # resolve [n] by reference order and never emit raw markers in citation_markers
            if not ref_tags:
                for m in re.finditer(r"\[(\d+(?:\s*[,;\u2013-]\s*\d+)*)\]", text):
                    raw_marker = m.group(0)
                    numbers: list[int] = []
                    for piece in re.split(r"[,;]", m.group(1)):
                        piece = piece.strip()
                        rng = re.match(r"^(\d+)\s*[\u2013-]\s*(\d+)$", piece)
                        if rng:
                            a, b = int(rng.group(1)), int(rng.group(2))
                            if 0 < a <= b <= a + 30:
                                numbers.extend(range(a, b + 1))
                        elif piece.isdigit():
                            numbers.append(int(piece))
                    resolved = [
                        references[n - 1].ref_id for n in numbers if 1 <= n <= len(references)
                    ]
                    for ref_id in resolved:
                        if ref_id not in markers:
                            markers.append(ref_id)
                    sent = _sentence_for(text, m.start(), m.end())
                    if sent:
                        if resolved:
                            for ref_id in resolved:
                                contexts.append(
                                    CitationContext(marker=raw_marker, ref_id=ref_id, sentence=sent)
                                )
                        else:
                            contexts.append(
                                CitationContext(marker=raw_marker, ref_id=None, sentence=sent)
                            )
            start = char_cursor
            end = start + len(text)
            para = Paragraph(
                para_id=f"{sid}.p{para_n}", page=page, text=text,
                citation_markers=markers, coords=boxes,
                char_start=start, char_end=end, citation_contexts=contexts,
            )
            sec.paragraphs.append(para)
            para_n += 1
            full_parts.append(text)
            char_cursor = end + 2
            if page is not None:
                sec.page_start = page if sec.page_start is None else min(sec.page_start, page)
                sec.page_end = page if sec.page_end is None else max(sec.page_end, page)
        if sec.paragraphs:
            sections.append(sec)

    metadata = PaperRecord(
        paper_id=paper_id,
        title=title or (Path(pdf_path).stem if pdf_path else ""),
        authors=authors,
        abstract=abstract,
        provider="parsed",
        retrieved_at=utcnow(),
    )
    info = ParserInfo(name=parser_name, version=parser_version, status="ok", duration_ms=0, errors=[])
    return ParsedPaper(
        paper_id=paper_id,
        metadata=metadata,
        sections=sections,
        references=references,
        full_text="\n\n".join(full_parts),
        parser=info,
        pdf_path=pdf_path,
    )
