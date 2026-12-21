# Data card — LimitGen limitation/gap evaluation supplement

**Card:** `limitgen.md`  
**Generator:** `m1/scripts/make_data_cards.py` (deterministic; do not edit by hand). Regenerate with `python m1/scripts/make_data_cards.py`; verify with `python m1/scripts/make_data_cards.py --check`.  
**Protocol:** `protocol-m1-v1` / `m1-v1` (status `FROZEN`, frozen on `2026-12-20`)  
**Targets:** `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`

All counts, hashes, dates and split sizes in this card are computed by the generator from tracked sources listed under **Version and hashes**. No team or guide approval is claimed.

## Summary

LimitGen (`yale-nlp/LimitGen`) is the only dataset-level licence-cleared dataset in `m1/data/licence_registry.yaml`. It is used as an **optional external gap-eval supplement**, not as a training corpus for M3 summarisers, and its limitation records are mapped to the project's canonical gap labels with ambiguous records left `null`.

- **Active use:** `use=gap-eval`, `status=ACTIVE`; active train / val / test rows `0 / 3485 / 3561` (source split `dev` is reported as `val`; no train split exists).
- **Licence:** `CC-BY-4.0` with evidence `https://arxiv.org/abs/2507.02694` (paper p. 10; attribution required).
- **HF metadata snapshot:** dataset `yale-nlp/LimitGen`, revision `b31bf061d6a111245ce97e51792fdcd7e0eb9233`, last modified `2025-07-03T15:35:49.000Z`, HF card licence metadata `null` (no license metadata on the HF card; paper statement is the authoritative registry evidence).
- **Frozen split/items:** `1442` papers in `m1/data/limitgen_split_manifest.csv`; `7046` records in `m1/data/external_limitations_eval.jsonl`; mapped `4662`, null `2384`; label set `Dataset Gap, Evaluation Gap, Methodological Gap, null`.
- **Proposed alternative if cleared (not active):** none (the active frozen split remains the source of truth).

## Structure

The pinned HF source snapshot is recorded in `m1/data/limitgen_source_manifest.json` (`12` files, `4900490` bytes total; source manifest SHA-256 `438b03020cf3a091d03788aa3d21b0826cb2c788c55508413a0040b9bfe1d3ec`). Files are the Syn section JSON files (11) and the Human JSON file(s) (1):

| Source file | Bytes | SHA-256 |
|---|---|---|
| `human/classified_limitations.json` | 4423795 | 8e676b2e11d869ee9b67f92f6c33ae54b121aa1e773590ce99a8e523d9c8815a |
| `syn/sections/ablation.json` | 33206 | 736057ea72be0e0af93b6595eb620bc9e2710c154e9cf9d5e726fc7a7048f7d5 |
| `syn/sections/analysis.json` | 77220 | e9093c988f8a52eca710910ae850534cc452b555ff23e8c0f8a680320f6672f3 |
| `syn/sections/baseline.json` | 28441 | c5f1a52ebe348a825fc9a74f47f78df50c85aa17e982696021a7b5004139bc19 |
| `syn/sections/citation.json` | 31991 | 92347fecbf3fc9fcc3479c37ed0cf1d6596b2d461c38e5de415a96b962fd4852 |
| `syn/sections/data.json` | 56054 | 9055c6fd992ad4f0b66e52c5653c23fd4f2b42da1548de8aa8373ea258e00148 |
| `syn/sections/dataset.json` | 24918 | 64d997ba3b643aa96d05fff827a617e2df61393311770f2f1e68527a7158c1d8 |
| `syn/sections/description.json` | 47887 | dab751c309a3a8f65869860090a8fdef142beb24a767ebbb7c324dc1c9ac14cb |
| `syn/sections/inappropriate.json` | 58649 | 0a20e11e24b41e5143797e1580b9cebd41c031ac007431b1ea709a96532b377b |
| `syn/sections/metric.json` | 44879 | 5c8ed87556f5d5407d7b069a58d5b2b353f6b2b3143d55a9beb6e3d3e7e35e4e |
| `syn/sections/replace.json` | 22590 | 8db4d07304748f337c0ac4a8684746b9aff1310dc6b24fca13e5d0fea3347212 |
| `syn/sections/review.json` | 50860 | a3cd295902af827085550e4087e015b3fa0a372b4c7c08ca7219f646abec92ca |

Frozen split manifest `m1/data/limitgen_split_manifest.csv`: `1442` rows, `94495` bytes, SHA-256 `c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75`, fields `subset, source_id, split, seed, source_revision`.

Built evaluation JSONL `m1/data/external_limitations_eval.jsonl`: `7046` records, `6253632` bytes, SHA-256 `5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70`. All records share one field set of `12` fields; `source_dataset` values: `limitgen`; `mapped_discourse` values: `limitation`.

## Fields

| JSONL field | Meaning |
|---|---|
| text | Limitation statement text: LimitGen-Syn `ground_truth` or a LimitGen-Human comment. |
| source_dataset | Source dataset tag (`limitgen` for all built records). |
| mapped_label | Canonical gap label mapped by `m1/LABEL_MAPPING.md`, or `null` if ambiguous. |
| mapped_discourse | Discourse type of the text (`limitation` for every record). |
| subset | LimitGen subset (`syn` or `human`). |
| source_id | Source annotation/comment identifier from the LimitGen files. |
| source_category | Original LimitGen subtype/category before project mapping. |
| split | Frozen paper-level split (`dev` or `test`; `dev` is reported as `val` by the protocol). |
| mapping_note | Human-readable rationale for the label mapping or null decision. |
| source_revision | Pinned LimitGen HF revision SHA. |
| context | Syn `element` context where available; `null` for Human records. |
| source_file | Pinned LimitGen source JSON file path under the HF repository. |

Required fields (from M1-007): `mapped_label, source_dataset, text`. Extra fields: `context, mapped_discourse, mapping_note, source_category, source_file, source_id, source_revision, split, subset`. Every record has exactly these `12` keys (`1` distinct key sets).

## Splits and counts actually used

| Dataset key | Display name | Active use | Status | Licence status | Licence permits use | Active train / val / test | Proposed use if cleared | Proposed train / val / test (NOT active) | Seed |
|---|---|---|---|---|---|---|---|---|---|
| limitgen | LimitGen (yale-nlp/LimitGen) limitation/gap evaluation supplement | gap-eval | ACTIVE | CC-BY-4.0 | true | 0 / 3485 / 3561 | n/a | n/a | 42 |

Counts below are computed from the frozen split manifest and JSONL. `dev` is the source split name and is reported as `val` in the protocol schema; `test` is test. `mapped_fraction` is computed only for reporting coverage and is not a target.

| Subset | Source split | Protocol split | Papers | Items | Mapped label | Null label | Mapped fraction |
|---|---|---|---|---|---|---|---|
| syn | dev | val | 221 | 493 | 374 | 119 | 0.7586 |
| syn | test | test | 221 | 507 | 376 | 131 | 0.7416 |
| human | dev | val | 500 | 2992 | 1937 | 1055 | 0.6474 |
| human | test | test | 500 | 3054 | 1975 | 1079 | 0.6467 |
| pooled | dev | val | 721 | 3485 | 2311 | 1174 | 0.6631 |
| pooled | test | test | 721 | 3561 | 2351 | 1210 | 0.6602 |
| pooled | all | all | 1442 | 7046 | 4662 | 2384 | 0.6617 |

Mapped-label distribution by subset (computed from JSONL):

| Label | Syn | Human | Total |
|---|---|---|---|
| Dataset Gap | 125 | 0 | 125 |
| Evaluation Gap | 375 | 1448 | 1823 |
| Methodological Gap | 250 | 2464 | 2714 |
| null | 250 | 2134 | 2384 |

Only `3` canonical labels appear (`Dataset Gap, Evaluation Gap, Methodological Gap`); no record maps to `Application Gap` or `Future Scope Gap`. All records are limitation discourse.

Context availability by subset (computed from JSONL):

| Subset | Items | Context present | Context null |
|---|---|---|---|
| syn | 1000 | 749 | 251 |
| human | 6046 | 0 | 6046 |

## Licence and evidence

| Dataset key | Registry id | Licence SPDX | Permits evaluation | Evidence URL | Accessed | Commercial OK | Redistribution OK | Derivative OK | Target use | Target status |
|---|---|---|---|---|---|---|---|---|---|---|
| limitgen | limitgen | CC-BY-4.0 | true | https://arxiv.org/abs/2507.02694 | 2026-12-18 | true | true | true | gap-eval | ACTIVE |

- **limitgen registry notes (CC-BY-4.0, accessed 2026-12-18):** > Paper states the dataset is released under CC BY 4.0 and raw arXiv papers are CC BY 4.0 (LimitGen, arXiv:2507.02694v1, Ethical Considerations p. 10; m0/paper_sheets/limitgen.md). Attribution required. Caveats recorded: HF dataset card has no license metadata and GitHub LICENSE API returned 404 (2026-12-19); the paper statement is the authoritative evidence here and supersedes the earlier PENDING note in Gnana Prasuna M1.3 review.

Registry evidence URL: `https://arxiv.org/abs/2507.02694`. The paper's ethical statement (p. 10) states the dataset and raw arXiv papers are CC BY 4.0; attribution is required. Recorded caveats: the HF dataset card has no license metadata (metadata licence `null`) and the GitHub LICENSE API returned `404`; the registry notes treat the paper statement as authoritative and superseding the earlier Pending note in the legacy M1.3 review.

`config/settings.yaml` evaluation datasets: `limitgen`; `results/M1-002/registry_check.json` `permits.evaluation=true`: `true`.

## Collection and annotation notes

- The HF source manifest records `12` files fetched at revision `b31bf061d6a111245ce97e51792fdcd7e0eb9233`; downloaded timestamp recorded in the manifest: `2026-12-19T05:23:21.563294+00:00`. Local source cache path `data/limitgen (ignored, never committed)` is ignored and never committed.
- LimitGen-Syn contributes `11` section files and `1000` records; LimitGen-Human contributes `1` file(s) and `6046` records. Summary annotation counts: `human_comments_read=6046`; `items_built=7046`; `skipped_empty_syn=0`; `syn_annotations_read=1000`
- Mappings come from `m1/LABEL_MAPPING.md`; null policy: mapped_label is null where the source category is ambiguous under m0/GAP_DEFINITION.md (LimitGen-Syn review/citation/description; LimitGen-Human experimental design); never guessed.
- Summary construction ordering keeps Syn and Human subsets separate and records `subset`/`split` per item; every comment/record inherits its paper's frozen split. `mapped_label` is mapped only where unambiguous; mapping notes are retained per record (`15` distinct mapping-note strings).

Source category to mapped-label breakdown (computed from JSONL):

| Subset | Source category | Items | Mapped label |
|---|---|---|---|
| human | experimental design | 2134 | null |
| human | literature review | 1034 | Methodological Gap |
| human | methodology | 1430 | Methodological Gap |
| human | result analysis | 1448 | Evaluation Gap |
| syn | ablation | 62 | Evaluation Gap |
| syn | analysis | 125 | Evaluation Gap |
| syn | baseline | 63 | Evaluation Gap |
| syn | citation | 84 | null |
| syn | data | 125 | Methodological Gap |
| syn | dataset | 62 | Dataset Gap |
| syn | description | 83 | null |
| syn | inappropriate | 125 | Methodological Gap |
| syn | metric | 125 | Evaluation Gap |
| syn | replace | 63 | Dataset Gap |
| syn | review | 83 | null |

## Known biases

- Mapping coverage is partial: Syn mapped `750/1000` (`0.7500`), Human mapped `3912/6046` (`0.6470`); total null `2384/7046`. Evaluation must report coverage and null counts separately and never drop them silently.
- Only limitation discourse is present (no future-work/future-scope statements), and only `3` canonical gap labels appear (`Dataset Gap, Evaluation Gap, Methodological Gap`); no record maps to `Application Gap` or `Future Scope Gap`.
- Syn limitations are rewritten/synthetic-style limitation statements, whereas Human records are reviewer comments; style and sparsity differ, so subset metrics must be reported separately and pooled.
- Records are nested within papers and inherit paper-level splits (`1442` papers produce `7046` items); records are not independent examples, so naive bootstrap over items would understate uncertainty.
- Class distribution is imbalanced across mapped labels (see the computed table above); macro-F1 and per-class counts should accompany pooled metrics.
- English AI/CS research-paper limitation statements only; not representative of all scientific domains or full-paper summaries.

## Preprocessing we applied

The frozen JSONL was built by the M1-007 pipeline; this card generator only reads and validates it, and does not re-map labels. Frozen preprocessing and selection rules:

- **Preprocessing:** Whitespace-normalised text; Syn text = ground_truth and context = element; Human text = each non-empty comment; mapped_label from m1/LABEL_MAPPING.md (null where ambiguous); no Application Gap or Future Scope Gap labels.
- **Selection:** Use the entire frozen split manifest and JSONL: deterministic paper-level hash-ranked alternating dev/test assignment per subset (seed 42), every comment/record inherits its paper's split. Evaluate mapped_label non-null items only and report null-label counts separately; keep LimitGen-Syn and LimitGen-Human metrics separate and pooled.

## Version and hashes

| Item | Value |
|---|---|
| HF dataset id | yale-nlp/LimitGen |
| HF revision SHA | b31bf061d6a111245ce97e51792fdcd7e0eb9233 |
| HF lastModified | 2025-07-03T15:35:49.000Z |
| HF card licence metadata | null |
| Source manifest SHA-256 | 438b03020cf3a091d03788aa3d21b0826cb2c788c55508413a0040b9bfe1d3ec |
| Split manifest SHA-256 | c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75 |
| JSONL SHA-256 | 5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70 |
| Targets config SHA-256 | 42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad |
| Licence registry SHA-256 | 96017e6fcc2e8d02532755271daa67ecd083681ee4bd7d183225100555653b76 |

Tracked evidence files and hashes computed by the generator:

| Evidence file | SHA-256 | Bytes |
|---|---|---|
| `config/m3/targets.yaml` | 42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad | 41975 |
| `m1/data/licence_registry.yaml` | 96017e6fcc2e8d02532755271daa67ecd083681ee4bd7d183225100555653b76 | 8796 |
| `config/settings.yaml` | 5d2e8c7bebabfa3f1731a25dce7cbdc3595002bc13b0c24193355067a722a6bd | 1295 |
| `results/M1-002/hf_dataset_metadata.json` | 7dfd9bf93bf6fb5f46175d41a57d04df418b1d61adc8361c760d8c925d619298 | 11782 |
| `results/M1-002/registry_check.json` | d6ae8c36ae6b91fd7c326bc6a2c1337048493519fb48b14a83ec73bc91505817 | 4890 |
| `results/M1-002/github_license_checks.json` | 37a83fdd3f4356949b4c9591d626775bc0db0176658f2154342060fd5ef13850 | 1443 |
| `results/M1-007/external_eval_summary.json` | 65996b22d9b0266682151243e1efbf3fe76ff7aa04301f3d8961ebad721885b0 | 2801 |
| `m1/data/limitgen_source_manifest.json` | 438b03020cf3a091d03788aa3d21b0826cb2c788c55508413a0040b9bfe1d3ec | 4472 |
| `m1/data/limitgen_split_manifest.csv` | c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75 | 94495 |
| `m1/data/external_limitations_eval.jsonl` | 5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70 | 6253632 |
| `m1/reports/M1_007_GAP_EVAL_DECISION.md` | bcd292112ff2890123b228dd70c540c9985964749b98dc12e3841f78f6d42e74 | 6297 |
| `m1/reports/DATASET_DECISIONS.md` | 992535e6aa6616f75e42265e7b40923741b22329fed2b0eed950d2af492835b5 | 17437 |
| `m1/LABEL_MAPPING.md` | 5290d32f964f206ba4787e3eca402216b641f65086a78df7969172f1684b10a0 | 7006 |
| `Gnana Prasuna/reference/LIMITGEN_INSPECTION_REPORT.md` | d5f7bcccbff3f90560667c4cc8fbb6cee3d239cbebde4453d770c02dd696dea9 | 6856 |

## Limitations and unresolved issues

- Licence is CC-BY-4.0 with attribution required, based on the paper statement; the HF card has no licence metadata and GitHub returned 404, so attribution and the paper citation must be preserved.
- LimitGen is an optional external gap-eval supplement, never a training corpus for M3 summarisers; no train split exists and active sizes are val/test only.
- Label mapping is lossy: null labels exist, no Application Gap or Future Scope Gap labels exist, and subset/pooled plus coverage/null reporting is mandatory.
- Source download/cache files remain local and ignored; only the pinned JSONL, split manifest and source manifest metadata are tracked.
- No approval of numeric targets, checkpoints or compute is claimed (Q-09/Q-06b/Q-10 remain external human decisions).
