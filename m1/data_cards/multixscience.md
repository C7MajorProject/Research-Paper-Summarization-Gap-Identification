# Data card — Multi-XScience dense_max

**Card:** `multixscience.md`  
**Generator:** `m1/scripts/make_data_cards.py` (deterministic; do not edit by hand). Regenerate with `python m1/scripts/make_data_cards.py`; verify with `python m1/scripts/make_data_cards.py --check`.  
**Protocol:** `protocol-m1-v1` / `m1-v1` (status `FROZEN`, frozen on `2026-12-20`)  
**Targets:** `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`

All counts, hashes, dates and split sizes in this card are computed by the generator from tracked sources listed under **Version and hashes**. No team or guide approval is claimed.

## Summary

Multi-XScience (`allenai/multixscience_dense_max`) is the HF dense-retriever variant of Multi-XScience included in the official M1 dataset list. It is not cleared for use and no content is loaded or downloaded.

- **Active use:** `use=none`, `status=PENDING-EXTERNAL`; active train / val / test rows `0 / 0 / 0`.
- **Dataset-level licence:** `UNKNOWN`; permit evaluation = `false`.
- **HF metadata snapshot:** dataset `allenai/multixscience_dense_max`, revision `57f48b4b46a374aee6cb0ce84a56ab63fcc42f3d`, last modified `2022-11-18T19:56:15.000Z`, all-split row total `40528`, documented columns `5`; metadata licence `unknown` / API card licence `unknown` / tags `license:unknown`.
- **Proposed if cleared (not approved, not active):** target use `summarisation-eval`, train / val / test `5000 / 500 / 500`, seed `42`.
- **Blocker:** Dataset-level licence is UNKNOWN (HF card license:unknown conflicts with the MIT code licence for yaolu/Multi-XScience; third-party paper abstracts are not cleared). M1-006 decision is use=none. A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol.

## Structure

The pinned HF metadata describes the dense-max variant as follows (`results/M1-001/external_checks.json`, fetched `2026-12-18`):

> This is a copy of the Multi-XScience dataset, except the input source documents of its test split have been replaced by a dense retriever. The retrieval pipeline used:
>
> query: The related_work field of each example
> corpus: The union of all documents in the train, validation and test splits
> retriever: facebook/contriever-msmarco via PyTerrier with default settings
> top-k strategy: "max", i.e. the number of documents retrieved, k, is set as the maximum number of documents seen across examples in… See the full description on the dataset page: https://huggingface.co/datasets/allenai/multixscience_dense_max.

Published HF size metadata (`results/M1-001/external_checks.json`):

| Split | Rows | Columns |
|---|---|---|
| train | 30369 | 5 |
| validation | 5066 | 5 |
| test | 5093 | 5 |

| Item | Value |
|---|---|
| Config | default |
| Total rows | 40528 |
| Columns | 5 |
| Parquet bytes | 153945972 |
| Memory bytes | 346170940 |
| Metadata fetched (date) | 2026-12-18 |

## Fields

| Field | Documented meaning |
|---|---|
| aid | Main research article identifier. |
| mid | Microsoft Academic Graph identifier. |
| abstract | Main research paper abstract (input). |
| related_work | Target related-work paragraph (output). |
| ref_abstract | Referenced-paper metadata and abstracts (cited-paper inputs). |

Nested fields of `ref_abstract`:

| Nested field | Documented meaning |
|---|---|
| cite_N | Citation labels. |
| mid | Referenced paper identifiers. |
| abstract | Referenced paper abstracts. |

The documented column count (`5` from HF metadata) equals the number of top-level fields listed above (`5`). Field meanings follow the read-only legacy inspection report `Gnana Prasuna/reference/M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md` and the frozen subset definition; no local row was inspected for this card.

## Splits and counts actually used

| Dataset key | Display name | Active use | Status | Licence status | Licence permits use | Active train / val / test | Proposed use if cleared | Proposed train / val / test (NOT active) | Seed |
|---|---|---|---|---|---|---|---|---|---|
| multixscience | Multi-XScience dense_max (HF allenai/multixscience_dense_max) | none | PENDING-EXTERNAL | UNKNOWN | false | 0 / 0 / 0 | summarisation-eval | 5000 / 500 / 500 | 42 |

Active rows are **zero** because the licence gate is closed. Published HF metadata rows (not active, not locally downloaded):

| Split | Published rows | Columns |
|---|---|---|
| train | 30369 | 5 |
| validation | 5066 | 5 |
| test | 5093 | 5 |

The conditional proposal is planning-only and **not approved or active**; activation requires a human licence update and a new protocol revision.

## Licence and evidence

| Dataset key | Registry id | Licence SPDX | Permits evaluation | Evidence URL | Accessed | Commercial OK | Redistribution OK | Derivative OK | Target use | Target status |
|---|---|---|---|---|---|---|---|---|---|---|
| multixscience | multixscience | UNKNOWN | false | https://huggingface.co/datasets/allenai/multixscience_dense_max | 2026-12-18 | null | null | null | none | PENDING-EXTERNAL |

- **multixscience registry notes (UNKNOWN, accessed 2026-12-18):** > UNKNOWN: Hugging Face metadata reports license:unknown (reconfirmed 2026-12-18 in results/M1-001/external_checks.json and results/M1-002/). The yaolu/Multi-XScience GitHub repository LICENSE is MIT (code; checked via GitHub API 2026-12-19), but the HF card conflicts and the dataset contains third-party paper abstracts. PENDING-EXTERNAL human confirmation before any dataset download, redistribution, or mandatory evaluation use.

Code-repository evidence for `yaolu/Multi-XScience`: GitHub API status `200`, SPDX `MIT` (`MIT License`), checked at `https://api.github.com/repos/yaolu/Multi-XScience/license`. The code licence covers the repository code; the registry records that third-party paper abstracts and the HF card licence conflict remain unresolved and do not clear the dataset.

`results/M1-002/registry_check.json` records `permits.evaluation=false` for `multixscience`, and `results/M1-001/external_checks.json` records the HF `license:unknown` tag. No dataset content was downloaded.

## Collection and annotation notes

- The read-only legacy report `Gnana Prasuna/reference/M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md` records a streaming inspection of the `3` published splits and the `5` fields; no full dataset archive was downloaded. Those legacy statements are not a local M1-003/M1-006 licence clearance.
- The pinned HF card states that this copy replaces the test-split input source documents using a dense retriever (`facebook/contriever-msmarco` via PyTerrier with default settings); see the quoted API description under **Structure**.
- The source fields are abstracts only, not full paper bodies; `related_work` is the target paragraph and `ref_abstract` holds cited-paper metadata/abstracts.
- No M1 content files, PDFs or dataset archives are committed; only external metadata and read-only legacy notes exist.

## Known biases

- Dense-max modifies the test split inputs with a retriever, so the test input distribution differs from the original Multi-XScience test split and from the train/validation inputs; results are not directly comparable to the original dataset.
- Inputs are abstracts plus cited-paper abstracts and targets are related-work paragraphs; this is multi-document abstract-based summarisation, not full-paper summarisation.
- Citation labels and third-party abstracts introduce citation-graph and source-rights biases; abstracts are not representative of full paper content.
- English-only metadata and unknown dataset-level rights; no local content, deduplication or leakage audit was performed.
- Published row/column counts are external metadata snapshots and may drift if the pinned HF revision changes.

## Preprocessing we applied

No content preprocessing was applied because active rows are zero and no content is loaded. Frozen planned preprocessing and selection rules:

- **Preprocessing:** Source = abstract + cited abstracts with citation markers stripped; remove related_work target from source; normalise whitespace; 8-gram leak check.
- **Selection if cleared:** No rows may be loaded while licence_permits_use is false. If a human clears the licence in m1/data/licence_registry.yaml, a new protocol revision must activate the deterministic seed-42 hash-ranked subsample from the official train/validation/test splits (published counts 30,369 / 5,066 / 5,093 verified in results/M1-001/external_checks.json), capped at train 5,000 / val 500 / test 500; ordering key sha256(f"{seed}:multixscience:{split}:{stable_id}") with canonical-JSON tie-break.

## Version and hashes

| Item | Value |
|---|---|
| HF dataset id | allenai/multixscience_dense_max |
| HF revision SHA | 57f48b4b46a374aee6cb0ce84a56ab63fcc42f3d |
| HF lastModified | 2022-11-18T19:56:15.000Z |
| HF metadata licence | unknown |
| API card licence | unknown |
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
| `results/M1-001/external_checks.json` | f8810f54021eb9ab2706a828dbed408f4e0b7098407e6fafa9c71b04ceeb1666 | 4384 |
| `Gnana Prasuna/reference/M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md` | 8a496e5bd1fa0a6830636773e8e1f61b644eb5e7bd75fadd109b102382490ed3 | 2438 |
| `m1/reports/DATASET_DECISIONS.md` | 992535e6aa6616f75e42265e7b40923741b22329fed2b0eed950d2af492835b5 | 17437 |

## Limitations and unresolved issues

- **multixscience blocker:** Dataset-level licence is UNKNOWN (HF card license:unknown conflicts with the MIT code licence for yaolu/Multi-XScience; third-party paper abstracts are not cleared).  M1-006 decision is use=none.  A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download, training or evaluation; no content has been downloaded by this protocol.

- Dataset-level licence is UNKNOWN; use is `none` and active sizes are zero. A human must record a known licence permitting the intended use in `m1/data/licence_registry.yaml`; no licence is guessed from the MIT code licence.
- No download, training or evaluation is allowed until clearance and a new protocol revision; the conditional proposal is not active and not approved.
- HF metadata reports `5` columns but nested `ref_abstract` structure and field semantics are documented only by the legacy inspection report; no local sample verification exists.
- No approval of conditional sizes, checkpoints, targets or compute is claimed (Q-09/Q-06b/Q-10 remain external human decisions).
