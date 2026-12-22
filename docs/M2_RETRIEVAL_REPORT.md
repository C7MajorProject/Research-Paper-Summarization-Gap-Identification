# M2 Retrieval Report (M2-040 .. M2-046)

Generated: 2026-12-21 (UTC). Every number below comes from an output file in
`results/`; no live number is estimated. No API keys are stored in source,
logs, or reports.

## Summary

| Task | Implementation | Evidence | Status |
| --- | --- | --- | --- |
| M2-040 Semantic Scholar client | `src/csmc07/retrieval/http.py`, `semantic_scholar.py` | `results/M2-040/api_notes.md`, `live_smoke.json`; `tests/unit/test_retrieval_http.py`, `test_retrieval_semantic_scholar.py` | IMPLEMENTED / live search blocked (HTTP 429, no key) |
| M2-041 Metadata normaliser | `src/csmc07/retrieval/normalize.py` | `tests/unit/test_retrieval_normalize.py` | IMPLEMENTED, tested |
| M2-042 Deduplicator | `src/csmc07/retrieval/dedup.py`, `dedup_eval.py`, `scripts/run_dedup_eval.py` | `results/M2-042/dedup_eval.json` | IMPLEMENTED, tested (P=1.0, R=1.0 on 50-pair set) |
| M2-043 OA PDF fetcher + licence guard | `src/csmc07/retrieval/pdf_fetch.py`, `scripts/run_pdf_fetch_stats.py` | `results/M2-043/fetch_stats.json` | IMPLEMENTED; 10/10 corpus attempts succeeded |
| M2-044 Retrieval evaluation | `scripts/run_retrieval_eval.py` | `results/M2-044/*` | PARTIAL: live search 429; manual sheet blank |
| M2-045 S2 references/citations | `src/csmc07/retrieval/semantic_scholar_graph.py`, `scripts/run_links_report.py` | `results/M2-045/live_smoke.json`, `links_fetch_report.json`; `tests/fixtures/s2/references_attention.json` | IMPLEMENTED; live refs OK, some citations 429 |
| M2-046 Related-paper links | `src/csmc07/retrieval/links.py`, `scripts/run_links_report.py` | `results/M2-046/links_report.md`, `paper_links.json` | IMPLEMENTED; 333/435 parsed refs matched on 9 OK papers |

## M2-040 client

- Endpoints and field list documented in `results/M2-040/api_notes.md`.
- Retry/backoff, `Retry-After`, 30 s timeout, 5 retries, disk cache TTL 7 days
  and optional `x-api-key` from `SEMANTIC_SCHOLAR_API_KEY` are implemented in
  `retrieval/http.py` and exercised with `respx` fixtures (normal, missing
  fields, 429 + `Retry-After`, 500 then success, malformed JSON, empty results,
  pagination, partial page failure).
- Live smoke on 2026-12-21: all three search queries returned HTTP 429 with no
  API key present. The blocker is preserved in `results/M2-040/live_smoke.json`.

## M2-041 normaliser

- `normalize_doi` (URL/`doi:` prefixes, lowercase, trailing punctuation),
  `normalize_arxiv_id` (`arXiv:`, URLs, version suffixes, old-style ids),
  `normalize_title` (NFKD/lowercase/punctuation), `normalize_authors`,
  `canonical_key` (DOI -> arXiv -> S2 -> title/year/first-author),
  `to_paper_record` (missing fields tolerated, deterministic `paper_id`).
- Covered by 18 parametrised/unit tests in `test_retrieval_normalize.py`.

## M2-042 dedup

- Union-find over shared DOI/arXiv/S2 ids plus weak merge (`|year diff| <= 1`,
  title token-set ratio >= 95, matching first-author surname or missing
  authors). Explicit `Part I`/`Part II` variants never merge.
- 50-pair evaluation (`results/M2-042/dedup_eval.json`): 25 duplicates and 25
  near-misses; TP=25, FP=0, FN=0, TN=25; precision=1.0, recall=1.0;
  Part I/II false merges=0. These metrics are computed by the script, not
  hard-coded in assertions.

## M2-043 PDF fetch

- Candidate order: `record.pdf_url`, then `https://arxiv.org/pdf/{arxiv_id}`.
- Polite 3 s spacing for arXiv requests, contact User-Agent, Content-Type and
  `%PDF-` magic-byte checks, streaming size limit, licence guard.
- Licence guard allows only explicit known licences from the M1-002 paper
  registry or an M1 corpus-manifest row with `licence_status=OK` and a known
  `licence_found`; everything else returns `LICENCE_BLOCKED`.
- Corpus attempt (`results/M2-043/fetch_stats.json`): 10 attempted, 10 ok,
  0 failed (success rate 1.0). Fetched PDFs live under gitignored `data/`.

## M2-044 evaluation

- 10 queries derived from M1 topics/corpus tags (`results/M2-044/queries.json`).
- Live run: 0/10 queries returned HTTP 200 (Semantic Scholar `/paper/search`
  returned 429); total results = 0. Therefore duplicate rate before/after on
  live search is not measurable and is recorded as `null`, not invented.
- `manual_relevance_template.csv` has 5 queries x 10 rank rows; relevance,
  reviewer, and notes columns are blank (human task).
- Dedup sanity comes from M2-042's 50-pair output.

## M2-045 / M2-046 live report

Method: 10 parser-test-set papers from `m1/data/corpus_manifest.csv`; parsed
with the current PyMuPDF fallback parser; references/citations fetched live
from the S2 Graph API (`semantic_scholar_max_retries=0`); resolution supplied
from manifest arXiv ids because `/paper/ARXIV:{id}` returned HTTP 429 while
`/references` returned HTTP 200. Full details: `results/M2-046/links_report.md`.

- Papers processed: 10; `PaperLinks.status=OK`: 9; `ERROR`: 1 (HTTP 429 on the
  `/citations` call for `C07-2601.07939`).
- S2 references retrieved: 427; S2 citations: 16.
- Parsed references cross-checked (on OK papers): 435; matched: 333
  (76.6%).
- Matching policy: DOI exact (field or raw text) else title fuzzy >= 90 with
  year +/-1; when PyMuPDF references have no structured title, a raw-text
  fallback accepts a sufficiently specific S2 title whose tokens appear in the
  raw reference string.
- Each processed paper yields a `PaperLinks` object (`results/M2-046/paper_links.json`).
- Not done: persistence to a `paper_links` SQLite table (depends on M2-050
  storage, outside this retrieval batch).

## Limitations / blockers

- No `SEMANTIC_SCHOLAR_API_KEY` is present in the environment; unauthenticated
  `/paper/search`, `/paper/ARXIV:{id}` and some `/citations` calls returned
  HTTP 429 on 2026-12-21.
- `semanticscholar` Python package is not installed; the client wraps the REST
  API directly with `httpx` behind our interface as allowed by M2-045.
- M2-044's live retrieval metrics and manual P@10 remain blocked on the API
  key/human reviewer.
- Evidence for M2-046 used PyMuPDF fallback output; GROBID TEI references
  should raise structured-title match coverage once Batch B service access is
  restored.

## Reproduction

```
python scripts/run_dedup_eval.py
python scripts/run_pdf_fetch_stats.py
python scripts/run_retrieval_eval.py
python scripts/run_links_report.py
python -m pytest tests/unit/test_retrieval_*.py -q
```
