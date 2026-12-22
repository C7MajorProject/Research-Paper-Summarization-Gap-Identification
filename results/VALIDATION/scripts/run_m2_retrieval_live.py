"""Live Semantic Scholar probes (no secrets logged). Writes results/M2-040 and M2-045."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

import httpx  # noqa: E402

from csmc07.config import load_settings  # noqa: E402


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    settings = load_settings()
    key_present = bool(settings.s2_api_key)
    headers = {"Accept": "application/json"}
    if settings.s2_api_key:
        headers["x-api-key"] = settings.s2_api_key

    s2_040 = ROOT / "results" / "M2-040"
    s2_045 = ROOT / "results" / "M2-045"
    s2_040.mkdir(parents=True, exist_ok=True)
    s2_045.mkdir(parents=True, exist_ok=True)

    base = settings.semantic_scholar_base_url.rstrip("/")
    queries = [
        "research gap identification",
        "abstractive summarization scientific papers",
        "retrieval augmented generation",
    ]
    search_results = []
    with httpx.Client(headers=headers, timeout=30.0) as client:
        for query in queries:
            record = {"query": query, "timestamp_utc": now()}
            try:
                resp = client.get(
                    f"{base}/paper/search",
                    params={
                        "query": query,
                        "limit": 3,
                        "fields": "paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,citationCount,url,publicationDate",
                    },
                )
                record["status_code"] = resp.status_code
                record["body_preview"] = resp.text[:400]
            except httpx.HTTPError as exc:
                record["error"] = type(exc).__name__
            search_results.append(record)
        (s2_040 / "live_smoke.json").write_text(
            json.dumps(
                {
                    "captured_at_utc": now(),
                    "api_key_present": key_present,
                    "base_url": base,
                    "queries": search_results,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        ref_record = {
            "captured_at_utc": now(),
            "api_key_present": key_present,
            "endpoint": "/paper/DOI:10.48550/arXiv.1706.03762/references",
        }
        try:
            resp = client.get(
                f"{base}/paper/DOI:10.48550/arXiv.1706.03762/references",
                params={
                    "limit": 3,
                    "fields": "paperId,title,year,externalIds,authors,venue,abstract,citationCount,openAccessPdf,url,publicationDate",
                },
            )
            ref_record["status_code"] = resp.status_code
            if resp.status_code == 200:
                payload = resp.json()
                ref_record["total_keys"] = sorted(payload.keys())
                ref_record["total"] = payload.get("total")
                ref_record["n_data"] = len(payload.get("data") or [])
                fixture_dir = ROOT / "tests" / "fixtures" / "s2"
                fixture_dir.mkdir(parents=True, exist_ok=True)
                (fixture_dir / "references_attention.json").write_text(
                    json.dumps(payload, indent=2), encoding="utf-8"
                )
                ref_record["saved_fixture"] = "tests/fixtures/s2/references_attention.json"
            else:
                ref_record["body_preview"] = resp.text[:400]
        except httpx.HTTPError as exc:
            ref_record["error"] = type(exc).__name__

        cite_record = {
            "captured_at_utc": now(),
            "endpoint": "/paper/DOI:10.48550/arXiv.1706.03762/citations",
        }
        try:
            resp = client.get(
                f"{base}/paper/DOI:10.48550/arXiv.1706.03762/citations",
                params={
                    "limit": 3,
                    "fields": "paperId,title,year,externalIds,authors,venue,abstract,citationCount,openAccessPdf,url,publicationDate",
                },
            )
            cite_record["status_code"] = resp.status_code
            cite_record["body_preview"] = resp.text[:400]
        except httpx.HTTPError as exc:
            cite_record["error"] = type(exc).__name__

    (s2_045 / "live_smoke.json").write_text(
        json.dumps(
            {
                "captured_at_utc": now(),
                "api_key_present": key_present,
                "references": ref_record,
                "citations": cite_record,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"search": [r.get("status_code") for r in search_results],
                      "refs": ref_record.get("status_code"),
                      "cite": cite_record.get("status_code")}))


if __name__ == "__main__":
    main()
