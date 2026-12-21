"""Retrieval exceptions and small shared types."""
from __future__ import annotations

from dataclasses import dataclass, field


class ProviderError(RuntimeError):
    """A retrieval provider failed after retries (or returned unusable data)."""

    def __init__(
        self,
        message: str,
        *,
        provider: str | None = None,
        status_code: int | None = None,
        url: str | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.url = url

    def as_dict(self) -> dict[str, object]:
        return {
            "error": "PROVIDER_ERROR",
            "message": str(self),
            "provider": self.provider,
            "status_code": self.status_code,
            "url": self.url,
        }


@dataclass
class LinkBatch:
    """A page-limited list of linked papers plus honest truncation metadata."""

    items: list = field(default_factory=list)
    total: int | None = None
    truncated: bool = False
    errors: list[str] = field(default_factory=list)
