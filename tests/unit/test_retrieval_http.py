"""Tests for the shared retrieval HTTP client (M2-040)."""
from __future__ import annotations

import json

import httpx
import pytest
import respx

from csmc07.retrieval.base import ProviderError
from csmc07.retrieval.http import JsonDiskCache, fetch_json

BASE = "https://api.example.test/graph/v1"


@respx.mock
def test_fetch_json_returns_payload():
    respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"data": [{"paperId": "1"}]})
    )
    client = httpx.Client(base_url=BASE)
    payload = fetch_json(client, f"{BASE}/paper/search", params={"query": "x"}, provider="t")
    assert payload["data"][0]["paperId"] == "1"


@respx.mock
def test_disk_cache_avoids_second_request(tmp_path):
    cache = JsonDiskCache(tmp_path, ttl_days=7)
    route = respx.get(f"{BASE}/paper/search").mock(
        return_value=httpx.Response(200, json={"data": [1]})
    )
    client = httpx.Client(base_url=BASE)
    first = fetch_json(client, f"{BASE}/paper/search", params={"query": "x"}, cache=cache)
    second = fetch_json(client, f"{BASE}/paper/search", params={"query": "x"}, cache=cache)
    assert first == second
    assert route.call_count == 1


def test_cache_key_is_param_order_independent(tmp_path):
    a = JsonDiskCache.key_for("u", {"a": 1, "b": 2})
    b = JsonDiskCache.key_for("u", {"b": 2, "a": 1})
    assert a == b
    assert JsonDiskCache.key_for("u", {"a": 1}) != a


@respx.mock
def test_429_honours_retry_after_then_succeeds():
    route = respx.get(f"{BASE}/paper").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "2.5"}, json={"error": "slow"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    slept: list[float] = []
    client = httpx.Client(base_url=BASE)
    payload = fetch_json(
        client, f"{BASE}/paper", max_retries=3, sleep=slept.append, provider="t"
    )
    assert payload == {"ok": True}
    assert route.call_count == 2
    assert slept == [2.5]


@respx.mock
def test_500_then_success_uses_backoff():
    respx.get(f"{BASE}/paper").mock(
        side_effect=[
            httpx.Response(500, json={"error": "boom"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    slept: list[float] = []
    client = httpx.Client(base_url=BASE)
    payload = fetch_json(
        client,
        f"{BASE}/paper",
        max_retries=3,
        sleep=slept.append,
        rng=lambda: 0.0,
        provider="t",
    )
    assert payload == {"ok": True}
    assert slept == [0.25]  # 0.5 * 2^0 * (0.5 + 0.0)


@respx.mock
def test_exhausted_retries_raise_provider_error():
    route = respx.get(f"{BASE}/paper").mock(
        return_value=httpx.Response(503, json={"error": "down"})
    )
    slept: list[float] = []
    client = httpx.Client(base_url=BASE)
    with pytest.raises(ProviderError) as excinfo:
        fetch_json(
            client,
            f"{BASE}/paper",
            max_retries=2,
            sleep=slept.append,
            rng=lambda: 0.0,
            provider="t",
        )
    assert excinfo.value.status_code == 503
    assert excinfo.value.provider == "t"
    assert route.call_count == 3
    assert len(slept) == 2


@respx.mock
def test_non_retryable_400_raises_immediately():
    route = respx.get(f"{BASE}/paper").mock(return_value=httpx.Response(400, json={}))
    client = httpx.Client(base_url=BASE)
    with pytest.raises(ProviderError) as excinfo:
        fetch_json(client, f"{BASE}/paper", max_retries=3, sleep=lambda _: None)
    assert excinfo.value.status_code == 400
    assert route.call_count == 1


@respx.mock
def test_malformed_json_raises_provider_error():
    respx.get(f"{BASE}/paper").mock(
        return_value=httpx.Response(200, content=b"{not json")
    )
    client = httpx.Client(base_url=BASE)
    with pytest.raises(ProviderError):
        fetch_json(client, f"{BASE}/paper", max_retries=0, sleep=lambda _: None)


@respx.mock
def test_transport_error_retries_then_succeeds():
    route = respx.get(f"{BASE}/paper").mock(
        side_effect=[
            httpx.ConnectError("refused"),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    slept: list[float] = []
    client = httpx.Client(base_url=BASE)
    payload = fetch_json(
        client, f"{BASE}/paper", max_retries=2, sleep=slept.append, rng=lambda: 0.0
    )
    assert payload == {"ok": True}
    assert route.call_count == 2
    assert len(slept) == 1
