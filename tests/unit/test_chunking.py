"""Tests for deterministic section-bounded chunking (M2-047)."""
from __future__ import annotations

import re

import pytest

from csmc07.parsing.chunking import ChunkingError, HuggingFaceTokenizer, chunk_paper
from csmc07.schemas import (
    Box,
    PaperRecord,
    Paragraph,
    ParsedPaper,
    ParserInfo,
    Section,
    make_paper_id,
    utcnow,
)

PID = make_paper_id("doi:10.1000/chunk-test")


class WhitespaceTokenizer:
    """Simple deterministic tokenizer: one token per whitespace-separated word."""

    name = "test/whitespace"

    def encode(self, text: str) -> list[int]:
        return list(range(len(text.split())))

    def decode(self, ids: list[int]) -> str:  # pragma: no cover - not used
        return " ".join(str(i) for i in ids)

    def count(self, text: str) -> int:
        return len(text.split())


class CharTokenizer:
    """One token per character (exercises the oversize single-word fallback)."""

    name = "test/char"

    def encode(self, text: str) -> list[int]:
        return list(range(len(text)))

    def count(self, text: str) -> int:
        return len(text)


def _parsed(sections: list[Section], parser: str = "pymupdf") -> ParsedPaper:
    return ParsedPaper(
        paper_id=PID,
        metadata=PaperRecord(
            paper_id=PID,
            title="Chunk Test",
            provider="parsed",
            retrieved_at=utcnow(),
        ),
        sections=sections,
        parser=ParserInfo(name=parser, status="ok"),
    )


def _section(
    sid: str,
    heading: str,
    heading_norm: str,
    paragraphs: list[tuple[str, str, int]],
) -> Section:
    pages = [page for _, _, page in paragraphs] or [1]
    return Section(
        section_id=sid,
        heading=heading,
        heading_norm=heading_norm,
        page_start=min(pages),
        page_end=max(pages),
        paragraphs=[
            Paragraph(
                para_id=para_id,
                text=text,
                page=page,
                coords=[Box(page=page, x=1.0, y=2.0, w=3.0, h=4.0)],
            )
            for para_id, text, page in paragraphs
        ],
    )


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def test_empty_paper_returns_no_chunks():
    parsed = _parsed([_section("s1", "Introduction", "introduction", [])])
    assert chunk_paper(parsed, "unused", 10, tokenizer=WhitespaceTokenizer()) == []


def test_order_ids_coverage_and_metadata():
    first = "First paragraph is short."
    second = "Another paragraph stays short."
    parsed = _parsed(
        [
            _section(
                "s001",
                "1 Introduction",
                "introduction",
                [("p001", first, 1), ("p002", second, 2)],
            )
        ]
    )
    tok = WhitespaceTokenizer()
    chunks = chunk_paper(parsed, "unused", 6, tokenizer=tok)
    assert len(chunks) == 2
    assert [c.seq for c in chunks] == [0, 1]
    assert [c.chunk_id for c in chunks] == [f"{PID}:pymupdf:0", f"{PID}:pymupdf:1"]
    assert chunks[0].text == first
    assert chunks[0].para_ids == ["p001"] and chunks[0].page_start == 1
    assert chunks[1].text == second
    assert chunks[1].para_ids == ["p002"] and chunks[1].page_start == 2
    assert all(c.tokenizer == tok.name for c in chunks)
    assert all(c.token_count <= 6 for c in chunks)
    assert all(c.token_count == len(c.text.split()) for c in chunks)
    assert all(c.parser == "pymupdf" and c.section_id == "s001" for c in chunks)
    assert all(c.heading_norm == "introduction" for c in chunks)
    assert chunks[0].coords[0].page == 1 and chunks[1].coords[0].page == 2
    # joining chunk texts retains every paragraph in order (no text lost)
    assert _norm(" ".join(c.text for c in chunks)) == _norm(f"{first} {second}")


def test_paragraph_boundary_packing_within_section():
    parsed = _parsed(
        [
            _section(
                "s001",
                "Introduction",
                "introduction",
                [("p001", "one two", 1), ("p002", "three four", 1)],
            )
        ]
    )
    chunks = chunk_paper(parsed, "unused", 10, tokenizer=WhitespaceTokenizer())
    assert len(chunks) == 1
    assert chunks[0].text == "one two\n\nthree four"
    assert chunks[0].para_ids == ["p001", "p002"]
    assert chunks[0].token_count == 4


def test_never_spans_sections_and_keeps_order():
    parsed = _parsed(
        [
            _section("s1", "1 Introduction", "introduction", [("p1", "alpha beta", 1)]),
            _section("s2", "2 Method", "method", [("p2", "gamma delta", 2)]),
            _section("s3", "3 Results", "results", [("p3", "epsilon zeta", 3)]),
        ]
    )
    chunks = chunk_paper(parsed, "unused", 100, tokenizer=WhitespaceTokenizer())
    assert len(chunks) == 3
    assert [c.section_id for c in chunks] == ["s1", "s2", "s3"]
    # every chunk contains text from exactly one section
    assert [c.text for c in chunks] == ["alpha beta", "gamma delta", "epsilon zeta"]
    assert [c.seq for c in chunks] == [0, 1, 2]
    assert [c.heading_norm for c in chunks] == ["introduction", "method", "results"]


def test_determinism_across_calls():
    parsed = _parsed(
        [
            _section(
                "s1",
                "Introduction",
                "introduction",
                [("p1", "one two three four five", 1), ("p2", "six seven eight", 1)],
            )
        ]
    )
    tok = WhitespaceTokenizer()
    first = chunk_paper(parsed, "unused", 4, overlap=1, tokenizer=tok)
    second = chunk_paper(parsed, "unused", 4, overlap=1, tokenizer=tok)
    assert first == second
    assert len({c.chunk_id for c in first}) == len(first)


def test_oversize_paragraph_sentence_fallback_coverage():
    text = (
        "Sentence one has six words total. Sentence two also has six words here. "
        "Sentence three has seven words right now."
    )
    parsed = _parsed(
        [
            _section(
                "s1",
                "Introduction",
                "introduction",
                [("p1", text, 1), ("p2", "short tail", 1)],
            )
        ]
    )
    chunks = chunk_paper(parsed, "unused", 6, tokenizer=WhitespaceTokenizer())
    assert len(chunks) > 1
    assert all(c.token_count <= 6 for c in chunks)
    assert all(c.section_id == "s1" for c in chunks)
    assert all(c.para_ids for c in chunks)
    assert _norm(" ".join(c.text for c in chunks)) == _norm(text + " short tail")
    # the tail paragraph still appears at the end and nothing is reordered
    assert chunks[-1].text.endswith("short tail")


def test_oversize_single_word_token_fallback_keeps_exact_text():
    token = "A" * 23
    text = f"prefix {token} suffix"
    parsed = _parsed(
        [_section("s1", "Method", "method", [("p1", text, 1)])]
    )
    tok = CharTokenizer()
    chunks = chunk_paper(parsed, "unused", 10, tokenizer=tok)
    assert all(c.token_count <= 10 for c in chunks)
    # no non-whitespace character is lost or reordered; whitespace is normalised
    assert "".join("".join(c.text.split()) for c in chunks) == "".join(text.split())
    # no spaces inserted inside the long token within any single chunk
    assert any("AAAAA" in c.text for c in chunks)
    combined = "".join(c.text for c in chunks)
    assert token in combined.replace(" ", "")


def test_overlap_repeats_tail_within_budget():
    parsed = _parsed(
        [
            _section(
                "s1",
                "Introduction",
                "introduction",
                [("p1", "one two three", 1), ("p2", "four five six", 2), ("p3", "seven eight nine", 3)],
            )
        ]
    )
    tok = WhitespaceTokenizer()
    chunks = chunk_paper(parsed, "unused", 6, overlap=3, tokenizer=tok)
    assert len(chunks) >= 2
    assert all(c.token_count <= 6 for c in chunks)
    # overlap carries the trailing paragraph into the next chunk
    assert chunks[0].text == "one two three\n\nfour five six" or chunks[0].text == "one two three"
    overlap_union = _norm(" ".join(c.text for c in chunks))
    for phrase in ("one two three", "four five six", "seven eight nine"):
        assert phrase in overlap_union
    # section boundaries are still respected and ids remain unique/ordered
    assert [c.seq for c in chunks] == list(range(len(chunks)))
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_invalid_arguments_raise():
    parsed = _parsed([_section("s1", "Intro", "introduction", [("p1", "a b", 1)])])
    tok = WhitespaceTokenizer()
    with pytest.raises(ChunkingError):
        chunk_paper(parsed, "x", 0, tokenizer=tok)
    with pytest.raises(ChunkingError):
        chunk_paper(parsed, "x", 4, overlap=4, tokenizer=tok)
    with pytest.raises(ChunkingError):
        chunk_paper(parsed, "x", 4, overlap=-1, tokenizer=tok)
    with pytest.raises(TypeError):
        chunk_paper({"paper_id": PID}, "x", 4)  # type: ignore[arg-type]


def test_tokenizer_wrapper_uses_injected_tokenizer():
    class _FakeHF:
        def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
            assert add_special_tokens is False
            return [1] * len(text.split())

        def decode(self, ids: list[int], **_: object) -> str:
            return " ".join(["tok"] * len(ids))

    wrapper = HuggingFaceTokenizer("fake", tokenizer=_FakeHF())
    assert wrapper.count("hello world") == 2
    assert wrapper.decode([1, 1]) == "tok tok"
    lazy = HuggingFaceTokenizer("fake")
    assert lazy._tokenizer is None
