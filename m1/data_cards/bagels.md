# Data card — BAGELS limitation-generation dataset

**Card:** `bagels.md`  
**Generator:** `m1/scripts/make_data_cards.py` (deterministic; do not edit by hand). Regenerate with `python m1/scripts/make_data_cards.py`; verify with `python m1/scripts/make_data_cards.py --check`.  
**Protocol:** `protocol-m1-v1` / `m1-v1` (status `FROZEN`, frozen on `2026-12-20`)  
**Targets:** `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`

All counts, hashes, dates and split sizes in this card are computed by the generator from tracked sources listed under **Version and hashes**. No team or guide approval is claimed.

## Summary

BAGELS (`IbrahimAlAzhar/limitation-generation-dataset-bagels`) is a limitation extraction/generation dataset listed for gap/limitation evaluation. Its dataset-level licence is UNKNOWN, the loader fails closed, and only a content-free ID-level split manifest is tracked.

- **Active use:** `use=none`, `status=PENDING-EXTERNAL`; active train / val / test rows `0 / 0 / 0`.
- **Dataset-level licence:** `UNKNOWN` (`PENDING-EXTERNAL`); permit evaluation = `false`.
- **HF metadata snapshot:** dataset `IbrahimAlAzhar/limitation-generation-dataset-bagels`, revision `cf1c39780540695b86e20950fdcdc465e01fe496`, last modified `2025-09-22T02:05:12.000Z`, HF card licence `other` (no terms supplied).
- **ID-only manifest:** `m1/data/bagels_split_manifest.csv` has `13986` rows, `13986` unique item IDs, `1666235` bytes, SHA-256 `358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358`; splits `dev=6993`, `test=6993`. No JSON/text content is tracked or downloaded.
- **Loader gate:** blocked=`true`, error `DatasetLicenceError`.
- **Proposed if cleared (not approved, not active):** target use `gap-eval`, train / val / test `0 / 6993 / 6993`, seed `42`.
- **Blocker:** Dataset licence is UNKNOWN/PENDING-EXTERNAL (HF license:other with no terms; no dataset licence in the BAGELS paper; GitHub LICENSE API 404). M1-006 decision is use=none and the loader fails closed; no content has been downloaded. Only the ID-level manifest is present. A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download/use; keep BAGELS fail-closed until resolved.

## Structure

The HF repository listing recorded in `results/M1-007/bagels_split_summary.json` contains `13988` files: root files `.gitattributes`, `README.md` plus JSON items in `8` folders. Folder counts and manifest split totals computed directly from the tracked CSV:

| Folder | Manifest dev | Manifest test | Manifest total |
|---|---|---|---|
| ACL_23_no_limitation | 209 | 246 | 455 |
| ACL_23_with_limitation | 1258 | 1299 | 2557 |
| ACL_24_no_limitation | 144 | 143 | 287 |
| ACL_24_with_limitation | 1195 | 1245 | 2440 |
| NeurIPS_with_cited | 209 | 195 | 404 |
| Neurips_21_22_Limitation_OpenReview | 1446 | 1384 | 2830 |
| Neurips_21_22_no_openreview | 2147 | 2092 | 4239 |
| peerj_json_files | 385 | 389 | 774 |

| Manifest property | Value |
|---|---|
| Rows | 13986 |
| Unique item IDs | 13986 |
| Manifest bytes | 1666235 |
| Manifest SHA-256 | 358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358 |
| Fields | item_id, folder, split, seed, source_revision |
| Seeds | 42 |
| Source revisions | cf1c39780540695b86e20950fdcdc465e01fe496 |
| Split counts (dev / test) | 6993 / 6993 |
| Content downloaded | false |

## Fields

The tracked manifest is ID-only and contains exactly these fields:

| Manifest field | Meaning |
|---|---|
| item_id | Source JSON item path/identifier from the HF repository listing; ID only, no text. |
| folder | HF repository folder that contained the JSON item. |
| split | Frozen deterministic dev/test assignment (seed recorded in the `seed` column). |
| seed | Split seed recorded on every row. |
| source_revision | Pinned Hugging Face dataset revision SHA. |

No text/content fields exist in the tracked manifest. The read-only legacy report `Gnana Prasuna/reference/BAGELS_INSPECTION_REPORT.md` reports having observed content fields such as `Title`, `abstractText`, `Limitation`, `Reviewer Comment`, `Reviewer Summary`, `Introduction`, `Related Work`, `Results / Evaluation`, `Conclusion`, `Cited in`, `Cited By`; these were not loaded or re-validated here. The frozen subset definition records Author Limitation / Reviewer Comment task views, not canonical gap-category labels; any later use must map gap labels by content per `m1/LABEL_MAPPING.md`, leaving ambiguous items `null`.

## Splits and counts actually used

| Dataset key | Display name | Active use | Status | Licence status | Licence permits use | Active train / val / test | Proposed use if cleared | Proposed train / val / test (NOT active) | Seed |
|---|---|---|---|---|---|---|---|---|---|
| bagels | BAGELS limitation-generation dataset | none | PENDING-EXTERNAL | UNKNOWN | false | 0 / 0 / 0 | gap-eval | 0 / 6993 / 6993 | 42 |

Active rows are **zero** because the licence gate fails closed. The frozen ID-only manifest fixes `13986` IDs into dev `6993` and test `6993` by deterministic hash-ranked alternating assignment (seed `42`). These IDs are **not active** and carry no content; the proposed gap-eval split becomes usable only after a human records a licence and a new protocol revision activates it.

## Licence and evidence

| Dataset key | Registry id | Licence SPDX | Permits evaluation | Evidence URL | Accessed | Commercial OK | Redistribution OK | Derivative OK | Target use | Target status |
|---|---|---|---|---|---|---|---|---|---|---|
| bagels | bagels | UNKNOWN | false | https://huggingface.co/datasets/IbrahimAlAzhar/limitation-generation-dataset-bagels | 2026-12-18 | null | null | null | none | PENDING-EXTERNAL |

- **bagels registry notes (UNKNOWN, accessed 2026-12-18):** > UNKNOWN / PENDING-EXTERNAL: HF metadata is license:other with no terms, the BAGELS paper (Findings EMNLP 2025, arXiv:2505.18207v2) states no dataset licence, and GitHub API /repos/IbrahimAlAzhar/BAGELS_Limitation_Gen/license returned 404 (checked 2026-12-19). Source-paper and OpenReview comment rights may vary. Do not download/redistribute or use as a mandatory evaluation set until written clarification is recorded here by a human.

Code-repository evidence for `IbrahimAlAzhar/BAGELS_Limitation_Gen`: GitHub API status `404` (`Not Found`), so no repository licence was found. The HF card reports licence `other` with no terms, and the registry notes record no dataset licence in the BAGELS paper. No content was downloaded or committed.

`results/M1-002/registry_check.json` records `permits.evaluation=false` for `bagels` (checked: `true`); `results/M1-007/bagels_split_summary.json` records the fail-closed loader gate and `content_downloaded=false`. Loader decision: PENDING-EXTERNAL: BAGELS cannot supply limitation text until a human records an established licence permitting the intended use in m1/data/licence_registry.yaml. No content was downloaded; only the ID-level split manifest is committed.

## Collection and annotation notes

| Card metadata field | Value |
|---|---|
| pretty_name | Limitation_dataset_BAGELS |
| task_categories | text-generation |
| language | en |
| size_categories | 10K<n<100K |
| tags | limitations, peer-review |

- Repository listing and folder counts were read from the HF tree API by M1-007; only IDs, folders, split, seed and revision were written to the tracked manifest.
- The read-only legacy report describes a small pilot inspection and warns that some records in `with_limitation` folders have empty limitation fields, some limitation fields contain questionnaire responses or generic text, and duplicate checking remains pending. Those statements were not re-validated because no content is loaded.
- Folders span `8` distinct venue/review-source slices (see the computed folder table above); each folder is a distinct source slice, not a homogeneous annotation population.
- The manifest contains no text, abstract, limitation statement or reviewer comment; no content-file directory exists under `m1/data` for BAGELS.

## Known biases

- JSON file counts are not confirmed unique-paper counts; duplicate papers across folders or records remain possible and were not resolved without downloading content.
- Folder composition is imbalanced and heterogeneous (venue/year and review-source differences); folder-specific annotation conventions may bias limitation style.
- Legacy pilot warnings of empty limitation fields and noisy/questionnaire-like entries indicate annotation noise requiring cleaning before use.
- Reviewer Comment/Author Limitation views are not the project's canonical gap categories; mapping is content-dependent, lossy and leaves ambiguous items `null`.
- Rights of source papers and OpenReview comments vary; no dataset-level licence is established.

## Preprocessing we applied

No content preprocessing was applied because no content is downloaded and the licence gate is closed. Planned preprocessing if a human later clears the licence:

- **Preprocessing:** If later cleared: normalise Title/abstractText/Limitation/Reviewer Comment; map gap labels by content only per m1/LABEL_MAPPING.md; leave mapped_label null when ambiguous.
- **Selection if cleared:** No content may be loaded while licence_permits_use is false; the loader raises DatasetLicenceError. The ID-only split was fixed by hash-ranked alternating assignment seed 42 per folder (13,986 IDs: dev 6,993 / test 6,993). If a human clears the licence, a new protocol revision may activate the already-frozen manifest as gap-eval only; never train summarisers on BAGELS.

## Version and hashes

| Item | Value |
|---|---|
| HF dataset id | IbrahimAlAzhar/limitation-generation-dataset-bagels |
| HF revision SHA | cf1c39780540695b86e20950fdcdc465e01fe496 |
| HF lastModified | 2025-09-22T02:05:12.000Z |
| HF card licence | other |
| Manifest SHA-256 | 358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358 |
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
| `m1/data/bagels_split_manifest.csv` | 358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358 | 1666235 |
| `results/M1-007/bagels_split_summary.json` | 599f23ea752a5e7246f0ee0a4aab670f881e875f12220017ba23cfd0fae512cf | 2613 |
| `Gnana Prasuna/reference/BAGELS_INSPECTION_REPORT.md` | 159cfae6f8ca6ab1c2d4a05ab522b5de3787810f044d06cc90514175f121cb64 | 3659 |
| `m1/reports/M1_007_GAP_EVAL_DECISION.md` | bcd292112ff2890123b228dd70c540c9985964749b98dc12e3841f78f6d42e74 | 6297 |
| `m1/reports/DATASET_DECISIONS.md` | 992535e6aa6616f75e42265e7b40923741b22329fed2b0eed950d2af492835b5 | 17437 |
| `m1/LABEL_MAPPING.md` | 5290d32f964f206ba4787e3eca402216b641f65086a78df7969172f1684b10a0 | 7006 |

## Limitations and unresolved issues

- **bagels blocker:** Dataset licence is UNKNOWN/PENDING-EXTERNAL (HF license:other with no terms; no dataset licence in the BAGELS paper; GitHub LICENSE API 404). M1-006 decision is use=none and the loader fails closed; no content has been downloaded.  Only the ID-level manifest is present.  A human must record a known licence permitting the intended use in m1/data/licence_registry.yaml before any download/use; keep BAGELS fail-closed until resolved.

- Dataset-level licence is UNKNOWN / PENDING-EXTERNAL; no content may be downloaded or used until a human records written clarification/known licence in `m1/data/licence_registry.yaml` and a new protocol revision activates use.
- The fail-closed loader raises `DatasetLicenceError`; only the ID-level manifest exists, so no text, annotation-quality validation, deduplication or label mapping can be performed yet.
- BAGELS cannot supply gap-eval evidence while blocked; proposed gap-eval sizes are conditional and not active.
- No approval of conditional sizes, checkpoints, targets or compute is claimed (Q-09/Q-06b/Q-10 remain external human decisions).
