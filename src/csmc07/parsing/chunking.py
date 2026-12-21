"""Deterministic, provenance-preserving chunking (M2-047).

The chunker packs whole paragraphs inside one section, never across section
boundaries.  Paragraphs larger than ``max_tokens`` fall back to sentence units
and, if a single sentence is still too long, to tokenizer-sized pieces.  Every
returned :class:`~csmc07.schemas.Chunk` records paragraph ids, pages and boxes
from its source paragraphs so later retrieval/evidence links remain traceable.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Protocol

from csmc07.schemas import Box, Chunk, Paragraph, ParsedPaper

logger = logging.getLogger(__name__)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_TOKENIZER_CACHE: dict[str, Tokenizer] = {}


class Tokenizer(Protocol):
    """Minimal tokenizer interface required by the chunker."""

    name: str

    def encode(self, text: str) -> list[int]: ...

    def decode(self, ids: list[int]) -> str: ...


class ChunkingError(ValueError):
    """Raised for invalid chunking arguments or an unusable tokenizer."""


class HuggingFaceTokenizer:
    """Lazy wrapper around ``transformers.AutoTokenizer`` (no network if cached)."""

    def __init__(self, name: str, tokenizer=None) -> None:
        self.name = name
        self._tokenizer = tokenizer

    def _load(self):
        if self._tokenizer is not None:
            return self._tokenizer
        try:
            from transformers import AutoTokenizer
        except Exception as exc:  # pragma: no cover - dependency missing
            raise ChunkingError(
                "transformers is required for HuggingFace tokenizers; install it or pass a tokenizer"
            ) from exc
        try:
            # Prefer the local cache so repeatable offline runs do not touch the network.
            self._tokenizer = AutoTokenizer.from_pretrained(self.name, local_files_only=True)
        except Exception:
            logger.info("tokenizer %s not in local cache; attempting download", self.name)
            try:
                self._tokenizer = AutoTokenizer.from_pretrained(self.name)
            except Exception as exc:
                raise ChunkingError(f"cannot load tokenizer {self.name!r}: {exc}") from exc
        return self._tokenizer

    def encode(self, text: str) -> list[int]:
        return list(self._load().encode(text, add_special_tokens=False))

    def decode(self, ids: list[int]) -> str:
        return str(self._load().decode(ids, skip_special_tokens=True, clean_up_tokenization_spaces=False))

    def count(self, text: str) -> int:
        return len(self.encode(text))


def get_tokenizer(name: str) -> Tokenizer:
    """Return a cached tokenizer wrapper for ``name``."""
    if name not in _TOKENIZER_CACHE:
        _TOKENIZER_CACHE[name] = HuggingFaceTokenizer(name)
    return _TOKENIZER_CACHE[name]


def reset_tokenizers() -> None:
    """Clear the tokenizer singleton cache (tests/reloads)."""
    _TOKENIZER_CACHE.clear()


@dataclass(frozen=True)
class _Unit:
    text: str
    para_id: str
    page: int | None
    coords: tuple[Box, ...]
    sep_before: str


def _count(tokenizer: Tokenizer, text: str) -> int:
    if not text:
        return 0
    # HuggingFace/fake tokenizers expose encode(); a lightweight count() is
    # accepted too so test doubles remain simple.
    counter = getattr(tokenizer, "count", None)
    if callable(counter):
        return int(counter(text))
    return len(tokenizer.encode(text))


def _build_text(units: list[_Unit]) -> str:
    if not units:
        return ""
    parts = [units[0].text]
    for unit in units[1:]:
        sep = unit.sep_before
        if sep and not parts[-1].endswith(sep):
            parts.append(sep)
        parts.append(unit.text)
    return "".join(parts)


def _split_sentences(text: str) -> list[str]:
    stripped = text.strip()
    if not stripped:
        return []
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(stripped) if p.strip()]
    return parts or [stripped]


def _split_by_tokens(text: str, tokenizer: Tokenizer, max_tokens: int) -> list[str]:
    """Split ``text`` into exact contiguous pieces each within ``max_tokens``.

    Character slicing (rather than tokenizer decode) guarantees that joining the
    returned pieces reproduces the original text exactly, avoiding whitespace or
    normalisation losses for long identifiers/URLs.
    """
    if not text:
        return []
    if _count(tokenizer, text) <= max_tokens:
        return [text]
    pieces: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        best = start + 1  # always make progress even for pathological inputs
        lo, hi = start + 1, length
        while lo <= hi:
            mid = (lo + hi) // 2
            if _count(tokenizer, text[start:mid]) <= max_tokens:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        pieces.append(text[start:best])
        start = best
    return pieces


def _split_words(text: str, tokenizer: Tokenizer, max_tokens: int) -> list[tuple[str, str]]:
    """Split an oversize sentence into ``(piece, separator_before)`` pairs."""
    words = text.split()
    if not words:
        return []
    pieces: list[tuple[str, str]] = []
    current = ""
    for word in words:
        if _count(tokenizer, word) > max_tokens:
            if current:
                pieces.append((current, " "))
                current = ""
            char_pieces = _split_by_tokens(word, tokenizer, max_tokens)
            if char_pieces:
                pieces.append((char_pieces[0], " "))
                pieces.extend((piece, "") for piece in char_pieces[1:])
            continue
        candidate = word if not current else f"{current} {word}"
        if not current or _count(tokenizer, candidate) <= max_tokens:
            current = candidate
        else:
            pieces.append((current, " "))
            current = word
    if current:
        pieces.append((current, " "))
    return pieces


def _paragraph_units(paragraph: Paragraph, tokenizer: Tokenizer, max_tokens: int) -> list[_Unit]:
    text = paragraph.text.strip()
    if not text:
        return []
    coords = tuple(paragraph.coords)
    if _count(tokenizer, text) <= max_tokens:
        return [_Unit(text, paragraph.para_id, paragraph.page, coords, "\n\n")]

    units: list[_Unit] = []
    first = True
    for sentence in _split_sentences(text):
        if _count(tokenizer, sentence) <= max_tokens:
            pieces: list[tuple[str, str]] = [(sentence, " ")]
        else:
            pieces = _split_words(sentence, tokenizer, max_tokens)
        for piece, sep in pieces:
            if first:
                units.append(_Unit(piece, paragraph.para_id, paragraph.page, coords, "\n\n"))
                first = False
            else:
                units.append(_Unit(piece, paragraph.para_id, paragraph.page, coords, sep))
    return units


def _overlap_tail(
    units: list[_Unit], tokenizer: Tokenizer, overlap: int, next_unit: _Unit, max_tokens: int
) -> list[_Unit]:
    if overlap <= 0:
        return []
    tail: list[_Unit] = []
    for previous in reversed(units):
        candidate = [previous, *tail]
        if _count(tokenizer, _build_text(candidate)) > overlap:
            break
        tail = candidate
    # The carried text plus the next unit must still fit in a chunk.
    while tail and _count(tokenizer, _build_text([*tail, next_unit])) > max_tokens:
        tail = tail[1:]
    return tail


def _pack_units(
    units: list[_Unit], tokenizer: Tokenizer, max_tokens: int, overlap: int
) -> list[list[_Unit]]:
    groups: list[list[_Unit]] = []
    current: list[_Unit] = []
    for unit in units:
        if current and _count(tokenizer, _build_text([*current, unit])) > max_tokens:
            groups.append(current)
            current = _overlap_tail(current, tokenizer, overlap, unit, max_tokens)
        if not current and _count(tokenizer, unit.text) > max_tokens:
            # Defensive: _paragraph_units normally guarantees this cannot happen.
            raise ChunkingError(
                f"unit for paragraph {unit.para_id} still exceeds max_tokens={max_tokens}"
            )
        current.append(unit)
    if current:
        groups.append(current)
    return groups


def _unique_boxes(units: list[_Unit]) -> list[Box]:
    seen: set[tuple[int, float, float, float, float]] = set()
    output: list[Box] = []
    for unit in units:
        for box in unit.coords:
            key = (box.page, box.x, box.y, box.w, box.h)
            if key not in seen:
                seen.add(key)
                output.append(box)
    return output


def chunk_paper(
    parsed: ParsedPaper,
    tokenizer_name: str,
    max_tokens: int,
    overlap: int = 0,
    *,
    tokenizer: Tokenizer | None = None,
) -> list[Chunk]:
    """Return deterministic, section-bounded chunks for ``parsed``.

    ``max_tokens`` is validated against the real tokenizer; ``overlap`` is a
    token budget for repeated trailing units (0 disables overlap).  A chunk
    never spans two sections and stable ids are ``f"{paper_id}:{parser}:{seq}"``.
    """
    if not isinstance(parsed, ParsedPaper):
        raise TypeError("chunk_paper expects a ParsedPaper")
    if not isinstance(max_tokens, int) or max_tokens <= 0:
        raise ChunkingError("max_tokens must be a positive integer")
    if not isinstance(overlap, int) or overlap < 0 or overlap >= max_tokens:
        raise ChunkingError("overlap must satisfy 0 <= overlap < max_tokens")
    tok = tokenizer or get_tokenizer(tokenizer_name)
    tokenizer_label = getattr(tok, "name", None) or tokenizer_name
    parser_name = parsed.parser.name or "unknown"

    chunks: list[Chunk] = []
    seq = 0
    for section in parsed.sections:
        units: list[_Unit] = []
        for paragraph in section.paragraphs:
            units.extend(_paragraph_units(paragraph, tok, max_tokens))
        if not units:
            continue
        for group in _pack_units(units, tok, max_tokens, overlap):
            text = _build_text(group).strip()
            if not text:
                continue
            pages = [u.page for u in group if u.page is not None]
            page_start = min(pages) if pages else section.page_start
            page_end = max(pages) if pages else section.page_end
            para_ids = list(dict.fromkeys(u.para_id for u in group))
            chunk = Chunk(
                chunk_id=f"{parsed.paper_id}:{parser_name}:{seq}",
                paper_id=parsed.paper_id,
                parser=parser_name,
                section_id=section.section_id,
                heading_norm=section.heading_norm,
                page_start=page_start,
                page_end=page_end,
                seq=seq,
                text=text,
                token_count=_count(tok, text),
                tokenizer=tokenizer_label,
                para_ids=para_ids,
                coords=_unique_boxes(group),
            )
            chunks.append(chunk)
            seq += 1
    return chunks


__all__ = [
    "ChunkingError",
    "HuggingFaceTokenizer",
    "Tokenizer",
    "chunk_paper",
    "get_tokenizer",
    "reset_tokenizers",
]
