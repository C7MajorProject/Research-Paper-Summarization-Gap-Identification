"""M2-044 retrieval sanity evaluation (10 queries from M1 topics).

Writes machine-readable outputs under ``results/M2-044``.  When the live API
returns 429 the run records the errors honestly rather than inventing results.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from csmc07.config import load_settings  # noqa: E402
from csmc07.retrieval.base import ProviderError  # noqa: E402
from csmc07.retrieval.dedup import deduplicate  # noqa: E402
from csmc07.retrieval.semantic_scholar import SemanticScholarProvider  # noqa: E402

QUERIES = [
    "research gap identification in scientific papers",
    "abstractive summarization of scientific papers",
    "limitations and future work extraction from papers",
    "retrieval augmented generation for scientific literature",
    "multi-document summarization",
    "transformer language models for text summarization",
    "evaluation benchmarks for scientific summarization",
    "citation-aware scientific summarization",
    "dataset construction for paper summarization",
    "automatic related work generation",
]


def main() -> None:
    out_dir = ROOT / "results" / "M2-044"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "queries.json").write_text(
        json.dumps({"queries": QUERIES, "source": "M1 topics/corpus tags"}, indent=2),
        encoding="utf-8",
    )

    settings = load_settings().model_copy(
        update={"semantic_scholar_max_retries": 1}
    )
    provider = SemanticScholarProvider(settings, sleep=lambda _: None, rng=lambda: 0.0)

    rows = []
    ok_queries = 0
    for query in QUERIES:
        row: dict = {
            "query": query,
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "n_results": 0,
            "n_after_dedup": 0,
            "duplicate_rate_before": None,
            "duplicate_rate_after": None,
            "status": "ERROR",
            "error_status_code": None,
            "error": None,
        }
        try:
            records = provider.search(query, limit=10)
            row["n_results"] = len(records)
            deduped, events = deduplicate(records)
            row["n_after_dedup"] = len(deduped)
            if records:
                row["duplicate_rate_before"] = (len(records) - len(deduped)) / len(records)
                row["duplicate_rate_after"] = 0.0
            row["status"] = "OK"
            row["results"] = [
                {
                    "paper_id": r.paper_id,
                    "title": r.title,
                    "year": r.year,
                    "doi": r.doi,
                    "arxiv_id": r.arxiv_id,
                    "s2_paper_id": r.s2_paper_id,
                }
                for r in records
            ]
            row["merge_events"] = len(events)
            ok_queries += 1
        except ProviderError as exc:
            row["error_status_code"] = exc.status_code
            row["error"] = str(exc)
        rows.append(row)

    summary = {
        "n_queries": len(QUERIES),
        "n_queries_ok": ok_queries,
        "n_queries_failed": len(QUERIES) - ok_queries,
        "total_results": sum(r["n_results"] for r in rows),
        "api_key_present": bool(settings.s2_api_key),
        "live_api_available": ok_queries > 0,
        "results": rows,
    }
    (out_dir / "search_results.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    # Manual relevance sheet (human fills `relevance`; blank until then).
    with (out_dir / "manual_relevance_template.csv").open(
        "w", encoding="utf-8", newline=""
    ) as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["query", "rank", "paper_id", "title", "year", "relevance_0_or_1", "reviewer", "notes"]
        )
        for row in rows[:5]:
            results = row.get("results") or []
            for rank in range(1, 11):
                item = results[rank - 1] if rank - 1 < len(results) else {}
                writer.writerow(
                    [
                        row["query"],
                        rank,
                        item.get("paper_id", ""),
                        item.get("title", ""),
                        item.get("year", ""),
                        "",
                        "",
                        "",
                    ]
                )

    report = f"""# M2-044 Retrieval evaluation (sanity)

Generated: {datetime.now(timezone.utc).isoformat()}.

## Live run

- Queries executed: {len(QUERIES)} (see `queries.json`).
- Queries returning HTTP 200: {ok_queries}/{len(QUERIES)}.
- Total results: {sum(r['n_results'] for r in rows)}.
- API key present in environment: {bool(settings.s2_api_key)}.
- Duplicate rate before/after dedup: not measurable while live search returns 429.
- Dedup unit evaluation (50 pairs, offline): see `results/M2-042/dedup_eval.json`
  (precision 1.0, recall 1.0, no Part I/II false merges on the constructed set).

## Manual P@10 sheet

`manual_relevance_template.csv` contains the first 5 queries with 10 rank rows
each. The `relevance_0_or_1`, `reviewer`, and `notes` columns are intentionally
blank; no human relevance judgment has been collected yet.

## Limitations

- Live Semantic Scholar `/paper/search` returned HTTP 429 without an API key on
  2026-12-21. Results are therefore not claimed as a live retrieval evaluation.
- Manual P@10 requires a human reviewer and is not filled.
- Dedup precision/recall comes from the synthetic 50-pair set defined in
  `src/csmc07/retrieval/dedup_eval.py`; it is not a sample of live search results.
"""
    (out_dir / "eval_report.md").write_text(report, encoding="utf-8")
    (out_dir / "numbers.json").write_text(
        json.dumps(
            {
                "n_queries": len(QUERIES),
                "n_queries_ok": ok_queries,
                "n_queries_failed": len(QUERIES) - ok_queries,
                "total_results": sum(r["n_results"] for r in rows),
                "api_key_present": bool(settings.s2_api_key),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"ok": ok_queries, "total_results": sum(r["n_results"] for r in rows)}))


if __name__ == "__main__":
    main()
