"""Collect M1-009 recent-paper candidate metadata from arXiv (point-in-time).

Queries six targeted topic searches over the post-cutoff window, refreshes the
legacy M1.4 recent-candidate CSV metadata via arXiv's ``id_list`` endpoint, and
collapses duplicate base IDs / revised versions to the latest version.

Output: ``results/M1-009/arxiv_candidates.json`` (metadata snapshot including
abstracts for reproducible screening; no PDFs are downloaded here).

Requests are spaced by ``--sleep`` seconds (default 3 s, arXiv guidance) across
all arXiv endpoints.  Candidate metadata is not assumed licensed: per-paper
licence verification happens later in ``build_recent_test_set.py``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from csmc07.data.recent import (
    REPO_ROOT,
    dedupe_candidate_records,
    format_utc_z,
    normalize_arxiv_id,
    parse_utc_timestamp,
)

ARXIV_API = "https://export.arxiv.org/api/query"
USER_AGENT = "csmc07-m1-009-collect/1.0 (mailto:csm-c07@example.edu)"
DEFAULT_OUT = REPO_ROOT / "results" / "M1-009" / "arxiv_candidates.json"
DEFAULT_LEGACY = (
    REPO_ROOT / "Gnana Prasuna" / "reference" / "m1_4_recent_paper_candidates.csv"
)
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"
OPENSEARCH = "{http://a9.com/-/spec/opensearch/1.1/}"
LEGACY_SOURCE_NAME = "legacy_m1_4_recent_candidates_csv"


def build_topic_queries(start_yyyymmddhhmm: str, end_yyyymmddhhmm: str) -> dict[str, str]:
    """Return the six targeted arXiv search queries for the date window."""
    date_filter = f"submittedDate:[{start_yyyymmddhhmm} TO {end_yyyymmddhhmm}]"
    cats = "(cat:cs.CL OR cat:cs.LG OR cat:cs.AI OR cat:cs.IR)"
    return {
        "summarization": (
            f"{date_filter} AND {cats} AND (abs:summarization OR abs:summarisation OR "
            "abs:summarize OR abs:summarise OR abs:summary OR abs:abstractive OR abs:extractive)"
        ),
        "scientific_literature": (
            f'{date_filter} AND {cats} AND (abs:"scientific literature" OR abs:"research paper" OR '
            'abs:"research papers" OR abs:"scientific paper" OR abs:"scientific papers" OR '
            'abs:"academic paper" OR abs:scholarly OR abs:"literature review" OR '
            'abs:"systematic review" OR abs:"peer review" OR abs:"related work" OR '
            'abs:"evidence synthesis")'
        ),
        "limitations_and_gaps": (
            f"{date_filter} AND {cats} AND (abs:limitation OR abs:limitations OR "
            'abs:"research gap" OR abs:"knowledge gap" OR abs:"gap identification" OR '
            'abs:"future work" OR abs:shortcoming OR abs:weakness)'
        ),
        "retrieval_and_multi_document": (
            f'{date_filter} AND {cats} AND (abs:"retrieval-augmented" OR '
            'abs:"retrieval augmented" OR abs:RAG OR abs:"multi-document" OR '
            'abs:"cross-document" OR abs:"multi-paper" OR abs:"document retrieval" OR '
            'abs:"citation-aware" OR abs:"evidence synthesis" OR abs:"information retrieval")'
        ),
        "transformers_and_language_models": (
            f'{date_filter} AND {cats} AND (abs:transformer OR abs:transformers OR '
            'abs:"large language model" OR abs:"large language models" OR abs:LLM OR '
            "abs:LLMs OR abs:T5 OR abs:BART OR abs:PEGASUS OR abs:LongT5 OR abs:LED)"
        ),
        "evaluation_and_benchmarking": (
            f"{date_filter} AND {cats} AND (abs:evaluation OR abs:benchmark OR "
            "abs:benchmarking OR abs:metric OR abs:metrics) AND (abs:summarization OR "
            'abs:summarisation OR abs:"scientific literature" OR abs:"research paper" OR '
            'abs:"research papers" OR abs:"scientific paper" OR abs:"literature review" OR '
            'abs:"systematic review" OR abs:"evidence synthesis" OR abs:"related work" OR '
            'abs:"multi-document" OR abs:"retrieval-augmented" OR abs:"retrieval augmented")'
        ),
    }


class PoliteFetcher:
    """Fetch URLs with retries and global minimum spacing between requests."""

    def __init__(self, sleep_s: float, timeout: int = 120, retries: int = 3) -> None:
        self.sleep_s = max(float(sleep_s), 0.0)
        self.timeout = timeout
        self.retries = retries
        self._last_monotonic: float | None = None

    def get(self, url: str) -> tuple[bytes | None, str | None, int | None]:
        last_error: str | None = None
        last_status: int | None = None
        for attempt in range(self.retries):
            if self._last_monotonic is not None:
                remaining = self.sleep_s - (time.monotonic() - self._last_monotonic)
                if remaining > 0:
                    time.sleep(remaining)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = resp.read()
                    last_status = getattr(resp, "status", 200)
                    self._last_monotonic = time.monotonic()
                    return (data, None, last_status)
            except urllib.error.HTTPError as exc:
                last_error = f"HTTPError {exc.code}: {exc.reason}"
                last_status = exc.code
                self._last_monotonic = time.monotonic()
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                self._last_monotonic = time.monotonic()
            if attempt + 1 < self.retries:
                time.sleep(5 * (attempt + 1))
        return (None, last_error, last_status)


def _clean(value: str | None) -> str:
    return " ".join((value or "").split())


def parse_atom_entries(
    xml_bytes: bytes, *, source_query: str, source_url: str
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    root = ET.fromstring(xml_bytes)
    total_el = root.find(f"{OPENSEARCH}totalResults")
    total_results = int(total_el.text) if total_el is not None and total_el.text else None
    entries_out: list[dict[str, Any]] = []
    for entry in root.findall(f"{ATOM}entry"):
        raw_id = str(entry.findtext(f"{ATOM}id", default="")).strip()
        versioned_id = raw_id.rstrip("/").rsplit("/", 1)[-1]
        base_id = normalize_arxiv_id(raw_id)
        if not base_id or versioned_id == "api/errors":
            continue
        primary_el = entry.find(f"{ARXIV_NS}primary_category")
        categories = [
            el.attrib.get("term", "")
            for el in entry.findall(f"{ATOM}category")
            if el.attrib.get("term")
        ]
        primary_category = (
            primary_el.attrib.get("term", "")
            if primary_el is not None
            else (categories[0] if categories else "")
        )
        authors = [
            _clean(author.findtext(f"{ATOM}name", default=""))
            for author in entry.findall(f"{ATOM}author")
            if _clean(author.findtext(f"{ATOM}name", default=""))
        ]
        published_raw = entry.findtext(f"{ATOM}published", default="")
        updated_raw = entry.findtext(f"{ATOM}updated", default="")
        published = (
            format_utc_z(parse_utc_timestamp(published_raw)) if published_raw else ""
        )
        updated = format_utc_z(parse_utc_timestamp(updated_raw)) if updated_raw else published
        entries_out.append(
            {
                "arxiv_id": base_id,
                "versioned_id": versioned_id,
                "title": _clean(entry.findtext(f"{ATOM}title", default="")),
                "abstract": _clean(entry.findtext(f"{ATOM}summary", default="")),
                "authors": "; ".join(authors),
                "published": published,
                "updated": updated,
                "categories": "; ".join(categories),
                "primary_category": primary_category,
                "doi": _clean(entry.findtext(f"{ARXIV_NS}doi", default="")),
                "journal_ref": _clean(entry.findtext(f"{ARXIV_NS}journal_ref", default="")),
                "comment": _clean(entry.findtext(f"{ARXIV_NS}comment", default="")),
                "paper_url": f"https://arxiv.org/abs/{versioned_id}",
                "pdf_url": f"https://arxiv.org/pdf/{versioned_id}",
                "source_queries": [source_query],
                "metadata_sources": [source_url],
            }
        )
    info = {
        "total_results": total_results,
        "returned_entries": len(entries_out),
    }
    return (entries_out, info)


def _query_url(params: dict[str, str]) -> str:
    return f"{ARXIV_API}?{urllib.parse.urlencode(params)}"


def fetch_topic_queries(
    fetcher: PoliteFetcher,
    queries: dict[str, str],
    *,
    max_results: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    all_entries: list[dict[str, Any]] = []
    query_logs: list[dict[str, Any]] = []
    for name, search_query in queries.items():
        params = {
            "search_query": search_query,
            "start": "0",
            "max_results": str(max_results),
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        url = _query_url(params)
        fetched_utc = datetime.now(timezone.utc).isoformat()
        data, error, status = fetcher.get(url)
        log: dict[str, Any] = {
            "name": name,
            "search_query": search_query,
            "url": url,
            "fetched_utc": fetched_utc,
            "http_status": status,
            "response_bytes": len(data) if data is not None else 0,
            "response_sha256": hashlib.sha256(data).hexdigest() if data is not None else "",
            "error": error,
            "total_results": None,
            "returned_entries": 0,
        }
        if data is None:
            query_logs.append(log)
            print(f"[query {name}] FAILED status={status} error={error}")
            continue
        entries, info = parse_atom_entries(data, source_query=name, source_url=url)
        log.update(info)
        all_entries.extend(entries)
        query_logs.append(log)
        print(
            f"[query {name}] status={status} totalResults={info['total_results']} "
            f"returned={info['returned_entries']} bytes={len(data)}"
        )
    return (all_entries, query_logs)


def _entry_from_legacy(row: dict[str, str], source_url: str) -> dict[str, Any]:
    base_id = normalize_arxiv_id(row.get("paper_id", ""))
    versioned_id = str(row.get("versioned_id", "")).strip() or base_id
    return {
        "arxiv_id": base_id,
        "versioned_id": versioned_id,
        "title": _clean(row.get("title", "")),
        "abstract": _clean(row.get("abstract", "")),
        "authors": _clean(row.get("authors", "")),
        "published": _clean(row.get("published", "")),
        "updated": _clean(row.get("updated", "")) or _clean(row.get("published", "")),
        "categories": _clean(row.get("categories", "")),
        "primary_category": _clean(row.get("primary_category", "")),
        "doi": _clean(row.get("doi", "")),
        "journal_ref": _clean(row.get("journal_ref", "")),
        "comment": _clean(row.get("comment", "")),
        "paper_url": _clean(row.get("paper_url", "")),
        "pdf_url": "",
        "source_queries": [LEGACY_SOURCE_NAME],
        "metadata_sources": [source_url],
    }


def fetch_legacy_candidates(
    fetcher: PoliteFetcher, legacy_path: Path, *, batch_size: int = 100
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    with legacy_path.open(encoding="utf-8-sig", newline="") as fh:
        legacy_rows = list(csv.DictReader(fh))
    by_id: dict[str, dict[str, str]] = {}
    for row in legacy_rows:
        base_id = normalize_arxiv_id(row.get("paper_id", ""))
        if base_id:
            by_id.setdefault(base_id, row)
    ids = sorted(by_id)
    fetched_entries: dict[str, dict[str, Any]] = {}
    request_logs: list[dict[str, Any]] = []
    for start in range(0, len(ids), batch_size):
        batch = ids[start : start + batch_size]
        params = {"id_list": ",".join(batch), "max_results": str(len(batch) + 5)}
        url = _query_url(params)
        data, error, status = fetcher.get(url)
        request_log = {
            "url": url,
            "id_count": len(batch),
            "http_status": status,
            "response_bytes": len(data) if data is not None else 0,
            "response_sha256": hashlib.sha256(data).hexdigest() if data is not None else "",
            "error": error,
        }
        request_logs.append(request_log)
        if data is None:
            print(f"[legacy batch {start}:{start + len(batch)}] FAILED error={error}")
            continue
        entries, _info = parse_atom_entries(
            data, source_query=LEGACY_SOURCE_NAME, source_url=url
        )
        for entry in entries:
            entry["source_queries"] = [LEGACY_SOURCE_NAME]
            fetched_entries[entry["arxiv_id"]] = entry
        print(
            f"[legacy batch {start}:{start + len(batch)}] status={status} "
            f"returned={len(entries)}"
        )

    out: list[dict[str, Any]] = []
    fallback_ids: list[str] = []
    for base_id in ids:
        if base_id in fetched_entries:
            out.append(fetched_entries[base_id])
        else:
            fallback_ids.append(base_id)
            out.append(_entry_from_legacy(by_id[base_id], str(legacy_path)))
    legacy_info = {
        "path": str(legacy_path.relative_to(REPO_ROOT)).replace("\\", "/")
        if legacy_path.is_relative_to(REPO_ROOT)
        else str(legacy_path),
        "sha256": hashlib.sha256(legacy_path.read_bytes()).hexdigest(),
        "row_count": len(legacy_rows),
        "unique_base_ids": len(ids),
        "fresh_api_entries": len(fetched_entries),
        "legacy_snapshot_fallbacks": fallback_ids,
        "requests": request_logs,
    }
    return (out, legacy_info)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--legacy-csv", default=str(DEFAULT_LEGACY))
    parser.add_argument("--start", default="202610300434", help="arXiv submittedDate start YYYYMMDDHHMM")
    parser.add_argument("--end", default="202612192359", help="arXiv submittedDate end YYYYMMDDHHMM")
    parser.add_argument("--max-results", type=int, default=120)
    parser.add_argument("--sleep", type=float, default=3.0)
    parser.add_argument("--skip-legacy", action="store_true")
    args = parser.parse_args()

    fetcher = PoliteFetcher(sleep_s=args.sleep)
    queries = build_topic_queries(args.start, args.end)
    topic_entries, query_logs = fetch_topic_queries(
        fetcher, queries, max_results=args.max_results
    )

    legacy_entries: list[dict[str, Any]] = []
    legacy_info: dict[str, Any] | None = None
    legacy_path = Path(args.legacy_csv)
    if not args.skip_legacy and legacy_path.exists():
        legacy_entries, legacy_info = fetch_legacy_candidates(fetcher, legacy_path)
    elif not args.skip_legacy:
        print(f"legacy CSV not found, skipping: {legacy_path}")

    combined = topic_entries + legacy_entries
    deduped = dedupe_candidate_records(combined)
    failed_queries = [q["name"] for q in query_logs if q.get("error")]
    if failed_queries and not deduped:
        raise SystemExit(f"All candidate queries failed: {failed_queries}")
    dates = [r["published"] for r in deduped if r.get("published")]
    revised = sum(1 for r in deduped if r.get("updated") and r.get("published") and r["updated"] != r["published"])
    collapsed_total = sum(int(r.get("collapsed_version_rows", 0)) for r in deduped)
    payload = {
        "task": "M1-009",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "api_base_url": ARXIV_API,
        "user_agent": USER_AGENT,
        "sleep_s": args.sleep,
        "max_results_per_query": args.max_results,
        "collection_window": {
            "api_start": args.start,
            "api_end": args.end,
            "date_filter": f"submittedDate:[{args.start} TO {args.end}]",
            "categories_filter": "(cat:cs.CL OR cat:cs.LG OR cat:cs.AI OR cat:cs.IR)",
        },
        "queries": query_logs,
        "failed_queries": failed_queries,
        "legacy_candidate_source": legacy_info,
        "topic_entries_returned": len(topic_entries),
        "legacy_entries_returned": len(legacy_entries),
        "combined_rows_before_dedupe": len(combined),
        "unique_candidates": len(deduped),
        "collapsed_version_rows_total": collapsed_total,
        "revised_version_candidates": revised,
        "candidate_published_min": min(dates) if dates else "",
        "candidate_published_max": max(dates) if dates else "",
        "snapshot_caveat": (
            "Point-in-time arXiv API snapshot; used as the pinned candidate metadata source "
            "for screening. Re-running later may return new/revised papers. No PDFs downloaded."
        ),
        "records": deduped,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"wrote {out_path}: unique={len(deduped)} topic_entries={len(topic_entries)} "
        f"legacy_entries={len(legacy_entries)} collapsed={collapsed_total} revised={revised}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
