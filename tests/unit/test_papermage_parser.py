"""Unit tests for the papermage VILA adapter mapping helpers (M2-031).

These tests exercise the pure mapping layer with synthetic ``PapermageEntity``
records; they do not import papermage or run the VILA model, so they run in the
main environment without the predictor dependency stack.
"""
from __future__ import annotations

import pytest

from csmc07.parsing.papermage_parser import (
    PapermageEntity,
    PapermageParser,
    PapermageUnavailable,
    _parse_author_texts,
    entities_to_parsed,
)
from csmc07.schemas import ParsedPaper

PID = "p_0123456789ab"


def _entities() -> list[PapermageEntity]:
    return [
        PapermageEntity("Title", "A Papermage VILA Study\n", page=1, box=(50, 60, 500, 90), start=0, end=24),
        PapermageEntity("Author", "Ada Lovelace1\nUniversity of Analysis\nada@example.org", page=1, box=(50, 100, 250, 110)),
        PapermageEntity("Author", "Grace Hopper", page=1, box=(300, 100, 450, 110)),
        PapermageEntity("Abstract", "We compare parsers on real papers [1].", page=1, box=(50, 130, 500, 200)),
        PapermageEntity("Section", "1\nIntroduction", page=1, box=(50, 220, 300, 235)),
        PapermageEntity("Paragraph", "Prior work [1] motivates our comparison.", page=1, box=(50, 240, 500, 300)),
        PapermageEntity("Section", "2 Method", page=2, box=(50, 60, 250, 75)),
        PapermageEntity("Paragraph", "We use the VILA model and report findings.", page=2, box=(50, 80, 500, 140)),
        PapermageEntity("List", "First item\nSecond item", page=2, box=(50, 150, 500, 190)),
        PapermageEntity("Bibliography", "[1] A. Author. A Study of Parsers. 2020.\n[2] B. Writer. Another Paper. 2021.", page=3, box=(50, 60, 500, 140)),
        PapermageEntity("Footnote", "Supported by a grant.", page=2, box=(50, 700, 400, 720)),
        PapermageEntity("Header", "Running Header", page=2, box=(50, 20, 200, 30)),
    ]


def test_entities_to_parsed_maps_metadata_sections_references_and_citations():
    parsed = entities_to_parsed(
        _entities(),
        paper_id=PID,
        pdf_path="C:/corpus/example.pdf",
        version="papermage=0.20.0; model=test",
        duration_ms=123,
    )

    assert parsed.metadata.provider == "parsed"
    assert parsed.metadata.title == "A Papermage VILA Study"
    assert [a.name for a in parsed.metadata.authors] == ["Ada Lovelace", "Grace Hopper"]
    assert parsed.metadata.abstract == "We compare parsers on real papers [1]."

    headings = [s.heading for s in parsed.sections]
    assert headings == ["Abstract", "1 Introduction", "2 Method"]
    assert [s.heading_norm for s in parsed.sections] == ["abstract", "introduction", "method"]
    assert [s.section_id for s in parsed.sections] == ["s1", "s2", "s3"]

    paragraphs = [p for s in parsed.sections for p in s.paragraphs]
    texts = [p.text for p in paragraphs]
    assert texts[0] == "We compare parsers on real papers [1]."
    assert "Prior work [1] motivates our comparison." in texts
    assert "We use the VILA model and report findings." in texts
    assert "First item Second item" in texts
    assert "Supported by a grant." in texts
    assert all(p.coords for p in paragraphs)

    # References parsed, not leaked into full_text, and citation contract holds.
    assert len(parsed.references) == 2
    assert parsed.references[0].raw.startswith("[1] A. Author")
    assert parsed.references[1].raw.startswith("[2] B. Writer")
    assert "A Study of Parsers" not in parsed.full_text

    all_markers = [m for p in paragraphs for m in p.citation_markers]
    assert all_markers == ["b0", "b0"]
    assert all(m.startswith("b") for m in all_markers)
    contexts = [c for p in paragraphs for c in p.citation_contexts]
    assert len(contexts) == 2
    assert all(c.marker == "[1]" and c.ref_id == "b0" for c in contexts)

    # Char offsets are monotonic and paragraph ids unique.
    prev_end = 0
    for p in paragraphs:
        assert p.char_start is not None and p.char_end is not None
        assert p.char_start >= prev_end
        assert p.char_end == p.char_start + len(p.text)
        prev_end = p.char_end
    assert len({p.para_id for p in paragraphs}) == len(paragraphs)

    # Schema roundtrip + parser info.
    roundtrip = ParsedPaper.model_validate(parsed.model_dump(mode="json"))
    assert roundtrip.paper_id == PID
    assert parsed.parser.name == "papermage"
    assert parsed.parser.status == "ok"
    assert parsed.parser.errors == []
    assert parsed.parser.version == "papermage=0.20.0; model=test"
    assert parsed.parser.duration_ms == 123


def test_entities_to_parsed_reference_paragraph_not_leaked_and_markers_unresolved():
    entities = [
        PapermageEntity("Title", "No References Here", page=1),
        PapermageEntity("Section", "1 Introduction", page=1),
        PapermageEntity("Paragraph", "We cite [7] and (Doe et al., 2020) but have no bibliography.", page=1),
    ]
    parsed = entities_to_parsed(entities, paper_id=PID, pdf_path=None)
    para = parsed.sections[0].paragraphs[0]
    assert parsed.references == []
    # No references -> no resolved markers in Paragraph.citation_markers.
    assert para.citation_markers == []
    # Raw contexts still captured with resolution None.
    assert {c.marker for c in para.citation_contexts} == {"[7]", "(Doe et al., 2020)"}
    assert all(c.ref_id is None for c in para.citation_contexts)
    # Title fallback with pdf_path None -> empty string, no crash.
    assert parsed.metadata.title == "No References Here"


def test_entities_to_parsed_missing_title_falls_back_to_pdf_stem():
    entities = [
        PapermageEntity("Section", "1 Introduction", page=1),
        PapermageEntity("Paragraph", "Body text.", page=1),
    ]
    parsed = entities_to_parsed(entities, paper_id=PID, pdf_path="C:/papers/2601.00001.pdf")
    assert parsed.metadata.title == "2601.00001"
    assert parsed.metadata.provider == "parsed"
    assert parsed.metadata.authors == []


def test_entities_to_parsed_no_sections_records_error():
    parsed = entities_to_parsed(
        [PapermageEntity("Title", "Only a Title", page=1)],
        paper_id=PID,
        pdf_path="x.pdf",
    )
    assert parsed.sections == []
    assert parsed.parser.status == "ok"
    assert "NO_SECTIONS" in parsed.parser.errors


def test_parse_bibliography_drops_punctuation_only_chunks_and_renumbers():
    entities = [
        PapermageEntity("Bibliography", ",", page=1),
        PapermageEntity("Bibliography", "[1] A. Author. First Study. 2020.", page=1),
        PapermageEntity("Bibliography", "...", page=1),
        PapermageEntity("Bibliography", "[2] B. Writer. Second Study. 2021.", page=1),
    ]
    parsed = entities_to_parsed(
        [PapermageEntity("Section", "1 Introduction", page=1)]
        + entities,
        paper_id=PID,
        pdf_path="x.pdf",
    )
    assert [r.ref_id for r in parsed.references] == ["b0", "b1"]
    assert parsed.references[0].raw.startswith("[1] A. Author")
    assert parsed.references[1].raw.startswith("[2] B. Writer")


def test_parse_author_texts_filters_affiliations_and_dedupes():
    authors = _parse_author_texts(
        [
            "Ada Lovelace1\nDepartment of Computing\nada@example.org",
            "Grace Hopper\n\nAda Lovelace",
            "https://example.org",
        ]
    )
    assert [a.name for a in authors] == ["Ada Lovelace", "Grace Hopper"]


def test_parser_import_is_lazy_and_unavailable_returns_failed(monkeypatch):
    parser = PapermageParser()

    def _raise(*_args, **_kwargs):
        raise PapermageUnavailable("No module named 'smashed'")

    monkeypatch.setattr(parser, "_predict_entities", _raise)
    parsed = parser.parse("does_not_matter.pdf", PID)
    assert parsed.parser.status == "failed"
    assert parsed.parser.name == "papermage"
    assert parsed.parser.errors
    assert parsed.parser.errors[0].startswith("PAPERMAGE_UNAVAILABLE:")
    assert parsed.metadata.provider == "parsed"


def test_parser_parse_failure_is_isolated(monkeypatch):
    parser = PapermageParser()

    def _boom(*_args, **_kwargs):
        raise RuntimeError("unexpected pdfplumber failure")

    monkeypatch.setattr(parser, "_predict_entities", _boom)
    parsed = parser.parse("broken.pdf", PID)
    assert parsed.parser.status == "failed"
    assert parsed.parser.errors and parsed.parser.errors[0].startswith("PAPERMAGE_PARSE_FAILED:")
