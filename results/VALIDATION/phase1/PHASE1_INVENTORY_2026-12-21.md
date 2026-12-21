# Phase 1 — Read-Only Repository Inventory (2026-12-21)

**Mode:** read-only inspection. No existing file was edited, deleted, staged, committed or pushed.
New files created during Phase 1 contain only audit evidence (`results/VALIDATION/phase1/`).

## 1. Repository state

| Item | Value |
|---|---|
| Branch | `agent/m0-m3` |
| HEAD | `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65` |
| Remote | `https://github.com/C7MajorProject/Research-Paper-Summarization-Gap-Identification.git` |
| Visibility | **PUBLIC** (`isPrivate: false`) |
| Default branch (remote) | `main` (untouched) |
| Dirty entries (`git status --porcelain=v1 -uall`) | 26 modified + 281 untracked = 307 (0 staged, 0 deleted, 0 renamed) |
| `git diff --stat` (tracked modifications) | 26 files changed, 2221 insertions(+), 174 deletions(-) |
| Untracked payload size | ~15 MB; all text formats (JSON, TXT, PY, MD, CSV); no PDFs/images/datasets/models/DBs |

## 2. Classification of every modified file (26)

| Group | Paths | Verdict |
|---|---|---|
| M1-011 card/closure regeneration | `m1/data_cards/limitgen.md`, `m1/reports/M1_CLOSURE.md`, `results/M1-008/closure_validation.json`, `results/M1-011/{cards_summary.json,check_console.txt,generate_console.txt}`, `tests/unit/test_data_cards.py` | In scope (M1-011/INT-043) |
| Ingestion concurrency fix | `src/csmc07/ingestion/store.py`, `tests/unit/test_ingestion.py` | In scope (Windows `store_pdf` lock + regression) |
| Config / contract | `.env.example`, `config/settings.yaml`, `src/csmc07/config.py`, `src/csmc07/schemas.py`, `docs/schemas/PaperLinks.json` | In scope (additive) |
| Parser remediation (Batch A) | `src/csmc07/parsing/{headings,pymupdf_parser,router,tei}.py`, `tests/unit/{test_headings,test_pymupdf_parser,test_router,test_tei}.py` | In scope; generic heuristics, no paper hardcoding |
| GROBID pin/docs (Batch B) | `docker/docker-compose.grobid.yml`, `docs/GROBID_SETUP.md` | In scope (digest pin) |
| Status record | `STATUS.md`, `CHANGELOG.md` | In scope (will receive S2/501 decision notes) |

No secrets found in these diffs; only deliberate test/demo strings (`secret-test`, `secret-key-value`, `demo-secret-key`).

## 3. Classification of every untracked file (281)

| Group | Count | Paths / summary | Verdict |
|---|---|---|---|
| Source (new modules) | 25 | `src/csmc07/analysis/*` (2), `api/*` (7), `parsing/{chunking,papermage_parser}.py` (2), `pipeline.py` (1), `retrieval/*` (10), `storage/*` (3) | Include |
| Tests | 15 | `tests/api/test_api.py`, `tests/integration/test_m2_end_to_end.py`, `tests/fixtures/s2/references_attention.json`, 12 `tests/unit/*` | Include |
| Scripts | 8 | `scripts/{collect_grobid_version_evidence,demo_m2,export_openapi,init_db,run_dedup_eval,run_links_report,run_pdf_fetch_stats,run_retrieval_eval}.py` | Include |
| Docs | 3 | `docs/M2_COMPLETION_REPORT.md`, `docs/M2_RETRIEVAL_REPORT.md`, `docs/openapi.json` | Include |
| M2 evidence `results/M2-*` | 45 | `M2-010` (1), `M2-022` (2), `M2-040` (2), `M2-042` (1), `M2-043` (1), `M2-044` (5), `M2-045` (2), `M2-046` (2), `M2-047` (4), `M2-050` (4), `M2-062` (3), `M2-063` (4), `M2-070` (14) | Include |
| Validation reports | 10 | `results/VALIDATION/reports/*.md` (10) | Include |
| Validation scripts | 17 | `results/VALIDATION/scripts/*.py` — 16 deliverables + `diag_metrics.py` | 16 include, 1 exclude |
| Validation phase1 | 13 | 6 existing + 7 new Phase 1 audit artifacts | Include |
| Validation phase2 (non-backup/diag) | 91 | parsers/GROBID/router/papermage/heading-review/parser-comparison evidence | Include |
| Validation phase3/phase4/README | 7 | phase3 (3), phase4 (3), `results/VALIDATION/README.md` (1) | Include |
| **Backup** | 36 | `results/VALIDATION/phase2/baseline_backup_2026-12-21/**` | **Exclude from commit** (retain locally) |
| **Diagnostics** | 12 | `results/VALIDATION/phase2/diag_*.txt` (11), `results/VALIDATION/scripts/diag_metrics.py` (1, counted in scripts above) | **Exclude from commit** (retain locally) |

No untracked PDFs, images, datasets, model weights, databases or secrets. All untracked files are text (json/txt/py/md/csv).

## 4. Scratch scripts already containing relevant logic

These exist and should be reviewed/promoted in Phase 5 instead of starting from zero:

| Concern | Existing script(s) | Notes |
|---|---|---|
| Parser evaluation / comparison | `results/VALIDATION/scripts/make_parser_comparison.py`, `results/VALIDATION/scripts/run_m2_realpdfs.py`, `run_m2_grobid_live.py`, `run_m2_papermage_vila.py` | Provisional PDF-outline gold; validator scratch, not official M2-030 |
| Heading review / gold scaffold | `results/VALIDATION/scripts/build_heading_review_sheet.py`, `diag_metrics.py` (ad-hoc, excluded) | 21-paper pack builder |
| PaperLinks | `scripts/run_links_report.py`, `scripts/demo_m2.py` | `run_links_report.py` used PyMuPDF references (must move to GROBID refs, Phase 4) |
| P@10 / retrieval eval | `scripts/run_retrieval_eval.py`, `results/VALIDATION/scripts/run_m2_retrieval_live.py`, `probe_s2_arxiv.py` | Manual relevance template blank |
| VILA adapter | `results/VALIDATION/scripts/run_m2_papermage_vila.py`, `src/csmc07/parsing/papermage_parser.py` | 4-PDF subset only |

## 5. Secrets, licensed and personal data (paths only)

| Finding | Path | Status |
|---|---|---|
| High-confidence secret patterns in dirty files | none (only `secret-test`, `secret-key-value`, `demo-secret-key` in tests/demo) | OK |
| Ignored local PDFs / corpus | `data/` (corpus_pdfs 26, pdfs 10, recent_pdfs 63, shortlist_pdfs 30, limitgen 12) | Ignored by `.gitignore` |
| Ignored personal/scratch folder | `Sathwik/` | Ignored by `.gitignore` |
| **Pre-existing tracked PDFs (public repo)** | `C7-Abstract.pdf`, `Pavan/Attention Is All You Need (Transformers).pdf`, `Pavan/BART Denoising Sequence-to-Sequence Pre-training.pdf`, `Pavan/PEGASUS Pre-training with Extracted Gap-sentences for Abstractive Summarization.pdf`, `Pavan/SciBERT A Pretrained Language Model for Scientific Text.pdf` | Already tracked at HEAD; unchanged by this work; **owner review recommended** |
| **Pre-existing personal-looking file (public repo)** | `Pavan/Connections with members.txt` | Already tracked at HEAD; unchanged; **owner review recommended** |
| Email-like string in generated evidence | `results/VALIDATION/phase2/baseline_backup_2026-12-21/realpdf_pymupdf.json` (author metadata from PDF extraction) | Backup excluded from commit; do not publish if sensitive |

## 6. Proposed `.gitignore` update (not applied — needs owner approval)

Append under the CSM-C07 section:

```gitignore
# Phase 1 audit proposal (not yet applied)
results/**/baseline_backup_*/
results/VALIDATION/phase2/diag_*.txt
results/VALIDATION/scripts/diag_metrics.py
*.db
*.sqlite
*.sqlite3
```

Note: adding ignore patterns does not delete the backup/diagnostic files; they remain on disk.

## 7. Exact commit manifest

Machine-readable manifest: `results/VALIDATION/phase1/PHASE1_COMMIT_MANIFEST_2026-12-21.json`

Rule: never `git add .`; stage explicit paths only, after explicit owner approval.
307 dirty paths = 259 included + 48 excluded (the 3 new Phase-1 audit files are inside the included `phase1/` directory).

| # | Commit message | Included paths |
|---|---|---|
| 1 | `test(m1): regenerate limitgen data card and closure evidence` | 7 files (M1-011/INT-043) |
| 2 | `fix(ingestion): serialize concurrent store_pdf writes on Windows` | 3 files |
| 3 | `feat(config): retrieval/storage settings and additive PaperLinks.errors contract` | 5 files |
| 4 | `fix(parsing): generic PyMuPDF/GROBID/TEI remediation and GROBID digest pin` | 13 files |
| 5 | `feat(retrieval): Semantic Scholar client, dedup, PDF fetch, links and evidence` | 36 files |
| 6 | `feat(pipeline): chunking, embeddings, storage, batch pipeline, API and e2e` | 56 files |
| 7 | `docs(status): record M2 remediation, decisions and S2 no-key verification` | 2 files (`STATUS.md`, `CHANGELOG.md`) |
| 8 | `chore(validation): add validation reports, scripts and audit evidence (no backups/diagnostics)` | 137 files (includes Phase 1 audit evidence + manifest) |

**Excluded from every commit (48):**
- `results/VALIDATION/phase2/baseline_backup_2026-12-21/**` (36) — duplicate baseline backup.
- `results/VALIDATION/phase2/diag_*.txt` (11) — scratch diagnostics.
- `results/VALIDATION/scripts/diag_metrics.py` (1) — self-described ad-hoc diagnostic.

All three remain on disk; nothing is deleted.

## 8. Full test suite re-run (Phase 1)

| Item | Value |
|---|---|
| Command | `python -m pytest tests/unit tests/api tests/integration tests/characterization -v -o addopts=""` |
| Environment | Windows 10, Python 3.10.7, `USE_TF=0`, live GROBID 200 at `localhost:8070` |
| Env record | `results/VALIDATION/phase1/env_phase1_audit_2026-12-21.json` |
| Full log | `results/VALIDATION/phase1/full_suite_phase1_rerun_2026-12-21.txt` |
| Exit code file | `results/VALIDATION/phase1/full_suite_phase1_rerun_2026-12-21.exitcode.txt` |
| Result | _see §8.1_ |

### 8.1 Result

- Exit code: **0** (recorded in `full_suite_phase1_rerun_2026-12-21.exitcode.txt`).
- Collected: **498 items**; PASSED result lines: **498** (496 unique node-id strings because two `test_normalize_heading` parameterizations share a display id); FAILED/ERROR: **0**; SKIPPED: **0** (the only "skipped" text is a test name, and it PASSED).
- Summary line: `498 passed in 371.80s (0:06:11)`.
- Runtime was longer than the earlier 244–260 s runs (371.8 s), likely live-network/backoff and CPU load; all tests still passed.

## 9. Semantic Scholar no-key verification (read-only live probe)

Evidence: `results/VALIDATION/phase1/s2_no_key_probe_2026-12-21.json`,
`results/VALIDATION/phase1/s2_no_key_probe_search_cooldown_2026-12-21.json`.

| Endpoint | Auth | Attempts | Status codes | Records | Outcome |
|---|---|---|---|---|---|
| `/paper/search` (query) | none | 8 total across probe + cooldown | 429 ×8 | 0 | **Failed** — rate-limited |
| `/paper/{ARXIV:id}` (details) | none | 2 | 429, 200 | 1 | Success after one backoff |
| `/paper/{ARXIV:id}/references` | none | 1 | 200 | 3 | Success |
| `/paper/{ARXIV:id}/citations` | none | 1 | 200 | 3 | Success |

- 429 responses carried **no `Retry-After` and no `x-ratelimit-*` headers**; client-side exponential backoff (2 s → 4 s → 8 s) was used; a 15 s-spaced retry pair also returned 429.
- Existing code already implements exponential backoff + `Retry-After` handling + `JsonDiskCache` (`src/csmc07/retrieval/http.py`), with unit tests (`test_retrieval_http.py`: cache, param-order, 429 backoff, 500 backoff, non-retryable).
- Existing cache: `data/cache/s2/` holds 22 entries / 484 cached records from the earlier live references/citations run (TTL 7 days).
- **Pacing gap:** there is no minimum-interval throttle between requests in `http.py`/graph code. Implementing pacing would be a code edit, deferred out of read-only Phase 1.
- **Assessment:** references, citations and paper details are retrievable unauthenticated; `/paper/search` is not reliable without a key, so M2-044 search-based evaluation cannot be completed reliably unauthenticated. Keep all mock-based unit tests as mock tests; never substitute mocks for live results.
