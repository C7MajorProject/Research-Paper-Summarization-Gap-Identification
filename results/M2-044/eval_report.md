# M2-044 Retrieval evaluation (sanity)

Generated: 2026-12-21T03:13:38.407011+00:00.

## Live run

- Queries executed: 10 (see `queries.json`).
- Queries returning HTTP 200: 0/10.
- Total results: 0.
- API key present in environment: False.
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
