# Data card — Recent-paper contamination-controlled test set

**Card:** `recent_test.md`  
**Generator:** `m1/scripts/make_data_cards.py` (deterministic; do not edit by hand). Regenerate with `python m1/scripts/make_data_cards.py`; verify with `python m1/scripts/make_data_cards.py --check`.  
**Protocol:** `protocol-m1-v1` / `m1-v1` (status `FROZEN`, frozen on `2026-12-20`)  
**Targets:** `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`

All counts, hashes, dates and split sizes in this card are computed by the generator from tracked sources listed under **Version and hashes**. No team or guide approval is claimed.

## Summary

The recent-paper test set (`m1/data/recent_test_set.csv`) is the frozen, test-only evaluation set built by M1-009 with identity and substantive 8-gram screening against available development/training reference papers. It is never used for training or validation and its candidate pool is a point-in-time arXiv API snapshot.

- **Active use:** `use=summarisation-eval`, `status=ACTIVE`; active train / val / test rows `0 / 0 / 50`.
- **CSV:** `m1/data/recent_test_set.csv`, `50` rows, `28460` bytes, SHA-256 `f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5`.
- **Licence:** per-paper `OK` only; recorded licence counts: CC BY 4.0: 48; CC BY-SA 4.0: 1; CC0 1.0: 1 (licence status counts: OK: 50). Not a dataset-level registry entry.
- **Cutoff and gate:** cutoff timestamp `2026-10-30T04:34:32Z` (`2026-10-30`), derived from base `2026-10-28T04:34:32Z` plus a `48`-hour margin. Gate status `PARTIAL`; `full_contamination_validity=false`; `valid_for_all_evaluated_models=false`; `m3_112_full_claim_permitted=false`; enforcing the full gate raises `ContaminationGateError` (`true`).
- **Blocker (Q-07):** The Ollama model tag is not selected yet (Q-07). No card-stated knowledge/pretraining cutoff can be recorded until a human/team chooses the tag and verifies its model card; any selected LLM whose stated cutoff is later than the computed M1-009 cutoff requires recomputation and re-collection of the recent test set before M3-112 claims.

## Structure

| Property | Value |
|---|---|
| CSV path | `m1/data/recent_test_set.csv` |
| Rows | 50 |
| Bytes | 28460 |
| SHA-256 | f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5 |
| Fields | 23 |
| Splits present | test: 50 |
| Submitted date range (UTC) | 2026-10-31T08:31:09Z .. 2026-12-17T16:56:28Z |
| Selection rank range | 1..50 |
| Accepted vs minimum / target | 50 / 30 / 50 |
| Duplicate identities in accepted rows | 0 |
| Final audit passed | true |

Final audit checks passed: `6` / `6` (`45` validation-report checks recorded). The CSV is the frozen row-level source of truth; counts elsewhere are computed from it or cross-checked against the M1-009 evidence.

## Fields

| CSV field | Meaning |
|---|---|
| arxiv_id | Base arXiv identifier. |
| doi | DOI extracted from arXiv metadata (all rows populated). |
| title | Paper title from arXiv metadata. |
| submitted_date | arXiv submission timestamp (UTC, ISO-8601). |
| category | Primary arXiv category (one of the allowed categories). |
| licence_status | Per-paper licence gate result recorded for the row. |
| pdf_sha256 | SHA-256 of the accepted PDF bytes. |
| has_abstract | Whether the arXiv metadata abstract was present. |
| n_pages | PDF page count. |
| versioned_id | Versioned arXiv identifier used for the snapshot. |
| licence_found | Per-paper licence label recorded with evidence. |
| licence_evidence_url | arXiv licence evidence URL for the row. |
| source_url | arXiv abstract page URL. |
| pdf_url | arXiv PDF URL. |
| pdf_local_path | Ignored local PDF path (PDF files are never committed). |
| text_chars | Extracted PDF text-layer character count. |
| abstract_chars | arXiv abstract character count. |
| relevance_score | Number of matched relevance groups used for screening/ranking. |
| matched_groups | Semicolon-separated relevance groups matched by the paper. |
| matched_keywords | Semicolon-separated keywords matched during relevance screening. |
| doi_source | Provenance of the DOI value recorded during collection. |
| split | Frozen split assignment (test only). |
| selection_rank | Deterministic screening selection rank (1 = first accepted). |

Field names come from the tracked CSV header (`23` fields). PDFs and local caches are ignored and never committed; only CSV/provenance text is tracked.

## Splits and counts actually used

| Dataset key | Display name | Active use | Status | Licence status | Licence permits use | Active train / val / test | Proposed use if cleared | Proposed train / val / test (NOT active) | Seed |
|---|---|---|---|---|---|---|---|---|---|
| recent_test | Recent-paper contamination-controlled test set (M1-009) | summarisation-eval | ACTIVE | per-paper OK only (CC BY 4.0 / CC BY-SA 4.0 / CC0 1.0) | true | 0 / 0 / 50 | n/a | n/a | 42 |

Protocol schema splits and acceptance distribution (computed from the CSV):

| Split | Rows |
|---|---|
| test | 50 |

Primary arXiv category distribution:

| Category | Rows | Fraction |
|---|---|---|
| cs.AI | 17 | 0.3400 |
| cs.CL | 23 | 0.4600 |
| cs.IR | 3 | 0.0600 |
| cs.LG | 7 | 0.1400 |

Relevance score distribution:

| Relevance score | Rows |
|---|---|
| 2 | 5 |
| 3 | 37 |
| 4 | 7 |
| 5 | 1 |

DOI provenance distribution:

| DOI source | Rows |
|---|---|
| arxiv_api | 1 |
| arxiv_issued | 49 |

Text/abstract/page statistics of accepted rows (computed from the CSV):

| Metric | Min | Median | Max |
|---|---|---|---|
| n_pages | 6 | 19.5 | 108 |
| text_chars | 20141 | 74417.0 | 329861 |
| abstract_chars | 826 | 1524.5 | 1913 |
| relevance_score | 2 | 3.0 | 5 |

### Contamination cutoff, model cutoffs and validity gate

| Model id | Label | Status | Cutoff used UTC | Cutoff source URL | Basis / blocker |
|---|---|---|---|---|---|
| t5 | T5 | PROXY | 2019-10-23T17:37:36Z | https://arxiv.org/abs/1910.10683v4 | paper_first_submission_upper_bound |
| bart | BART | PROXY | 2019-10-29T18:01:00Z | https://arxiv.org/abs/1910.13461v1 | paper_first_submission_upper_bound |
| pegasus | PEGASUS | PROXY | 2019-12-18T18:16:20Z | https://arxiv.org/abs/1912.08777v3 | paper_first_submission_upper_bound |
| led | LED | PROXY | 2020-04-10T17:54:09Z | https://arxiv.org/abs/2004.05150v2 | paper_first_submission_upper_bound |
| longt5 | LongT5 | PROXY | 2021-12-15T06:35:29Z | https://arxiv.org/abs/2112.07916v2 | paper_first_submission_upper_bound |
| ollama_local_llm | Local Ollama LLM (M3-110) | PENDING-EXTERNAL | null | null | The Ollama model tag is not selected yet (Q-07). No card-stated knowledge/pretraining cutoff can be recorded until a human/team chooses the tag and verifies its model card; any selected LLM whose stated cutoff is later than the computed M1-009 cutoff requires recomputation and re-collection of the recent test set before M3-112 claims. |

Training/dev reference datasets used to compute the lower bound:

| Dataset id | Path | Rows | Latest publication UTC | Latest arXiv id |
|---|---|---|---|---|
| own_corpus | `m1/data/corpus_manifest.csv` | 26 | 2026-10-28T04:34:32Z | 2610.38267 |
| m1_004_shortlist_pool | `m1/data/shortlist_final.csv` | 30 | 2026-10-28T04:34:32Z | 2610.38267 |

- Maximum documented proxy model cutoff: `2021-12-15T06:35:29Z`.
- Maximum training/reference dataset publication: `2026-10-28T04:34:32Z`.
- Computed cutoff: base `2026-10-28T04:34:32Z` + `48` hours = `2026-10-30T04:34:32Z` / date `2026-10-30`.
- `valid_for_all_evaluated_models=false`; `all_evaluated_model_cutoffs_recorded=false`; `gate_status=PARTIAL`; `full_contamination_validity=false`; `m3_112_full_claim_permitted=false`; `closed_model_caveat_required=true`.
- Pending cutoff evidence:
  - **ollama_local_llm:** The Ollama model tag is not selected yet (Q-07). No card-stated knowledge/pretraining cutoff can be recorded until a human/team chooses the tag and verifies its model card; any selected LLM whose stated cutoff is later than the computed M1-009 cutoff requires recomputation and re-collection of the recent test set before M3-112 claims.

## Licence and evidence

This dataset is tracked per paper rather than as a dataset-level registry entry: every accepted row has `licence_status=OK` with a per-row licence label and evidence URL (`50` distinct evidence URLs across `50` rows). Licence counts computed from the CSV:

| Licence found | Rows | Fraction |
|---|---|---|
| CC BY 4.0 | 48 | 0.9600 |
| CC BY-SA 4.0 | 1 | 0.0200 |
| CC0 1.0 | 1 | 0.0200 |

- All rows `licence_status=OK`: `true`; distribution of status values: OK: 50.
- The accepted set contains only per-paper cleared licences (CC BY / CC BY-SA / CC0 labels as recorded in the CSV); no restricted-licence PDF is committed (final audit check passed).
- PDF files live in ignored local data directories; the repository tracks only metadata, hashes, licence evidence and derived CSV rows.
- This per-paper dataset is separate from the dataset-level UNKNOWN entries for the other datasets in `m1/data/licence_registry.yaml`.

## Collection and annotation notes

### Candidate collection and screening funnel

- API base URL: `https://export.arxiv.org/api/query`; queries: `6`; max results per query: `120`; failed queries: `0`.
- Candidate publication range: `2026-10-31T06:08:22Z` .. `2026-12-17T18:59:58Z`.
- Ranking rule: descending relevance group count, descending core-topic group count, ascending arXiv published timestamp, ascending base arXiv id
- Metadata verification: {"abstract_min_jaccard": 0.95, "abstract_rule": "canonical abstract equality OR normalized token Jaccard >= 0.95 after stripping URLs/arXiv 'this https URL' rewrites and LaTeX command backslashes", "title_rule": "normalized_title equality (abs page vs arXiv API snapshot)"}
- Snapshot caveat: Point-in-time arXiv API snapshot; used as the pinned candidate metadata source for screening. Re-running later may return new/revised papers. No PDFs downloaded.

| Funnel stage | Count |
|---|---|
| Topic queries: entries returned | 720 |
| Legacy shortlist snapshot: entries returned | 200 |
| Combined rows before deduplication | 920 |
| Unique candidate papers | 765 |
| Collapsed duplicate-version rows | 155 |
| Revised-version candidates | 62 |
| Prefilter rejected: category not allowed | 210 |
| Prefilter rejected: relevance screening failed | 324 |
| Prefilter passed | 231 |
| Candidates checked for licence/overlap | 131 |
| Rejected: licence restricted | 68 |
| Rejected: reference 8-gram overlap | 13 |
| Accepted into recent_test (target reached) | 50 |
| Not checked because target reached | 100 |

### Reference pool and contamination checks

| Reference source | SHA-256 | Rows | Unique arXiv IDs |
|---|---|---|---|
| `m1/data/corpus_manifest.csv` | 6271a8ed9b0d017ebb1ccf8a64a4126c666d5d137aa8e5b2a1e2038909db9b23 | 26 | 26 |
| `m1/data/shortlist_final.csv` | 0083e76f3bbe28165c620d6170cca6b5ff6d7e243e4cf2c149ca870940d7b9ad | 30 | 30 |

| Check | Value |
|---|---|
| Reference PDFs | 37 |
| Reference identity rows / unique arXiv IDs | 56 / 37 |
| Reference substantive 8-gram union size | 273462 |
| Reference raw 8-gram union size | 464180 |
| Accepted papers | 50 |
| Accepted identity conflicts vs reference | 0 |
| Accepted substantive 8-gram overlaps vs reference | 0 |
| Accepted duplicate identities | 0 |
| Accepted pairwise 8-gram overlap pairs | 25 |
| Max overlap count among accepted pairs | 4 |

Maximum accepted pairwise overlap: `2612.14279` vs `2612.19880` (overlap count 4). Pairwise accepted overlaps are recorded for transparency; the substantive reference-overlap gate rejected candidates with reference overlap.

Contamination rules from `results/M1-009/contamination_check.json`:

- **Identity fields:** `arxiv_id, normalized_title, doi`
- **N-gram size / minimum alphabetic tokens:** `8` / `4`
- **Normalisation:** Unicode NFKC lowercased alphanumeric token sequence; whitespace-joined 8-token shingles; exact set intersection
- **Text cleaning:** Substantive 8-gram test strips the first standalone References/Bibliography section and publisher copyright/template boilerplate lines (ACM/AAAI notices), and ignores n-grams with fewer than 4 alphabetic tokens to filter figure/table number noise. Raw full-text overlap counts are recorded too.
- **Prohibited:** Any identity collision or any exact substantive 8-gram overlap with available M1-004/M1-005 training/development references rejects a candidate. The local test is stringent; shared bibliography/template boilerplate is excluded from the substantive test but retained in the raw overlap counts for audit.
- **Future gate:** The same paper IDs/titles/DOIs and normalized substantive 8-gram overlap test must be re-run against every future M3 fine-tuning train/val manifest before training; these recent test papers must never enter train/val.

Check caveat: Passing local identity and 8-gram checks against the available training/dev references does not prove zero contamination in closed-corpus/closed-model pretraining or in unseen M3 training data.

M1-009 summary caveats:

- Model paper first-submission dates are conservative upper-bound proxies, not stated pretraining cutoffs.
- Local Ollama LLM cutoff is PENDING-EXTERNAL until its tag/card is chosen (Q-07); valid_for_all_evaluated_models=false.
- Local overlap checks cannot fully exclude closed-model/closed-corpus contamination.
- Future M3 train/val manifests must be checked against this test set before training.

## Known biases

- The accepted rows are recent arXiv preprints in 4 allowed categories (cs.AI, cs.CL, cs.IR, cs.LG); they are not a representative sample of all scientific literature and category counts are imbalanced (see the computed table above).
- Small test size: `50` papers, so score estimates have wide confidence intervals and must be reported as descriptive/with bootstrap CIs, never as high-precision claims.
- The candidate pool is a point-in-time arXiv API snapshot filtered by category, date window, keywords and relevance groups; screening stopped once the target was reached (`100` qualifying candidates were not checked), so selection order and rank can affect composition.
- The source is parsed PDF text (min/median/max stats above) with the target being the arXiv abstract; PDF parsing and text-layer quality can affect source content.
- Local identity and 8-gram checks cover only the available reference PDFs/papers (`37` reference PDFs, `56` reference rows); they cannot exclude contamination in closed-model or closed-corpus pretraining or in unseen M3 training data.
- Model cutoff values for the `5` documented proxy models are paper first-submission proxies, not stated pretraining cutoffs, and the Ollama LLM tag/card cutoff is still unknown (Q-07; `valid_for_all_evaluated_models=false`).
- Accepted pairwise 8-gram overlaps exist between 25 accepted paper pairs (maximum overlap count `4`), so papers are not completely independent.

## Preprocessing we applied

The frozen CSV was curated and produced by the M1-009 pipeline; this card generator only reads and validates it. Frozen preprocessing and selection rules:

- **Preprocessing:** Parse PDF (M2 router); source = paper body with abstract removed; target = abstract; whitespace normalisation; assert 8-gram abstract leak check and no train/val overlap.
- **Selection rule:** Use all 50 rows in m1/data/recent_test_set.csv (accepted_count=50, minimum_required=30, target=50); never cherry-pick or reorganise ids after seeing scores. Must pass M1-009 identity + substantive 8-gram overlap checks against every M3 train/val manifest before any fine-tuning. Cutoff/validity governed by contamination_control below.
- **Inclusion rule:** submitted_date_utc > cutoff_timestamp_utc AND submitted_date > cutoff_date; per-paper licence OK; allowed categories cs.CL/cs.LG/cs.AI/cs.IR; no identity or substantive 8-gram overlap with available training/dev references
- **Screening thresholds (csmc07.data.recent):** minimum papers `30`, target papers `50`, minimum abstract chars `150`, minimum text chars `3000`, minimum relevance groups `2`, n-gram size `8`, minimum alphabetic tokens per n-gram `4`; abstract Jaccard threshold recorded in screening metadata: `0.95`.
- **Curated per-row outputs:** accepted CSV rows carry licence evidence URL, PDF SHA-256, abstract/text character counts, categories, relevance groups/keywords, DOI provenance and deterministic selection rank; local PDF paths are ignored.

## Version and hashes

| Item | Value |
|---|---|
| CSV SHA-256 | f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5 |
| Cutoff source config SHA-256 | dc25ee0a424ff5955810d27f68b907c77668321c76b3079fd4feff9cfd8204eb |
| Cutoff source config path | `m1/data/model_cutoff_sources.yaml` |
| Targets config SHA-256 | 42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad |
| Licence registry SHA-256 | 96017e6fcc2e8d02532755271daa67ecd083681ee4bd7d183225100555653b76 |
| Cutoff timestamp / date | 2026-10-30T04:34:32Z / 2026-10-30 |

Tracked evidence files and hashes computed by the generator:

| Evidence file | SHA-256 | Bytes |
|---|---|---|
| `config/m3/targets.yaml` | 42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad | 41975 |
| `m1/data/licence_registry.yaml` | 96017e6fcc2e8d02532755271daa67ecd083681ee4bd7d183225100555653b76 | 8796 |
| `m1/data/recent_test_set.csv` | f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5 | 28460 |
| `m1/data/model_cutoff_sources.yaml` | dc25ee0a424ff5955810d27f68b907c77668321c76b3079fd4feff9cfd8204eb | 3276 |
| `results/M1-009/summary.json` | c3b67a25ac33797c86e066aceae641e75684e43af8a2685f1ade54e2e97b2ee7 | 3852 |
| `results/M1-009/model_cutoffs.json` | 4ef745fff9aae7a2203eda9fcac117951695384ee9ab165a8a8d624cb21d3af8 | 15115 |
| `results/M1-009/validation_report.json` | b72a88632dd71dc518f40d94b8448cbad65164bce1d2c6a70b0696e27137ed80 | 18942 |
| `results/M1-009/final_audit.json` | c711c22b0d361f91dc77fecfdf5dd3e735604aeb2bb9371aff586248d1d8cedf | 15751 |
| `results/M1-009/contamination_check.json` | e4e6f863d15160196f423127fbfb27978c8a928ce1eab53a519908adfdc598b2 | 151211 |
| `results/M1-009/arxiv_candidates.json` | 873cc6279ddf5b3acc4569458a52058f02b6a0214e6b31e479a9c67f9cfb9ba2 | 2438931 |
| `results/M1-009/screening_log.json` | 75af68f4791ff4c1123cd66639b2faaaccdbbcf5ccc456bc0a7ff7a1d84b8093 | 220950 |
| `m1/data/corpus_manifest.csv` | 6271a8ed9b0d017ebb1ccf8a64a4126c666d5d137aa8e5b2a1e2038909db9b23 | 12608 |
| `m1/data/shortlist_final.csv` | 18c4988946ee9d0ebfc80d1f519a6779523e4310c8a597224842a180f7b23b8b | 23186 |
| `m1/reports/CONTAMINATION_CONTROL.md` | 60aa8ab8f750ec5eb1d24c029d79cd0a6a0e0a1c6c25bc244fd81ebb6cacc772 | 17138 |
| `m1/reports/M1_AUDIT.md` | e140f935aecb19d648fc69dd7b8b289f4b969e775574d87cd8b83ab64ac7f2aa | 27221 |
| `m1/reports/DATASET_DECISIONS.md` | 992535e6aa6616f75e42265e7b40923741b22329fed2b0eed950d2af492835b5 | 17437 |

## Limitations and unresolved issues

- **Full contamination validity is not claimed.** The contamination gate returns `PARTIAL` and `require_full_contamination_validity` raises `ContaminationGateError`; `m3_112_full_claim_permitted=false` and `valid_for_all_evaluated_models=false`.
- **Q-07 blocker:** The Ollama model tag is not selected yet (Q-07). No card-stated knowledge/pretraining cutoff can be recorded until a human/team chooses the tag and verifies its model card; any selected LLM whose stated cutoff is later than the computed M1-009 cutoff requires recomputation and re-collection of the recent test set before M3-112 claims.
- **Closed-model/closed-corpus caveat:** local overlap checks against available reference PDFs/manifests cannot exclude contamination in closed pretraining corpora or unseen models; this caveat remains required even if the gate later opens.
- **Future M3 gate:** before any fine-tuning, re-run identity (arXiv id/title/DOI) and normalized substantive 8-gram checks against every M3 train/val manifest; these test papers must never enter train/val.
- **Cutoff recomputation rule:** if a newly selected Ollama model card states a cutoff later than the recorded cutoff, recompute the cutoff with source URL and re-collect/revalidate the recent test set before M3-112; this card records the current cutoff only.
- **Test-only / no cherry-picking:** all accepted rows are used (minimum `30`, target `50`); ids must not be reorganised after seeing scores.
- **Record wording:** the M1-006 record described recent_test as planned; the M1-009 final facts and M1-010 frozen protocol supersede that wording without changing the use decision.
- **No approval claim:** numeric targets, checkpoints and compute budgets remain external human decisions (Q-09/Q-06b/Q-10).
