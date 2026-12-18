"""Parser base exceptions and shared helpers."""
from __future__ import annotations


class ParserError(RuntimeError):
    """Base parser failure."""


class NoTextLayerError(ParserError):
    """PDF has no extractable text layer (scanned image-only PDF)."""


class GrobidUnavailable(ParserError):
    """GROBID service unreachable / timed out / returned a non-retryable failure."""


class TeiParseError(ParserError):
    """Malformed or unusable GROBID TEI XML."""
