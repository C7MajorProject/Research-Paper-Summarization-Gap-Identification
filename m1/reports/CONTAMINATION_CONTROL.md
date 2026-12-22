# M1-009 — Contamination-controlled recent-paper test set

**Task:** M1-009 (official 1.4)
**Date:** 2026-12-19
**Deliverables:** `m1/data/recent_test_set.csv` (50 papers) and this report.
**Evidence:** `results/M1-009/` (`model_cutoffs.json`, `arxiv_candidates.json`,
`screening_log.json`, `licence_checks.json`, `pdf_checks.json`,
`contamination_check.json`, `summary.json`, `validation_report.json`,
`test_log.txt`, console logs).

## 1. Summary and honest status

- **50 accepted papers** (minimum required **30**, target **50**; both met) in
  `m1/data/recent_test_set.csv`, SHA-256
  `f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5`
  (28,460 bytes, 50 rows). Every accepted paper is strictly after the computed
  cutoff, has per-paper `OK` licence evidence (CC BY 4.0 48, CC BY-SA 4.0 1,
  CC0 1.0 1), a verified `%PDF` text layer with recorded SHA-256, an abstract,
  and is assigned to split `test`.
- **Cutoff:** `cutoff_timestamp_utc = 2026-10-30T04:34:32Z`,
  `cutoff_date = 2026-10-30` (latest documented base `2026-10-28T04:34:32Z`
  plus an explicit **48-hour** safety margin). A paper is admitted only when
  `published > cutoff_timestamp_utc` **and** its UTC date is strictly after
  `cutoff_date`.
- **Blocked part (`PENDING-EXTERNAL`):** the local Ollama LLM model tag is not
  selected yet (**Q-07**). No card-stated cutoff can be recorded until a human
  chooses the tag and verifies its model card. Therefore
  `valid_for_all_evaluated_models = false`: the 50 papers are post-cutoff for
  the five documented transductive models and for all currently available
  training/dev datasets, but **not yet proven post-cutoff for the future
  Ollama LLM**. If the selected LLM's card-stated cutoff is later than
  `2026-10-30T04:34:32Z`, this test set must be recomputed/re-collected before
  M3-112 claims.
- **Transcriptive models:** T5, BART, PEGASUS, LED and LongT5 do **not** state
  an exact pretraining-data cutoff in the inspected papers/cards. The first
  arXiv submission timestamp of each model paper is recorded as a conservative
  upper-bound **proxy** (`cutoff_status = PROXY`), never as a stated cutoff.
- **Local checks do not prove zero contamination.** Passing identity and
  8-gram overlap tests against the available local training/dev references
  cannot exclude contamination inside the undisclosed pretraining corpora of
  the pretrained/closed models or in unseen future M3 fine-tuning data. See
  §6.

## 2. Pretraining / dataset cutoffs and derivation

Source manifest: `m1/data/model_cutoff_sources.yaml` (SHA-256
`dc25ee0a424ff5955810d27f68b907c77668321c76b3079fd4feff9cfd8204eb`), fetched by
`m1/scripts/fetch_model_cutoffs.py` into
`results/M1-009/model_cutoffs.json`. The script re-queried the arXiv API
(HTTP 200, 5/5 entries, no missing ids) and fetched model-card metadata/README
from Hugging Face (HTTP 200; README SHA-256 recorded; no explicit stated
cutoff mentions were found in the READMEs).

| Model | Cutoff used (UTC) | Status | Source URL | Basis / card evidence |
|---|---|---|---|---|
| T5 | `2019-10-23T17:37:36Z` | `PROXY` | https://arxiv.org/abs/1910.10683v4 | Paper first arXiv submission; card `google-t5/t5-base` (HTTP 200) states no exact cutoff |
| BART | `2019-10-29T18:01:00Z` | `PROXY` | https://arxiv.org/abs/1910.13461v1 | Paper first arXiv submission; card `facebook/bart-base` (HTTP 200) states no exact cutoff |
| PEGASUS | `2019-12-18T18:16:20Z` | `PROXY` | https://arxiv.org/abs/1912.08777v3 | Paper first arXiv submission; cards `google/pegasus-large`, `google/pegasus-arxiv` (HTTP 200) state no exact cutoff |
| LED (Longformer-Encoder-Decoder) | `2020-04-10T17:54:09Z` | `PROXY` | https://arxiv.org/abs/2004.05150v2 | Longformer paper first arXiv submission; card `allenai/led-base-16384` (HTTP 200) states no exact cutoff |
| LongT5 | `2021-12-15T06:35:29Z` | `PROXY` | https://arxiv.org/abs/2112.07916v2 | Paper first arXiv submission; card `google/long-t5-tglobal-base` (HTTP 200) states no exact cutoff |
| Local Ollama LLM | — | `PENDING-EXTERNAL` | — | Tag not selected yet (Q-07); card-stated cutoff required before M3-112 |

Dataset publication bounds (from tracked manifests, read by the same script):

| Dataset reference | Manifest | Rows / unique ids | Latest publication (UTC) | Latest record |
|---|---|---|---|---|
| Own seed corpus | `m1/data/corpus_manifest.csv` | 26 / 26 | `2026-10-28T04:34:32Z` | `2610.38267` |
| M1-004 shortlist pool | `m1/data/shortlist_final.csv` | 30 / 30 | `2026-10-28T04:34:32Z` | `2610.38267` |

**Cutoff arithmetic (recomputed from evidence):**

- Max documented model-paper proxy: `2021-12-15T06:35:29Z` (LongT5).
- Max training/dev dataset publication: `2026-10-28T04:34:32Z`.
- Base = max of both = `2026-10-28T04:34:32Z`.
- Safety margin = **48 hours** (`safety_margin_hours: 48`), stated rationale:
  absorb arXiv submission timezone/minute boundaries, metadata propagation
  delays, and the difference between announcement and submission records.
- **`cutoff_timestamp_utc = 2026-10-30T04:34:32Z`**, **`cutoff_date =
  2026-10-30`**; inclusion is strict (`>` on both timestamp and date, so the
  earliest admitted submission date is 2026-10-31 UTC).

**Q-07 blocker (exact):** "The Ollama model tag is not selected yet (Q-07). No
card-stated knowledge/pretraining cutoff can be recorded until a human/team
chooses the tag and verifies its model card; any selected LLM whose stated
cutoff is later than the computed M1-009 cutoff requires recomputation and
re-collection of the recent test set before M3-112 claims."

## 3. Candidate pool collection

Script: `m1/scripts/collect_recent_candidates.py`; log
`results/M1-009/collection_console.txt`; snapshot
`results/M1-009/arxiv_candidates.json`.

- Six topic queries against the arXiv API (`submittedDate:[202610300434 TO
  202612192359]`, categories `cs.CL/cs.LG/cs.AI/cs.IR`), 120 entries each,
  all HTTP 200, **720** topic entries:
  `summarization`, `scientific_literature`, `limitations_and_gaps`,
  `retrieval_and_multi_document`, `transformers_and_language_models`,
  `evaluation_and_benchmarking`.
- Reused the legacy `Gnana Prasuna/reference/m1_4_recent_paper_candidates.csv`
  (200 unique base ids), refreshed from the arXiv API in two `id_list`
  batches (HTTP 200; 200 fresh entries; **0** legacy-snapshot fallbacks).
- Combined **920** rows → **155** duplicate/revised-version rows collapsed →
  **765 unique candidates**; **62** candidates had a revised version
  (`updated != published`). Failed queries: none.
- Candidate published range: `2026-10-31T06:08:22Z` …
  `2026-12-17T18:59:58Z` (all after the cutoff).

## 4. Screening and acceptance pipeline

Script: `m1/scripts/build_recent_test_set.py`; log
`results/M1-009/build_console.txt`.

**Prefilter (765 → 231):** records are ranked by descending relevance group
count, descending core-topic group count, ascending arXiv published timestamp,
ascending base arXiv id. Prefilter counts from `summary.json`:
`category_not_allowed` 210, `relevance_screening_failed` 324,
`passed_prefilter` 231 (no date/abstract/identity prefilter rejections).

**Per-candidate checks (131 checked in rank order until 50 accepted):**

1. **Abs-page metadata:** title must equal the candidate snapshot after title
   normalization; abstract must match the snapshot either exactly (canonical
   lowercase/whitespace) or with normalized token Jaccard ≥ 0.95 after
   stripping URLs / arXiv "this https URL" rewrites and LaTeX command
   backslashes. Both title and abstract matched for every accepted paper.
2. **Licence (fail-closed, M1-002/M1-003 rules):** per-paper status must be
   `OK` and licence one of `CC BY 4.0`, `CC BY-SA 4.0`, `CC0 1.0`. Restricted
   licences (e.g. arXiv non-exclusive distribution, CC BY-NC-ND/-SA) are
   rejected and **never downloaded as PDFs**. 68 candidates rejected as
   `licence_restricted`.
3. **PDF (only for `OK`-licensed candidates, stored in ignored
   `data/recent_pdfs/`):** `%PDF-` magic, SHA-256, PyMuPDF text extraction,
   `n_pages > 0`, `text_chars > 3000`, English heuristic, and title-token
   recall on the first 3 pages ≥ 0.5.
4. **Contamination checks** against available training/dev references (see
   §5): any identity conflict or any substantive 8-gram overlap rejects the
   candidate. 13 candidates rejected as `reference_8gram_overlap`.
5. **Duplicate checks within accepted rows:** normalized arXiv id, title or
   DOI duplicates are rejected (0 duplicates among accepted).

**Outcome:** 131 candidates checked (131 abs-page licence checks: 63 `OK` and
68 `RESTRICTED`; 63 PDFs downloaded and checked = 50 accepted + 13
reference-overlap rejections; final cached rerun used 0 live network requests
and 194 cache hits, 3 s spacing configured); **50 accepted**, 68
`licence_restricted`, 13 `reference_8gram_overlap`; **100** prefiltered
candidates were not checked because the target of 50 was reached. Minimum 30
and target 50 both met.

## 5. Accepted test set composition

`m1/data/recent_test_set.csv` columns: required
`arxiv_id, doi, title, submitted_date, category, licence_status, pdf_sha256,
has_abstract, n_pages` plus provenance
`versioned_id, licence_found, licence_evidence_url, source_url, pdf_url,
pdf_local_path, text_chars, abstract_chars, relevance_score, matched_groups,
matched_keywords, doi_source, split, selection_rank`.

- Rows: **50**; selection ranks 1–50; first row `2612.11426`, last `2611.01065`.
- Submitted dates: min `2026-10-31T08:31:09Z`, max `2026-12-17T16:56:28Z`
  (all strictly after `2026-10-30T04:34:32Z` and date `2026-10-30`).
- Categories: `cs.CL` 23, `cs.AI` 17, `cs.LG` 7, `cs.IR` 3.
- Licences: `CC BY 4.0` 48, `CC BY-SA 4.0` 1, `CC0 1.0` 1; status `OK` 50/50.
- Relevance scores: 2 → 5, 3 → 37, 4 → 7, 5 → 1.
- DOI source: `arxiv_api` 1 (real DOI from API metadata), `arxiv_issued` 49
  (`10.48550/arXiv.<id>` arXiv-issued DOI; explicitly marked as `doi_source`).
- Every row is traceable to the pinned candidate snapshot, its abs-page licence
  record and PDF check, and its accepted screening entry; local PDFs remain
  ignored under `data/recent_pdfs/` and are not committed.

## 6. Contamination checks: verified vs impossible

Reference data (available training/dev only): identity rows from
`m1/data/corpus_manifest.csv` (26) and `m1/data/shortlist_final.csv` (30) =
56 rows, **37 unique arXiv ids**; 37 local reference PDFs under ignored
`data/corpus_pdfs/` + `data/shortlist_pdfs/` (SHA-256 recorded in
`contamination_check.json`).

**Verified locally:**

- **Identity checks** on `arxiv_id`, normalized title and normalized DOI
  against the 37-id/56-row reference index: **zero conflicts** for accepted
  rows and **zero internal duplicate** IDs/titles/DOIs.
- **8-gram overlap** (8-token shingles over NFKC-lowercased alphanumeric
  tokens; exact set intersection): the substantive test strips the first
  standalone References/Bibliography section, strips publisher
  copyright/template/standard CC-licence boilerplate lines (ACM/AAAI notices,
  repeated template footers, placeholder "ACM Reference Format" blocks), and
  ignores n-grams with fewer than 4 alphabetic tokens (figure/table numeric
  noise). Stripping uses bounded guards so template stripping never drops
  unrelated body prose. Reference substantive 8-gram union: **273,462**
  n-grams; raw full-text union: **464,180**. **Any** substantive overlap
  rejects a candidate; raw overlap counts are recorded alongside for audit.
  Result: **0** substantive or raw 8-gram overlap for all 50 accepted papers;
  13 candidates were rejected by this check.
- **Duplicates/revised versions:** the candidate pool collapsed 155
  same-base-id/revised-version rows to the latest version (62 revised
  candidates; conflicting titles resolved in favour of the latest version,
  never merged). Accepted set has **0** duplicate identities.
- **Within-test overlap (documented, not leakage):** 25 pairs of accepted
  papers share at least one substantive 8-gram (incidental shared phrases /
  residual standard expressions); max overlap is **4** shared 8-grams between
  `2612.14279` and `2612.19880` (≤0.13% of either paper's n-grams). Full
  pairwise details and hashes are in
  `contamination_check.json.accepted_cross_check`.

**Not verifiable from local checks (explicitly not claimed):**

- T5/BART/PEGASUS/LED/LongT5 and the future Ollama LLM were not trained by us;
  their pretraining corpora (C4, BooksCorpus/Wikipedia, news/web corpora and
  other undisclosed/closed data) cannot be audited locally. Local overlap
  tests against 37 papers do **not** prove zero contamination in those
  pretraining data, and the five dates are conservative upper-bound proxies
  rather than stated cutoffs.
- Unseen future M3 fine-tuning train/val data does not exist yet; it must be
  checked before training.

**Future M3 gate:** before any fine-tuning (M3-104/M3-112), the same identity
(id/title/DOI) and normalized substantive 8-gram checks must be re-run against
every M3 train/val manifest; these 50 recent papers must **never** appear in
train/val. If the selected Ollama LLM has a card-stated cutoff later than
`2026-10-30T04:34:32Z`, recompute the cutoff with its source URL and re-collect
this test set before M3-112 evaluation claims.

**Enforced M3-112 claim gate (code):**
`csmc07.data.recent.contamination_validity_status(cutoff_evidence)` returns
`status: "PARTIAL"`, `full_contamination_validity: false` and
`m3_112_full_claim_permitted: false` for the current `model_cutoffs.json`
(Ollama is still `PENDING-EXTERNAL`, Q-07);
`require_full_contamination_validity(cutoff_evidence)` raises
`ContaminationGateError` with the pending blocker until every evaluated model
cutoff is recorded. Even after the gate opens, `closed_model_caveat_required`
stays `true`: passing local overlap checks never proves zero contamination for
closed models/corpora and must not be reported as such. M3-112 must call this
gate before any full contamination-controlled validity claim.

**Final audit (2026-12-19):** `python m1/scripts/audit_m1_009.py
--live-sources` verified all six closure checks (reference pool 37/37,
cutoff/source live match, 50-row provenance, no restricted committed content,
`valid_for_all_evaluated_models=false` preserved, and the M3-112 gate blocks a
full claim); `results/M1-009/final_audit.json` (`overall_passed: true`).

## 7. Reproduce

```bash
python m1/scripts/fetch_model_cutoffs.py
python m1/scripts/collect_recent_candidates.py
python m1/scripts/build_recent_test_set.py
python m1/scripts/validate_recent_test_set.py
python m1/scripts/audit_m1_009.py --live-sources
python -m pytest -o addopts="" tests/unit -q
```

`collect_recent_candidates.py` and `build_recent_test_set.py` need network
access (arXiv abs/PDF/API; cached responses live in ignored
`data/recent_cache/`). Restricted/unknown candidates are never downloaded as
candidates; PDFs stay under ignored `data/recent_pdfs/` and are never
committed.

## 8. Evidence index

| Path | Contents |
|---|---|
| `m1/data/recent_test_set.csv` | 50 accepted recent-test rows (tracked) |
| `m1/data/model_cutoff_sources.yaml` | cutoffs/sources/datasets + 48 h margin rationale |
| `m1/scripts/fetch_model_cutoffs.py` | cutoff fetch/recompute script |
| `m1/scripts/collect_recent_candidates.py` | topic + legacy candidate collection script |
| `m1/scripts/build_recent_test_set.py` | screening/licence/PDF/overlap build script |
| `m1/scripts/validate_recent_test_set.py` | independent validation script |
| `m1/scripts/audit_m1_009.py` | six-item final audit script |
| `results/M1-009/model_cutoffs.json` | model/dataset cutoff derivation + URLs + metadata checks |
| `results/M1-009/arxiv_candidates.json` | pinned 765-candidate snapshot + 6 query records |
| `results/M1-009/screening_log.json` | prefilter counts + all 131 checked candidates |
| `results/M1-009/licence_checks.json` | 131 abs-page licence/metadata checks |
| `results/M1-009/pdf_checks.json` | 63 downloaded OK-licensed PDF checks |
| `results/M1-009/contamination_check.json` | reference pool, candidate/identity/8-gram results, pairwise overlaps, caveat |
| `results/M1-009/summary.json` | authoritative counts, hashes, caveats |
| `results/M1-009/validation_report.json` | independent validation checks |
| `results/M1-009/final_audit.json` | final six-item audit evidence (+ live source re-check) |
| `results/M1-009/final_audit_console.txt` | final audit console log |
| `results/M1-009/test_log.txt` | final test-suite log |
| `results/M1-009/*_console.txt` | collection/build/cutoff console logs |

## 9. Pending external / human items

- **Q-07 (PENDING-EXTERNAL):** select the Ollama model tag (M3-110), record its
  card-stated cutoff/source URL in `m1/data/model_cutoff_sources.yaml`, and
  if later than `2026-10-30T04:34:32Z` recompute/re-collect before M3-112.
- Record any future M3 train/val manifest check output (identity + substantive
  8-gram overlap must be zero) before training.
- Keep restricted/unknown-licensed PDFs out of the repository; only the
  per-paper `OK` rows and their hashes are tracked in the CSV.
