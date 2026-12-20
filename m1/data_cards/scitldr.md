# Data card — SciTLDR

**Card:** `scitldr.md`  
**Generator:** `m1/scripts/make_data_cards.py` (deterministic; do not edit by hand). Regenerate with `python m1/scripts/make_data_cards.py`; verify with `python m1/scripts/make_data_cards.py --check`.  
**Protocol:** `protocol-m1-v1` / `m1-v1` (status `FROZEN`, frozen on `2026-12-20`)  
**Targets:** `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`

All counts, hashes, dates and split sizes in this card are computed by the generator from tracked sources listed under **Version and hashes**. No team or guide approval is claimed.

## Summary

SciTLDR (`allenai/scitldr`) is a scientific-paper TL;DR summarisation dataset listed for the M1 protocol. This card records its metadata, documented fields, licences and the frozen fail-closed decision; no SciTLDR content exists locally.

- **Active use:** `use=none`, `status=PENDING-EXTERNAL`; active train / val / test rows `0 / 0 / 0`. No rows are loaded.
- **Dataset-level licence:** `UNKNOWN`; permit evaluation = `false`.
- **HF metadata snapshot:** dataset `allenai/scitldr`, revision `1d4bfe28051ac4074d22a938b913f303aa3402b0`, last modified `2023-01-25T14:43:42.000Z`, card licence `unknown`, configurations `AIC, Abstract, FullText`.
- **Published split rows (HF metadata only):** train `1992`, validation `619`, test `618` per configuration (identical across configurations: `true`); not active.
- **Proposed if cleared (not approved, not active):** target use `summarisation-eval`, train / val / test `5000 / 500 / 500`, seed `42`; effective capped counts under the rule are shown below (train `1992`, val `500`, test `500` for the first configuration).
- **Blocker:** Dataset-level licence is UNKNOWN (HF metadata license:unknown; the Apache-2.0 LICENSE covers repository code and does not establish rights to arXiv text or crowd-written summaries). M1-006 decision is use=none. A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol.

## Structure

The HF dataset exposes `3` configurations: `AIC, Abstract, FullText`. Documented features and published split counts from the pinned HF metadata snapshot:

| Configuration | Feature | Type |
|---|---|---|
| AIC | source | sequence<string> |
| AIC | source_labels | sequence<class_label: 0=0, 1=1> |
| AIC | rouge_scores | sequence<float32> |
| AIC | paper_id | string |
| AIC | ic | bool_ |
| AIC | target | sequence<string> |
| Abstract | source | sequence<string> |
| Abstract | source_labels | sequence<class_label: 0=non-oracle, 1=oracle> |
| Abstract | rouge_scores | sequence<float32> |
| Abstract | paper_id | string |
| Abstract | target | sequence<string> |
| FullText | source | sequence<string> |
| FullText | source_labels | sequence<class_label: 0=non-oracle, 1=oracle> |
| FullText | rouge_scores | sequence<float32> |
| FullText | paper_id | string |
| FullText | target | sequence<string> |

| Configuration | Published train | Published validation | Published test | Published total |
|---|---|---|---|---|
| AIC | 1992 | 619 | 618 | 3229 |
| Abstract | 1992 | 619 | 618 | 3229 |
| FullText | 1992 | 619 | 618 | 3229 |

## Fields

| Configuration | Field | Type |
|---|---|---|
| AIC | source | sequence<string> |
| AIC | source_labels | sequence<class_label: 0=0, 1=1> |
| AIC | rouge_scores | sequence<float32> |
| AIC | paper_id | string |
| AIC | ic | bool_ |
| AIC | target | sequence<string> |
| Abstract | source | sequence<string> |
| Abstract | source_labels | sequence<class_label: 0=non-oracle, 1=oracle> |
| Abstract | rouge_scores | sequence<float32> |
| Abstract | paper_id | string |
| Abstract | target | sequence<string> |
| FullText | source | sequence<string> |
| FullText | source_labels | sequence<class_label: 0=non-oracle, 1=oracle> |
| FullText | rouge_scores | sequence<float32> |
| FullText | paper_id | string |
| FullText | target | sequence<string> |

Feature types are read from the HF metadata `dataset_info` entries (table above). `source` appears in `AIC, Abstract, FullText` configuration(s); `source_labels` appears in `AIC, Abstract, FullText` configuration(s); `ic` appears in `AIC` configuration(s). Class-label values and scalar types are shown in the table exactly as reported by the metadata snapshot.

## Splits and counts actually used

| Dataset key | Display name | Active use | Status | Licence status | Licence permits use | Active train / val / test | Proposed use if cleared | Proposed train / val / test (NOT active) | Seed |
|---|---|---|---|---|---|---|---|---|---|
| scitldr | SciTLDR (HF allenai/scitldr) | none | PENDING-EXTERNAL | UNKNOWN | false | 0 / 0 / 0 | summarisation-eval | 5000 / 500 / 500 | 42 |

Active rows are **zero**: the licence gate denies use and no SciTLDR content was downloaded. Published HF split counts (metadata only) and the deterministic capped counts implied by the conditional rule if a human later clears the licence:

| Configuration | Published train | Capped train | Published validation | Capped val | Published test | Capped test |
|---|---|---|---|---|---|---|
| AIC | 1992 | 1992 | 619 | 500 | 618 | 500 |
| Abstract | 1992 | 1992 | 619 | 500 | 618 | 500 |
| FullText | 1992 | 1992 | 619 | 500 | 618 | 500 |

The capped columns are **not active sizes** and are not an approval. They apply `min(cap, published split count)` from the frozen selection rule; a new protocol revision would still be required before any row could be loaded.

## Licence and evidence

| Dataset key | Registry id | Licence SPDX | Permits evaluation | Evidence URL | Accessed | Commercial OK | Redistribution OK | Derivative OK | Target use | Target status |
|---|---|---|---|---|---|---|---|---|---|---|
| scitldr | scitldr | UNKNOWN | false | https://huggingface.co/datasets/allenai/scitldr | 2026-12-18 | null | null | null | none | PENDING-EXTERNAL |

- **scitldr registry notes (UNKNOWN, accessed 2026-12-18):** > UNKNOWN: Hugging Face API metadata (tags + cardData) reports license:unknown. The allenai/scitldr GitHub repository has an Apache-2.0 LICENSE (code), which does not clearly establish rights to the underlying arXiv paper text or crowd-written summaries. No local SciTLDR inspection report exists on agent/m0-m3; PENDING-EXTERNAL human licence review.

Code-repository evidence for `allenai/scitldr`: GitHub API status `200`, SPDX `Apache-2.0` (`Apache License 2.0`). The registry notes state that this code licence does not clearly establish rights to the underlying arXiv paper text or summaries; it is therefore not a data licence.

`results/M1-002/registry_check.json` records `permits.evaluation=false` for `scitldr`. No local SciTLDR inspection report or data file exists on this branch (`m1/data` files matching `*scitldr*`: `0`); licence review is PENDING-EXTERNAL.

## Collection and annotation notes

| Card metadata field | Value |
|---|---|
| pretty_name | SciTLDR |
| annotations_creators | no-annotation |
| language | en |
| language_creators | found |
| multilinguality | monolingual |
| size_categories | 1K<n<10K |
| source_datasets | original |
| task_categories | summarization |
| tags | scientific-documents-summarization |

- Metadata is an external HF API snapshot (`results/M1-002/hf_dataset_metadata.json`); it is not a local inspection of dataset rows.
- The frozen subset definition describes SciTLDR as a TL;DR summarisation dataset: SciTLDR TL;DR summarisation: source is paper abstract/text minus the target; target is the TL;DR summary (no TLDR target leaked into source).
- The registry notes describe the underlying summaries as crowd-written and note that the code licence does not establish rights to them.
- No dataset content was downloaded, parsed or committed; the M1_AUDIT records that no local SciTLDR inspection report exists on `agent/m0-m3`.

## Known biases

- Targets are very short TL;DR summaries rather than full abstracts; scores on this style may not transfer to full-abstract summarisation.
- `source` and `target` are sequence fields, so a paper can have multiple reference TL;DRs; aggregation must respect that grouping.
- The `3` configurations (`AIC, Abstract, FullText`) expose different amounts of source context, so cross-configuration comparisons are not like-for-like.
- English scientific-paper domain and HF metadata only; no local quality, duplication or leakage audit was performed.
- Dataset-level licence is UNKNOWN and code rights do not cover the text or crowd-written summaries; no reuse is permitted.

## Preprocessing we applied

No content preprocessing was applied because active rows are zero and no content is present. Frozen planned preprocessing and selection rules:

- **Preprocessing:** Remove target TL;DR from input; normalise whitespace; assert target 8-gram leak check.
- **Selection if cleared:** No rows may be loaded while licence_permits_use is false. If a human clears the licence in m1/data/licence_registry.yaml, a new protocol revision must activate the deterministic seed-42 hash-ranked subsample from the official train/validation/test splits, capped at train 5,000 / val 500 / test 500 (if an official split has fewer rows than its cap, use the whole official split and record the actual count); ordering key sha256(f"{seed}:scitldr:{split}:{stable_id}"), canonical-JSON tie-break.

## Version and hashes

| Item | Value |
|---|---|
| HF dataset id | allenai/scitldr |
| HF revision SHA | 1d4bfe28051ac4074d22a938b913f303aa3402b0 |
| HF lastModified | 2023-01-25T14:43:42.000Z |
| HF card licence | unknown |
| Targets config SHA-256 | 42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad |
| Licence registry SHA-256 | 96017e6fcc2e8d02532755271daa67ecd083681ee4bd7d183225100555653b76 |

Tracked evidence files and hashes computed by the generator:

| Evidence file | SHA-256 | Bytes |
|---|---|---|
| `config/m3/targets.yaml` | 42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad | 41975 |
| `m1/data/licence_registry.yaml` | 96017e6fcc2e8d02532755271daa67ecd083681ee4bd7d183225100555653b76 | 8796 |
| `results/M1-002/hf_dataset_metadata.json` | 7dfd9bf93bf6fb5f46175d41a57d04df418b1d61adc8361c760d8c925d619298 | 11782 |
| `results/M1-002/registry_check.json` | d6ae8c36ae6b91fd7c326bc6a2c1337048493519fb48b14a83ec73bc91505817 | 4890 |
| `results/M1-002/github_license_checks.json` | 37a83fdd3f4356949b4c9591d626775bc0db0176658f2154342060fd5ef13850 | 1443 |
| `m1/reports/DATASET_DECISIONS.md` | 992535e6aa6616f75e42265e7b40923741b22329fed2b0eed950d2af492835b5 | 17437 |
| `m1/reports/M1_AUDIT.md` | e140f935aecb19d648fc69dd7b8b289f4b969e775574d87cd8b83ab64ac7f2aa | 27221 |

## Limitations and unresolved issues

- **scitldr blocker:** Dataset-level licence is UNKNOWN (HF metadata license:unknown; the Apache-2.0 LICENSE covers repository code and does not establish rights to arXiv text or crowd-written summaries).  M1-006 decision is use=none. A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol.

- Dataset-level licence is UNKNOWN and review is PENDING-EXTERNAL; use is `none` with active size zero. A human must record a known licence in `m1/data/licence_registry.yaml` before any download, training or evaluation.
- No local SciTLDR inspection/data exists on this branch; published counts and feature types are external HF metadata only and could change if the pinned revision changes.
- Conditional 5000/500/500 caps are proposals only; capped counts under the frozen rule are shown under **Splits and counts actually used** and are not active sizes; any row would be loaded only after licence clearance and a new protocol revision.
- No approval of conditional sizes, checkpoints, targets or compute is claimed (Q-09/Q-06b/Q-10 remain external human decisions).
