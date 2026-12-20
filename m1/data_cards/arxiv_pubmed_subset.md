# Data card — arXiv / PubMed long-summarisation subset

**Card:** `arxiv_pubmed_subset.md`  
**Generator:** `m1/scripts/make_data_cards.py` (deterministic; do not edit by hand). Regenerate with `python m1/scripts/make_data_cards.py`; verify with `python m1/scripts/make_data_cards.py --check`.  
**Protocol:** `protocol-m1-v1` / `m1-v1` (status `FROZEN`, frozen on `2026-12-20`)  
**Targets:** `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`

All counts, hashes, dates and split sizes in this card are computed by the generator from tracked sources listed under **Version and hashes**. No team or guide approval is claimed.

## Summary

This card covers the `2` configurations (`arxiv, pubmed`) of the Hugging Face dataset `armanc/scientific_papers` used as the long-document scientific summarisation source in the official M1 plan. The input is the paper body with its abstract removed and the target is the paper abstract.

- **Active use:** `use=none`, `status=PENDING-EXTERNAL` for all `2` configurations; active train / val / test rows are `0 / 0 / 0` (`arxiv`) and `0 / 0 / 0` (`pubmed`). No dataset rows were downloaded or loaded.
- **Dataset-level licence:** `UNKNOWN` and `UNKNOWN`; permit evaluation = `false` for both in the M1-002 registry.
- **HF metadata snapshot:** dataset `armanc/scientific_papers`, revision `ebf46851f7c2d994773a7076a472deeeb434361c`, last modified `2024-01-18T11:15:30.000Z`, card licence `unknown`, published split rows total `349128` across all configurations (HF metadata only; not an active size).
- **Proposed if cleared (not approved, not active):** `arxiv` target use `summarisation-eval`, train / val / test `5000 / 500 / 500`, seed `42`; `pubmed` target use `summarisation-eval`, train / val / test `5000 / 500 / 500`, seed `42`.
- **Blocker:** Dataset-level licence is UNKNOWN (HF metadata license:unknown; the Apache-2.0 LICENSE covers code, not article texts). M1-006 decision is use=none. A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol. The same dataset-level licence blocker applies to `pubmed` with article-specific terms (see below).

## Structure

The repository exposes `2` configurations of the same HF dataset. Each configuration contains its documented text features below (`6` feature rows in total); split counts are the published HF metadata values (`num_examples`) and are not locally verified row counts.

| Configuration | Published train | Published validation | Published test | Total |
|---|---|---|---|---|
| arxiv | 203037 | 6436 | 6440 | 215913 |
| pubmed | 119924 | 6633 | 6658 | 133215 |
| all configurations | 322961 | 13069 | 13098 | 349128 |

| Configuration | Feature | Type |
|---|---|---|
| arxiv | article | string |
| arxiv | abstract | string |
| arxiv | section_names | string |
| pubmed | article | string |
| pubmed | abstract | string |
| pubmed | section_names | string |

## Fields

| Configuration | Field | Type | Role |
|---|---|---|---|
| arxiv | article | string | source: paper body; planned preprocessing removes the abstract |
| arxiv | abstract | string | target: paper abstract |
| arxiv | section_names | string | section heading metadata |
| pubmed | article | string | source: paper body; planned preprocessing removes the abstract |
| pubmed | abstract | string | target: paper abstract |
| pubmed | section_names | string | section heading metadata |

Field names and types come from the HF metadata snapshot (`results/M1-002/hf_dataset_metadata.json`); roles follow the frozen subset definition in `config/m3/targets.yaml`.

## Splits and counts actually used

| Dataset key | Display name | Active use | Status | Licence status | Licence permits use | Active train / val / test | Proposed use if cleared | Proposed train / val / test (NOT active) | Seed |
|---|---|---|---|---|---|---|---|---|---|
| arxiv | arXiv long-summarisation subset (scientific_papers arXiv configuration) | none | PENDING-EXTERNAL | UNKNOWN | false | 0 / 0 / 0 | summarisation-eval | 5000 / 500 / 500 | 42 |
| pubmed | PubMed long-summarisation subset (scientific_papers PubMed configuration) | none | PENDING-EXTERNAL | UNKNOWN | false | 0 / 0 / 0 | summarisation-eval | 5000 / 500 / 500 | 42 |

Active rows are **zero** for both configurations because `licence_permits_use=false`. The conditional proposals in the last columns are planning values only; they are not approved and not active, and a new protocol revision is required before activation.

Published HF metadata split counts (not active, not inspected locally):

| Configuration | Published train | Published validation | Published test | Published total |
|---|---|---|---|---|
| arxiv | 203037 | 6436 | 6440 | 215913 |
| pubmed | 119924 | 6633 | 6658 | 133215 |
| all configurations | 322961 | 13069 | 13098 | 349128 |

### Read-only legacy M1.1 pilot (not a licence clearance)

Counts below are computed from the tracked read-only file `Gnana Prasuna/reference/batch_license_results.csv`. They record the earlier M1.1 pilot and do not license any dataset use.

| Legacy dataset label | Pilot rows | Status counts | Final permission decision counts | Rights strings |
|---|---|---|---|---|
| PubMed | 5 | pending_review: 5 | not_determined: 5 | Copyright: © 2017 Indian Journal of Psychological Medicine This is an open access article distributed under the terms of the Creative Commons Attribution-NonCommercial-ShareAlike 3.0 License, which allows others to remix, tweak, and build upon the work non-commercially, as long as the author is credited and the new creations are licensed under the identical terms. \| http://creativecommons.org/licenses/by-nc-sa/3.0 \| https://creativecommons.org/licenses/by-nc-sa/3.0/: 1; Copyright: © Journal of Research in Medical Sciences This is an open-access article distributed under the terms of the Creative Commons Attribution-Noncommercial-Share Alike 3.0 Unported, which permits unrestricted use, distribution, and reproduction in any medium, provided the original work is properly cited. \| http://creativecommons.org/licenses/by-nc-sa/3.0 \| https://creativecommons.org/licenses/by-nc-sa/3.0/: 1; © 2013 Abdel-Razeq et al, publisher and licensee Dove Medical Press Ltd This is an Open Access article which permits unrestricted noncommercial use, provided the original work is properly cited.: 1; © 2013 by the authors; licensee MDPI, Basel, Switzerland. This article is an open access article distributed under the terms and conditions of the Creative Commons Attribution license (http://creativecommons.org/licenses/by/3.0/). \| http://creativecommons.org/licenses/by/3.0/ \| https://creativecommons.org/licenses/by/3.0/: 1; © 2014 The Authors This is an open access article under the CC BY-NC-ND license (http://creativecommons.org/licenses/by-nc-nd/3.0/). \| http://creativecommons.org/licenses/by-nc-nd/3.0/ \| https://creativecommons.org/licenses/by-nc-nd/3.0/: 1 |
| arXiv | 5 | excluded_unclear: 3; pending_review: 2 | (blank): 5 | http://arxiv.org/licenses/nonexclusive-distrib/1.0/: 3; https://arxiv.org/licenses/assumed-1991-2003/license.html: 2 |

Legacy pilot row total: `10`. Registry evidence for `arxiv` and `pubmed` remains `UNKNOWN`; the M1-006 decision is `use=none`.

## Licence and evidence

| Dataset key | Registry id | Licence SPDX | Permits evaluation | Evidence URL | Accessed | Commercial OK | Redistribution OK | Derivative OK | Target use | Target status |
|---|---|---|---|---|---|---|---|---|---|---|
| arxiv | arxiv | UNKNOWN | false | https://huggingface.co/datasets/armanc/scientific_papers | 2026-12-18 | null | null | null | none | PENDING-EXTERNAL |
| pubmed | pubmed | UNKNOWN | false | https://huggingface.co/datasets/armanc/scientific_papers | 2026-12-18 | null | null | null | none | PENDING-EXTERNAL |

- **arxiv registry notes (UNKNOWN, accessed 2026-12-18):** > UNKNOWN at dataset level: Hugging Face metadata reports license:unknown. The original armancohan/long-summarization GitHub repository has an Apache-2.0 LICENSE, but that covers code, not the article texts. Each arXiv paper has its own licence; the five-record M1.1 pilot found 3 excluded_unclear and 2 pending_review (M1_1_DATASET_AND_LICENSING_REPORT.md). Use only per-paper cleared records (see M1-003/M1-004 and corpus manifest).
- **pubmed registry notes (UNKNOWN, accessed 2026-12-18):** > UNKNOWN at dataset level: Hugging Face metadata reports license:unknown. PubMed Central articles carry article-specific copyright/licence terms (M1.1 pilot: CC BY-NC-SA 3.0, CC BY 3.0, CC BY-NC-ND 3.0, and Dove non-commercial terms; all five remained not_determined in batch_license_results.csv). No blanket permission for text mining, training, or redistribution is established; use only per-article cleared records with compliance review.

Code-repository evidence for `armancohan/long-summarization`: GitHub API status `200`, SPDX `Apache-2.0` (`Apache License 2.0`). This licence covers repository code and is **not** a licence for the article texts (recorded in the registry notes).

`results/M1-002/registry_check.json` records `permits.evaluation=false` for every UNKNOWN registry entry; `arxiv` and `pubmed` are in the UNKNOWN list. Checked: `true`.

## Collection and annotation notes

| Card metadata field | Value |
|---|---|
| pretty_name | ScientificPapers |
| annotations_creators | found |
| language | en |
| language_creators | found |
| multilinguality | monolingual |
| size_categories | 100K<n<1M |
| source_datasets | original |
| task_categories | summarization |
| tags | abstractive-summarization |

- The read-only legacy report `Gnana Prasuna/reference/M1_1_DATASET_AND_LICENSING_REPORT.md` describes the arXiv configuration as computer-science/mathematics-related papers and `pubmed` as biomedical papers, and publishes split totals; those figures are not independently verified here.
- The M1.1 pilot (`Gnana Prasuna/reference/batch_license_results.csv`) covers `10` rows across `2` legacy labels; the registry notes report article-specific terms and unresolved permissions. None of it clears the dataset-level licence.
- No paper text, PDF or dataset content was downloaded or committed by M1 for these configurations; only HF API metadata and read-only legacy audit records exist.

## Known biases

- Domain skew: the `arxiv` configuration covers computer science/mathematics-related papers and `pubmed` covers biomedical papers (source: read-only M1.1 report and configuration names); neither is a representative sample of all scholarly fields.
- Target style: the target is the authors' abstract, not an independently written reference summary, so abstractive-summarisation metrics measure similarity to an author abstract and may reward copying abstract-like sentences.
- Published counts are second-hand HF metadata; no local record-level validation, deduplication or leakage audit was performed because no content is loaded.
- Rights vary per paper/config; the dataset-level licence is UNKNOWN and no blanket training, evaluation or redistribution permission exists.
- Planned preprocessing (abstract removal, sentinel stripping, whitespace normalisation, 8-gram leak check) has not been run on content; any future activation must execute it and re-audit.

## Preprocessing we applied

No content preprocessing was applied in this card because active rows are zero and the licence gate is closed. Frozen planned preprocessing and selection rules:

- **arxiv preprocessing:** Remove abstract from input; strip <S>/</S>; normalise whitespace; assert 8-gram leak check.
- **arxiv selection if cleared:** No rows may be loaded while licence_permits_use is false. If a human clears the licence in m1/data/licence_registry.yaml, a new protocol revision must activate the pre-registered deterministic hash-ranked subsample from the official train/validation/test splits (seed 42): order rows by sha256(f"{seed}:arxiv:{split}:{stable_id}") ascending, tie-break by canonical JSON row, take train 5,000 / val 500 / test 500. Never tune on test.
- **pubmed preprocessing:** Remove abstract from input; strip <S>/</S>; normalise whitespace; assert 8-gram leak check.
- **pubmed selection if cleared:** No rows may be loaded while licence_permits_use is false. If a human clears the licence in m1/data/licence_registry.yaml, a new protocol revision must activate the pre-registered deterministic hash-ranked subsample from the official train/validation/test splits (seed 42): order rows by sha256(f"{seed}:pubmed:{split}:{stable_id}") ascending, tie-break by canonical JSON row, take train 5,000 / val 500 / test 500. Never tune on test.

## Version and hashes

| Item | Value |
|---|---|
| HF dataset id | armanc/scientific_papers |
| HF revision SHA | ebf46851f7c2d994773a7076a472deeeb434361c |
| HF lastModified | 2024-01-18T11:15:30.000Z |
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
| `Gnana Prasuna/reference/batch_license_results.csv` | 5a22dd271a9ed62f8d74c5006cfc35c120fcca5bef4244a7cc2bb2918cf391a0 | 7424 |
| `Gnana Prasuna/reference/M1_1_DATASET_AND_LICENSING_REPORT.md` | d0331e7f265c31f4101571d5d8a40edf203a9de17992c5b1f52d20246dee1c92 | 3986 |
| `m1/reports/DATASET_DECISIONS.md` | 992535e6aa6616f75e42265e7b40923741b22329fed2b0eed950d2af492835b5 | 17437 |
| `m1/reports/M1_AUDIT.md` | e140f935aecb19d648fc69dd7b8b289f4b969e775574d87cd8b83ab64ac7f2aa | 27221 |

## Limitations and unresolved issues

- **arxiv blocker:** Dataset-level licence is UNKNOWN (HF metadata license:unknown; the Apache-2.0 LICENSE covers code, not article texts).  M1-006 decision is use=none.  A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol.
- **pubmed blocker:** Dataset-level licence is UNKNOWN (HF metadata license:unknown; PubMed Central articles carry article-specific terms and the M1.1 pilot left all five records not_determined).  M1-006 decision is use=none.  A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol.

- Dataset-level licence is UNKNOWN; use is `none` and active sizes are zero. A human must record a known licence permitting the intended use in `m1/data/licence_registry.yaml`; the agent must not guess.
- No download, training or evaluation is allowed until the licence is cleared and a new protocol revision activates the conditional proposal.
- Published counts and schema are HF metadata only and could drift if the dataset revision changes; the pinned revision SHA above is the reference.
- The separately frozen per-paper OK seed corpus (`m1/data/corpus_manifest.csv`) is not part of these configurations and does not activate them.
- No approval of conditional sizes, checkpoints or compute is claimed (Q-09/Q-06b/Q-10 remain external human decisions).
