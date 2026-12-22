# M2-040 Semantic Scholar Graph API notes

Captured: 2026-12-21 (UTC). Sources read live:

- https://www.semanticscholar.org/product/api (API overview)
- https://api.semanticscholar.org/api-docs/ (Academic Graph API index)
- Observed responses from `results/M2-040/live_smoke.json` and `results/M2-045/live_smoke.json`.

No API key is stored in source, logs, or reports. The client reads
`SEMANTIC_SCHOLAR_API_KEY` from the environment through `csmc07.config`.

## Endpoints used

Base URL (from `config/settings.yaml`): `https://api.semanticscholar.org/graph/v1`

| Purpose | Request |
| --- | --- |
| Paper search (M2-040) | `GET /paper/search?query=...&limit=...&offset=...&fields=...` |
| Resolve by DOI (M2-045) | `GET /paper/DOI:{doi}?fields=...` |
| Resolve by arXiv (M2-045) | `GET /paper/ARXIV:{arxiv_id}?fields=...` |
| Resolve by title (M2-045) | `GET /paper/search?query={title}&limit=5&fields=...` |
| References (M2-045/046) | `GET /paper/{id}/references?limit=...&offset=...&fields=...` |
| Citations (M2-045/046) | `GET /paper/{id}/citations?limit=...&offset=...&fields=...` |

## Field lists actually requested

Search / resolve / nested linked-paper fields:

```
paperId,title,abstract,year,venue,authors,externalIds,openAccessPdf,
citationCount,url,publicationDate
```

The recorded live references fixture (`tests/fixtures/s2/references_attention.json`)
returns `citedPaper` objects with exactly these keys (abstract may be null) and
does **not** include `contexts` or `isInfluential` unless requested by the API
deployment. The client tolerates absent keys (`contexts=[]`,
`is_influential=None`) instead of failing.

## Pagination

- API per-page maximum: 100 (`limit`).
- Search paginates by `offset` until `limit` records are collected or the
  response page is short / `total` is reached.
- References/citations paginate in pages of `limit` (capped at 100) up to
  `max_links` (default `semantic_scholar_max_links=500`). Truncation is recorded
  as `PaperLinks.truncated` / `LinkBatch.truncated`; results are never silently
  truncated.

## Authentication and rate limits

- Unauthenticated requests share a public rate limit (documented at
  `https://api.semanticscholar.org/api-docs/` / product page). In practice the
  live probe on 2026-12-21 returned **HTTP 429** for `/paper/search` with no key.
- Authenticated requests send `x-api-key: $SEMANTIC_SCHOLAR_API_KEY`. The
  public product page states the introductory key rate limit is 1 request per
  second.
- Client timeout: `semantic_scholar_timeout_s = 30`.
- Retries: up to `semantic_scholar_max_retries = 5` on 429/5xx and transport
  errors, exponential backoff with jitter, honouring `Retry-After` (seconds or
  HTTP date). Non-retryable 4xx (e.g. 400) and malformed JSON fail immediately.
- Disk cache: `data/cache/s2/{sha256(url, sorted params)}.json`, TTL
  `semantic_scholar_cache_ttl_days = 7`; only successful HTTP 200 JSON payloads
  are cached.

## Library choice

The official plan names the `semanticscholar` Python package. It is not
installed in the environment (`importlib.metadata.version("semanticscholar")`
is unavailable), so M2-045 wraps the REST API directly with the shared `httpx`
client (`src/csmc07/retrieval/http.py`) behind `SemanticScholarGraph`. Package
versions observed: `httpx 0.28.1`, `respx 0.23.1`, `pydantic 2.10.4`.

## Live probe results (2026-12-21)

| Endpoint | HTTP status | Note |
| --- | --- | --- |
| `/paper/search` (3 queries, no key) | 429, 429, 429 | no API key in env; blocker preserved |
| `/paper/DOI:10.48550/arXiv.1706.03762/references?limit=3` | 200 | saved as recorded fixture |
| `/paper/DOI:10.48550/arXiv.1706.03762/citations?limit=3` | 200 | preview saved in `results/M2-045/live_smoke.json` |

Nothing in this note or in the JSON evidence contains an API key.
