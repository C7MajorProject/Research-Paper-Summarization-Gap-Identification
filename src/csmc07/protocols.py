"""Boundary protocols (INTEGRATION_STRATEGY §1). Modules cross boundaries via these."""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from csmc07.schemas import PaperRecord, ParsedPaper, Summary


@runtime_checkable
class PdfParser(Protocol):
    name: str

    def parse(self, pdf_path: str, paper_id: str) -> ParsedPaper: ...


@runtime_checkable
class PaperSearchProvider(Protocol):
    name: str

    def search(self, query: str, limit: int = 20, **filters: Any) -> list[PaperRecord]: ...


@runtime_checkable
class Summarizer(Protocol):
    name: str

    def summarize(self, paper: ParsedPaper) -> Summary: ...
