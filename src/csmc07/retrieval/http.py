"""Shared JSON HTTP client with retry/backoff and an on-disk cache (M2-040).

The client is deliberately transport-thin: callers pass an ``httpx.Client`` so
tests can substitute ``respx`` routes.  Retries cover 429/5xx and transport
errors, honour ``Retry-After`` (seconds or HTTP date), and use exponential
backoff with jitter.  Successful payloads are cached by a hash of the URL and
sorted query parameters with a configurable TTL.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Mapping

import httpx

from csmc07.retrieval.base import ProviderError

logger = logging.getLogger(__name__)

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


class JsonDiskCache:
    """Small JSON file cache keyed by a hash of ``(url, params)``."""

    def __init__(self, directory: str | Path, ttl_days: int = 7) -> None:
        self.directory = Path(directory)
        self.ttl_seconds = max(0, int(ttl_days)) * 86_400

    @staticmethod
    def key_for(url: str, params: Mapping[str, Any] | None = None) -> str:
        canonical = json.dumps(
            {"url": url, "params": dict(sorted((params or {}).items()))},
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _path(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        stored_at = raw.get("stored_at")
        payload = raw.get("payload")
        if not isinstance(stored_at, (int, float)) or not isinstance(payload, dict):
            return None
        if self.ttl_seconds and time.time() - stored_at > self.ttl_seconds:
            return None
        return payload

    def set(self, key: str, payload: dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self._path(key)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{key}.", suffix=".tmp", dir=str(self.directory))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"stored_at": time.time(), "payload": payload}, fh, ensure_ascii=False)
            os.replace(tmp_name, path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


def fetch_json(
    client: httpx.Client,
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    timeout: float = 30.0,
    max_retries: int = 5,
    cache: JsonDiskCache | None = None,
    provider: str | None = None,
    sleep: Callable[[float], None] = time.sleep,
    rng: Callable[[], float] = random.random,
) -> dict[str, Any]:
    """GET ``url`` and return decoded JSON, retrying transient failures.

    Raises :class:`ProviderError` after the retry budget is exhausted or for a
    non-retryable status / malformed JSON.
    """
    cache_key = None
    if cache is not None:
        cache_key = cache.key_for(url, params)
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    last_error: ProviderError | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.get(url, params=params, headers=headers, timeout=timeout)
        except httpx.TransportError as exc:
            last_error = ProviderError(
                f"transport error: {exc}", provider=provider, url=url
            )
        else:
            if response.status_code == 200:
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise ProviderError(
                        f"malformed JSON from {url}: {exc}",
                        provider=provider,
                        status_code=response.status_code,
                        url=url,
                    ) from exc
                if not isinstance(payload, dict):
                    raise ProviderError(
                        "provider returned a non-object JSON payload",
                        provider=provider,
                        status_code=response.status_code,
                        url=url,
                    )
                if cache is not None and cache_key is not None:
                    cache.set(cache_key, payload)
                return payload

            if response.status_code not in RETRY_STATUSES:
                raise ProviderError(
                    f"HTTP {response.status_code} from {url}",
                    provider=provider,
                    status_code=response.status_code,
                    url=url,
                )

            last_error = ProviderError(
                f"HTTP {response.status_code} from {url}",
                provider=provider,
                status_code=response.status_code,
                url=url,
            )
            retry_after = _retry_after_seconds(response.headers.get("Retry-After"))
            if retry_after is not None:
                last_error.retry_after = retry_after  # type: ignore[attr-defined]

        if attempt >= max_retries:
            break
        delay = getattr(last_error, "retry_after", None)
        if delay is None:
            delay = min(60.0, 0.5 * (2**attempt)) * (0.5 + rng())
        logger.info(
            "retrying %s attempt=%d delay=%.2fs error=%s", url, attempt + 1, delay, last_error
        )
        sleep(delay)

    assert last_error is not None
    raise last_error


def make_client(
    base_url: str,
    *,
    api_key: str | None = None,
    contact_email: str | None = None,
    headers: Mapping[str, str] | None = None,
) -> httpx.Client:
    """Build a client with the headers required by Semantic Scholar."""
    merged: dict[str, str] = {
        "Accept": "application/json",
        "User-Agent": f"csm-c07/0.1 ({contact_email or 'no-contact'})",
    }
    if api_key:
        merged["x-api-key"] = api_key
    if headers:
        merged.update(headers)
    return httpx.Client(base_url=base_url, headers=merged)


__all__ = ["JsonDiskCache", "fetch_json", "make_client", "RETRY_STATUSES"]
