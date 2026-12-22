# M1-010 — Evaluation Protocol and Pre-registered Targets

**Task:** M1-010 (official M1.5 numeric targets and split design)
**Protocol ID:** `protocol-m1-v1`
**Protocol version:** `m1-v1`
**Protocol status:** `FROZEN` (pre-registration freeze; **NOT human approval**)
**Frozen on:** 2026-12-20
**Machine-readable source of truth:** `config/m3/targets.yaml` (SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`)
**Freeze tag for this file/config:** `protocol-m1-v1`
**Later equal-budget freeze tag (M3-104):** `protocol-v1`

This report is the human-readable companion to `config/m3/targets.yaml`.
Both are frozen together by tag `protocol-m1-v1` **before any M3 training**.
Where this report summarises a value, `config/m3/targets.yaml` is the
machine-readable source and `m1/scripts/validate_protocol.py` cross-checks
the report against it and against tracked evidence. Any later change needs a
new protocol version/tag; never edit silently.

## 1. Scope and non-claims

M1-010 fixes, before experiments, the dataset selection/splits/sizes,
seeds, evaluation metrics, proposed numeric hypotheses, planning compute
budget and recent-test contamination policy for M3 (and downstream M2/M1
consumers). The acceptance condition is: files frozen and tagged
`protocol-m1-v1` before any M3 training; **M3-102 and M3-104 must read
dataset sizes and seeds from `config/m3/targets.yaml`** and must not
duplicate or silently change them. M3-104 will later freeze the
equal-budget recipe in `config/m3/protocol.yaml` and tag `protocol-v1`
before M3-105..107 start.

Non-claims at this freeze:

- No M3 training, fine-tuning, GPU run or evaluation has been performed.
  Active GPU use is `0.0 GPU-h`, and every numeric hypothesis has
  `evidence_status: NOT_RUN`. No score result is reported here.
- No numeric target has been approved. Q-09 approval is `PENDING-EXTERNAL`;
  approval fields are blank/null and no team or guide approval signature/date
  is recorded. Every entry in §4 is a **proposed hypothesis/threshold**, not
  an outcome and not an approved commitment.
- The compute budget is a proposed planning cap pending Q-10, not an
  approved allocation or a measured runtime.
- No dataset with an UNKNOWN licence is cleared by this protocol. All
  blocked datasets remain `use: none`, `licence_permits_use: false` and
  active sizes `train 0 / val 0 / test 0`.
- No absolute ROUGE/BERTScore cut-off is invented. Confirmatory claims use
  pre-registered relative paired-bootstrap criteria (§4).
- Recent-test contamination validity is only PARTIAL at this freeze because
  the local Ollama model cutoff is unresolved (Q-07); local overlap checks
  do not exclude closed-model/closed-corpus pretraining contamination (§8).

## 2. Dataset selection, subset definitions and split sizes

Seed for every split/subsample definition below is **seed 42**. Split sizes
are *active* sizes in the frozen protocol. For blocked datasets, conditional
`proposed_if_cleared` sizes are recorded separately and **cannot activate
themselves**: a human must first record a permitting licence in
`m1/data/licence_registry.yaml`, and a new protocol revision must be issued.

| Dataset | Active use | Licence status | Active train / val / test | Conditional proposal (if cleared) |
|---|---|---|---|---|
| `arxiv` | `none` | `UNKNOWN` — blocked | `0 / 0 / 0` | `5000 / 500 / 500` (summarisation-eval) |
| `pubmed` | `none` | `UNKNOWN` — blocked | `0 / 0 / 0` | `5000 / 500 / 500` (summarisation-eval) |
| `scitldr` | `none` | `UNKNOWN` — blocked | `0 / 0 / 0` | cap `5000 / 500 / 500` (summarisation-eval) |
| `multixscience` | `none` | `UNKNOWN` — blocked | `0 / 0 / 0` | cap `5000 / 500 / 500` (summarisation-eval) |
| `bagels` | `none` | `UNKNOWN/PENDING-EXTERNAL` — blocked | `0 / 0 / 0` | dev `6993` / test `6993` (gap-eval only) |
| `limitgen` | `gap-eval` | `CC-BY-4.0` — cleared for evaluation | `0 / 3485 / 3561` | n/a (active) |
| `recent_test` | `summarisation-eval` | per-paper OK only | `0 / 0 / 50` | n/a (active, test-only) |
| `own_corpus` | `summarisation-eval` (+ gap-eval/parser-test/synthesis) | per-paper OK (26/26) | `0 / 13 / 13` | n/a (active, small/supplementary) |

Exact frozen sizes by dataset/role are: `arxiv 0/0/0`, `pubmed 0/0/0`,
`scitldr 0/0/0`, `multixscience 0/0/0`, `bagels 0/0/0`,
`limitgen train 0 / val 3485 / test 3561`, `recent_test train 0 / val 0 / test 50`,
`own_corpus train 0 / val 13 / test 13`.

### 2.1 Blocked datasets (fail-closed; no content downloaded by this protocol)

- **`arxiv`** — `display_name`: arXiv long-summarisation subset
  (`armanc/scientific_papers`, arXiv configuration). Dataset-level licence
  is `UNKNOWN`: Hugging Face metadata reports `license:unknown`; the
  repository's Apache-2.0 LICENSE covers code, not article texts.
  `use: none`, `licence_permits_use: false`, status `PENDING-EXTERNAL`.
  Subset definition if later cleared: source = `article_text` (paper body
  with abstract removed), target = `abstract_text`; strip `<S>`/`</S>`
  sentinels and normalise whitespace. Selection rule if cleared: load only
  after human registry update and a new protocol revision; order rows of
  each official split by
  `sha256(f"{seed}:arxiv:{split}:{stable_id}")` ascending, tie-break by
  canonical JSON row, take train 5000 / val 500 / test 500. Never tune on
  test. Evidence: `m1/reports/DATASET_DECISIONS.md`,
  `m1/data/licence_registry.yaml`, `results/M1-002/registry_check.json`,
  `results/M1-001/external_checks.json`.
- **`pubmed`** — PubMed long-summarisation subset
  (`armanc/scientific_papers`, PubMed configuration). Dataset-level licence
  is `UNKNOWN`; PubMed Central articles carry article-specific terms and
  the M1.1 pilot left all five records not determined. `use: none`,
  `licence_permits_use: false`, status `PENDING-EXTERNAL`. Subset
  definition: source = paper body with abstract removed, target =
  `abstract_text`; strip `<S>`/`</S>` and normalise whitespace. Selection
  rule if cleared: deterministic hash-ranked subsample per official split
  using `sha256(f"{seed}:pubmed:{split}:{stable_id}")` with canonical-JSON
  tie-break, train 5000 / val 500 / test 500; 8-gram leak check; never tune
  on test. No active size is claimed.
- **`scitldr`** — SciTLDR (`allenai/scitldr`). Dataset-level licence is
  `UNKNOWN`; Apache-2.0 covers repository code and does not establish
  rights to arXiv text or crowd-written summaries. `use: none`,
  `licence_permits_use: false`, status `PENDING-EXTERNAL`. Subset
  definition: TL;DR summarisation, source = paper abstract/text minus the
  target, target = the TL;DR summary (no TLDR target leaked into source).
  Selection rule if cleared: deterministic seed-42 hash-ranked subsample
  from official train/validation/test splits, capped at 5000 / 500 / 500
  (`sha256(f"{seed}:scitldr:{split}:{stable_id}")`, canonical-JSON
  tie-break); if an official split is smaller than its cap, use the whole
  split and record actual counts. No local SciTLDR inspection/data exists;
  no content downloaded.
- **`multixscience`** — Multi-XScience `dense_max`
  (`allenai/multixscience_dense_max`). Dataset-level licence is `UNKNOWN`
  (HF card `license:unknown` conflicts with the MIT code licence for
  `yaolu/Multi-XScience`; third-party paper abstracts are not cleared).
  `use: none`, `licence_permits_use: false`, status `PENDING-EXTERNAL`.
  Subset definition: source = abstract plus cited-paper abstracts (markers
  stripped), target = related-work paragraph; remove target text from
  source and normalise whitespace. Selection rule if cleared:
  deterministic seed-42 hash-ranked subsample of official splits (published
  counts 30,369 / 5,066 / 5,093 verified in
  `results/M1-001/external_checks.json`), capped at train 5000 / val 500 /
  test 500, ordering key
  `sha256(f"{seed}:multixscience:{split}:{stable_id}")` with canonical-JSON
  tie-break; citation-marker normalisation and target 8-gram leak check.
  Published split counts are external metadata only; no content downloaded.
- **`bagels`** — BAGELS limitation-generation dataset. Dataset licence is
  `UNKNOWN/PENDING-EXTERNAL` (HF `license:other` with no terms; no dataset
  licence in the BAGELS paper; GitHub LICENSE API 404). `use: none`,
  `licence_permits_use: false`, status `PENDING-EXTERNAL`; the loader fails
  closed and raises `DatasetLicenceError`; no content is downloaded or
  committed. Only the ID-level manifest exists:
  `m1/data/bagels_split_manifest.csv` (13,986 IDs; pinned revision
  `cf1c39780540695b86e20950fdcdc465e01fe496`; fields only `item_id`,
  `folder`, `split`, `seed`, `source_revision`; SHA-256
  `358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358`).
  Subset definition: 8 folders, author Limitation / Reviewer Comment views,
  no canonical gap-category labels. Selection rule: ID-only split fixed by
  hash-ranked alternating assignment seed 42 per folder (dev 6993 / test
  6993). If a human clears the licence, a new protocol revision may
  activate the existing manifest as **gap-eval only**; never train
  summarisers on BAGELS. Evidence:
  `results/M1-007/bagels_split_summary.json`,
  `m1/data/licence_registry.yaml`.

### 2.2 Active evaluation datasets (no M3 summariser training on these)

- **`limitgen`** — LimitGen (`yale-nlp/LimitGen`, revision
  `b31bf061d6a111245ce97e51792fdcd7e0eb9233`), `use: gap-eval`,
  `licence: CC-BY-4.0` (paper p. 10, evidence
  `https://arxiv.org/abs/2507.02694`), `licence_permits_use: true`,
  status `ACTIVE`. It is an optional external limitation/gap evaluation
  supplement, **not** a training corpus for M3 summarisers; there is no
  train split. Subset definition: mapped limitation records in
  `m1/data/external_limitations_eval.jsonl` (SHA-256
  `5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70`,
  7,046 items) over the frozen split manifest
  `m1/data/limitgen_split_manifest.csv` (SHA-256
  `c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75`,
  1,442 papers). Source split `dev` is reported as `val` in the
  train/val/test schema. Selection rule: use the entire frozen split
  manifest and JSONL; every comment/record inherits its paper's split via
  deterministic paper-level hash-ranked alternating dev/test assignment
  per subset with seed 42. Keep LimitGen-Syn and LimitGen-Human metrics
  separate and pooled; evaluate mapped_label non-null items only and report
  null-label counts separately. Active sizes: train 0 / val 3485 / test
  3561. Paper counts: dev 721 / test 721 (Syn dev 221 / test 221; Human dev
  500 / test 500). Item counts by subset/split: Syn dev 493 / test 507;
  Human dev 2992 / test 3054 (dev total 3485, test total 3561). Mapped
  non-null counts: Syn dev 374 / test 376; Human dev 1937 / test 1975;
  mapped total 4662, null total 2384 (Syn 750/1000 mapped, null 250;
  Human 3912/6046 mapped, null 2134). Ambiguous categories remain null;
  never map to Application Gap or Future Scope Gap. Preprocessing:
  whitespace-normalised text; Syn text = ground_truth and context =
  element; Human text = each non-empty comment; `mapped_label` from
  `m1/LABEL_MAPPING.md`. Evidence:
  `results/M1-007/external_eval_summary.json`,
  `m1/reports/DATASET_DECISIONS.md`, `m1/data/licence_registry.yaml`.
- **`recent_test`** — Recent-paper contamination-controlled test set
  (M1-009), `use: summarisation-eval`, `licence_permits_use: true` on a
  per-paper OK basis only (`CC BY 4.0`: 48, `CC BY-SA 4.0`: 1,
  `CC0 1.0`: 1), status `ACTIVE`. Test-only: active train 0 / val 0 /
  test 50; never enter any M3 train/val split. Subset definition: 50
  accepted arXiv papers submitted after cutoff
  `2026-10-30T04:34:32Z` / `2026-10-30`, primary category in
  `{cs.AI, cs.CL, cs.LG, cs.IR}` (counts cs.AI 17, cs.CL 23, cs.IR 3,
  cs.LG 7), English text layer, clear abstract, per-paper licence OK.
  Source = parsed paper body with abstract removed; target = abstract.
  Selection rule: use all 50 rows in `m1/data/recent_test_set.csv`
  (SHA-256
  `f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5`,
  28,460 bytes; target 50, minimum 30); never cherry-pick or reorganise
  ids after seeing scores. Must pass M1-009 identity + substantive 8-gram
  overlap checks against every M3 train/val manifest before any
  fine-tuning. Cutoff/validity is governed by §8 contamination policy.
  Evidence: `m1/reports/CONTAMINATION_CONTROL.md`,
  `results/M1-009/summary.json`, `results/M1-009/final_audit.json`.
- **`own_corpus`** — M1-005 frozen own seed corpus (26 OK-licensed arXiv
  papers; `m1/data/corpus_manifest.csv` SHA-256
  `6271a8ed9b0d017ebb1ccf8a64a4126c666d5d137aa8e5b2a1e2038909db9b23`),
  `use: summarisation-eval`, `licence_permits_use: true` on a per-paper
  OK basis (26/26 rows `licence_status=OK`), status `ACTIVE`; auxiliary
  uses `gap-eval`, `parser-test`, `synthesis`. Subset definition:
  target = paper abstract, source = paper body with abstract removed.
  Selection rule: use frozen manifest flags exactly — `in_gap_dev` rows =
  val (13), `in_gap_test` rows = test (13), no train rows; parser test
  (16) and synthesis flags are auxiliary and must not be re-split. Gap
  dev/test overlap is 0; test ids are the 13 frozen `in_gap_test` rows;
  never tune on test. This small set (n=26 total, val/test n=13 each) is
  descriptive/supplementary, not a confirmatory target dataset. Auxiliary
  counts: parser test 16; synthesis 21 across 3 topics
  (`limitations_and_gaps` 8, `summarization_evaluation` 8,
  `scientific_literature` 5). Preprocessing: parse PDF (PDFs live in
  ignored `data/corpus_pdfs/` and are never committed), target = abstract,
  source = body with abstract removed, whitespace normalisation, 8-gram
  leak assertion. Shortlist approval remains PENDING-HUMAN (M1-004) for
  the upstream shortlist.

Active corpus/eval CSV hashes are frozen for M3-102/M3-104:
`corpus_manifest.csv` `6271a8ed9b0d017ebb1ccf8a64a4126c666d5d137aa8e5b2a1e2038909db9b23`;
`recent_test_set.csv` `f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5`;
`limitgen_split_manifest.csv` `c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75`;
`external_limitations_eval.jsonl` `5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70`;
`bagels_split_manifest.csv` `358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358`.

## 3. Evaluation metrics and statistics

### 3.1 Summarisation metrics (required for every M3 comparison cell)

- **`rouge1`** — ROUGE-1 F1 per document via `rouge-score` (stemming on),
  aggregate mean over documents.
- **`rouge2`** — ROUGE-2 F1 per document via `rouge-score` (stemming on),
  aggregate mean over documents.
- **`rougeL`** — ROUGE-L F1 per document via `rouge-score` (stemming on);
  primary comparison metric.
- **`bertscore_f1`** — BERTScore F1 via `bert-score` with the fixed backbone
  `roberta-large` for every system (`rescale_with_baseline=false`; no mixed
  backbones).
- **`train_time_s`** — wall-clock seconds around training only (excluding
  validation/eval), measured per run as fixed by M3-101.
- **`params_total`** and **`params_trainable`** — parameter counts using the
  M3-101 helper (total and trainable, for LoRA/PEFT or full fine-tuning).
- **`peak_mem_gb`** — peak GPU allocated memory per run in GB
  (bytes / 1e9; record device type if CPU).
- **`inference_latency_s_per_summary`** — median wall-clock seconds per
  generated summary on documented hardware; report CPU and GPU separately
  if both are available.
- **`summary_length_tokens`** — generated summary token count (tokenizer
  recorded per model).
- **`compression_ratio`** — source token count / generated summary token
  count.

### 3.2 Gap-evaluation metrics (`limitgen` only)

`precision`, `recall`, `f1`, `macro_f1` on `mapped_label` non-null items,
with **Syn, Human and pooled reported separately**; `macro_f1` is the
unweighted mean F1 over output classes present (report the class set).
`coverage` (mapped non-null / total) and `null_count` are reported
separately, never silently dropped. Output classes are only Dataset Gap,
Methodological Gap and Evaluation Gap; never Application Gap or Future
Scope Gap.

### 3.3 Recent-test metrics (`recent_test` only, M3-112)

`parse_success_by_parser` (fraction and count of the 50 recent papers
successfully parsed by each parser: PyMuPDF, GROBID when available,
papermage if used), `evaluated_papers` (count and ids actually scored;
never silently exclude failed papers), and `rouge1`, `rouge2`, `rougeL`,
`bertscore_f1` using the same definitions as §3.1.

### 3.4 Statistical procedure

Per-document scores are aggregated as the mean with a 95% percentile
bootstrap CI over documents, **1000 resamples, seed 42** (resample document
ids with replacement). Model comparisons use **paired bootstrap** with the
same resampled document ids for both systems; difference = systemA −
systemB. If more than one training seed is run, report per-seed values and
mean ± std across seeds; never pool seeds as independent examples. Report
all pre-specified hypotheses and datasets with no selective omission. Any
claim from multiple pairwise comparisons must state that 95% CIs are
unadjusted/descriptive unless a Holm-Bonferroni adjustment is applied and
reported.

## 4. Numeric targets: proposed hypotheses (Q-09)

**All numeric targets are PROPOSED hypotheses/thresholds, not outcomes.**
`numeric_targets.approval_status` is `PENDING-EXTERNAL` (Q-09); the Q-09
approval record fields are blank/null; no team or guide approval is
claimed. Every hypothesis below has status `PROPOSED_PENDING_APPROVAL` and
`evidence_status: NOT_RUN`. No absolute ROUGE/BERTScore cut-off is assumed
or invented; absolute scores are descriptive and confirmatory claims use
these pre-registered relative paired-bootstrap (1000 resamples, seed 42)
criteria:

| ID | Proposed hypothesis | Metric | Pre-registered rule | Applies to (conditional on licence/run) |
|---|---|---|---|---|
| H1 | `fine_tuned_beats_pretrained_rougeL`: each core fine-tuned model beats its own pretrained checkpoint | `rougeL` | Mean paired difference (fine-tuned − pretrained) > 0 with 95% CI excluding 0; all seeds/datasets reported; no test-time tuning | `arxiv`, `pubmed`, `scitldr`, `multixscience` |
| H2 | `best_fine_tuned_beats_lead3`: best fine-tuned core model (selected on validation only) beats Lead-3 | `rougeL` | Mean paired difference (best fine-tuned − Lead-3) > 0 with 95% CI excluding 0; model selection on validation only | `arxiv`, `pubmed`, `scitldr`, `multixscience` |
| H3 | `sectionwise_beats_truncation_rougeL`: section-wise summarise-then-combine beats truncation for at least one core model on at least one licensed dataset | `rougeL` | For at least one pre-specified (model, dataset) pair, mean paired difference (section-wise − truncation) > 0 with 95% CI excluding 0; report every pair even when not significant | `arxiv`, `pubmed`, `scitldr`, `multixscience` |
| H4 | `recent_test_beats_lead3_rougeL_with_validity_gate`: validation-selected fine-tuned core model beats Lead-3 on the 50-paper recent test set, only with the contamination gate respected | `rougeL` | Mean paired difference (fine-tuned − Lead-3) > 0 with 95% CI excluding 0 on evaluated recent papers (require ≥ 30 papers with parse+abstract; report all 50 attempted and parse failures); contamination validity reported separately (currently PARTIAL) | `recent_test` |
| H5 | `limitgen_macro_f1_beats_majority`: if LimitGen is used for gap-eval, classifier macro-F1 beats the majority-class baseline | `macro_f1` | Mean paired difference (classifier − majority-class baseline) > 0 with 95% CI excluding 0 on mapped_label non-null test items; report Syn/Human/pooled plus coverage and null_count; optional external supplement; no M3 summariser training | `limitgen` |

All H1–H5 require actual M3 runs before any result may be reported; H1–H4
also remain conditional on licence clearance for the training datasets,
and H4 additionally on M3-112 parse results and the contamination gate.

## 5. Seeds, reproducibility and artefacts

- **Master/split/subsample/bootstrap seed:** 42 for all.
- **Planned training seeds:** `[42, 43, 44]` — **3 seeds** for the full
  comparison.
- **Shortfall rule:** minimum acceptable is 1 seed, seed 42 first. If GPU
  budget/availability prevents all three seeds, complete seed 42 for every
  planned cell first, mark seeds 43 and 44 `PENDING-EXTERNAL` with the
  exact command, record the actual number of seeds run, and never claim
  3-seed robustness or silently drop seeds. All seeds use the same data,
  steps, batch and decoding; only the seed differs.
- **Required artefacts:** each completed run writes a `RunSummary` JSON
  with `protocol_hash`, `config_hash`, `git_commit`, seed, env and metrics;
  `preds_{split}.jsonl` with `{id, prediction, model, run_id}`; per-document
  ROUGE-1/2/L/BERTScore and timing scores; training log CSV; generation
  config; checkpoint/adapter reference; and `env.json` (package versions,
  GPU/CPU info, code commit). `requirements.lock` pins dependencies.
- **Evaluation discipline:** tune/select only on validation; evaluate test
  once; never train or tune on `recent_test` or test splits; the 50
  recent-test papers never enter M3 train/val. No metric value may be typed
  or claimed without a saved run artefact under `results/<task>/`. Scripts
  and configs live in the repo, exact commands are logged, and GPU stages
  are resumable with CPU smoke tests.

## 6. CI width for test n=500 (no pilot yet)

At the M1-010 freeze there is **no pilot run**:
`pilot_run_exists=false`, `empirical_half_width=null`, `pilot_run=null`,
status `PENDING-EXTERNAL`. Therefore the expected empirical bootstrap CI
half-width for test n=500 is **not computed from a pilot and is not
assumed**. Before any full M3 training/evaluation claim, run a pilot with
the M3-111 metric/bootstrap harness on validation data, save per-document
scores, compute the empirical 95% bootstrap CI half-width (1000 resamples,
seed 42), and record it under `results/M3-111/` (or the relevant
`results/M3-*/` folder). If the observed CI width is unacceptable, do not
silently alter sizes/targets: log a protocol deviation and issue a new
protocol version.

For **planning intuition only**, the analytic normal-approximation
sensitivity grid for n=500 uses
`half_width ~= 1.96 * sigma / sqrt(500)`:

| sigma (per-document score SD, hypothetical) | analytic half-width at n=500 |
|---:|---:|
| 0.05 | 0.0043827 |
| 0.10 | 0.0087654 |
| 0.20 | 0.0175308 |
| 0.50 | 0.0438269 |

This table is a bounded-score sensitivity grid, not a pilot estimate
and not an assumed SD; no empirical half-width is claimed for any n. Active
evaluation sets are smaller: recent_test n=50 has worst-case analytic
half-width ~0.1386 and own_corpus val/test n=13 each ~0.2718, so their
estimates are wider and descriptive.

## 7. Compute budget and GPU-hours (Q-10)

The local laptop has 16 GB RAM and **no GPU** (`gpu_available_locally=false`);
GPU training is planned for one NVIDIA T4 16 GB on Colab/Kaggle, with CPU
smoke tests/inference locally. The proposed planning cap is
`PROPOSED_PENDING_EXTERNAL` under **Q-10**, **not** an approved allocation
or measured runtime. Active GPU use at freeze is **0.0 GPU-h**.

- Per-run cap: 1.0 GPU-h; pilot cap: 1.0 GPU-h.
- If all blocked training datasets were later cleared: 36 core fine-tuning
  runs (3 core models × 4 datasets × 3 seeds) + 24 long-baseline runs
  (2 long models × 4 datasets × 3 seeds) = 60 training runs.
- Proposed total cap: **61.0 GPU-h** = (36 + 24) × 1.0 + 1.0 pilot cap.
- Training defaults: optimizer steps 2000 per run, effective batch size 16,
  seed list 42, 43, 44, dataset priority order `arxiv`, `pubmed`, `scitldr`,
  `multixscience`.
- If a run reaches the per-run cap, checkpoint/resume, count elapsed GPU
  time and log a `PROTOCOL-DEVIATION`; never silently change
  steps/batch/model. If GPU/Colab/Kaggle budget is unavailable, planned
  runs stay `PENDING-EXTERNAL` with exact commands. Currently 0 training
  runs are active because all four official training datasets are
  licence-blocked.

Model-comparison scope: core fine-tuned models BART, T5, PEGASUS;
pretrained baselines; section-wise summarise-then-combine; LED and LongT5
long-input baselines; local Ollama LLM baseline (tag/digest and card cutoff
PENDING-EXTERNAL, Q-07); Lead-3 and random-k baseline. Proposed checkpoint
candidates (Q-06b; exact checkpoints/fine-tune mode must be approved/frozen
in M3-104): BART `facebook/bart-base`, T5 `t5-base`, PEGASUS
`google/pegasus-large` or `google/pegasus-arxiv` (pick one and record), LED
`allenai/led-base-16384`, LongT5 `google/long-t5-tglobal-base`. Proposed
decoding defaults: beam size 4, no-repeat 3-gram, length penalty 1.0,
max 256 new tokens for short models, T5 prefix `summarize: `. Equal-budget
rules are required (same ids/order/data seed, 2000 steps, batch 16, same LR
schedule type/weight decay/precision policy, same seeds and PEFT recipe,
same decoding per dataset, validation-only tuning) and will be frozen by
**M3-104** in `config/m3/protocol.yaml` and tag **`protocol-v1`** before
M3-105..107 start.

## 8. Recent-test contamination policy (M1-009 / M3-112 gate)

Frozen recent-test facts from M1-009: cutoff timestamp
`2026-10-30T04:34:32Z` and cutoff date `2026-10-30`, computed from the
latest dataset publication `2026-10-28T04:34:32Z` plus an explicit 48-hour
safety margin. Accepted papers: 50 (minimum 30, target 50; 765 candidates,
231 passed prefilter, 131 checked: 63 OK / 68 restricted; 13 substantive
overlap rejections). The 5 model source timestamps are PROXY
first-submission upper bounds (not stated pretraining cutoffs). The local
Ollama LLM cutoff is `PENDING-EXTERNAL` under **Q-07**, so
`valid_for_all_evaluated_models=false` and
`all_evaluated_model_cutoffs_recorded=false`. The contamination gate
(`csmc07.data.recent.contamination_validity_status` /
`require_full_contamination_validity`, error `ContaminationGateError`)
currently returns **PARTIAL**, with
`m3_112_full_claim_permitted=false`. The closed-model caveat remains
required (`closed_model_caveat_required=true`).

Policy rules for M3:

- `recent_test` is test-only; its 50 accepted papers must never appear in
  any M3 train/val split. Before any fine-tuning, re-run identity
  (arXiv id/title/DOI) and normalised substantive 8-gram checks against
  every M3 train/val manifest; reject any match.
- M3-112 must call `require_full_contamination_validity(cutoff_evidence)`
  before claiming full contamination-controlled validity; at freeze that
  call raises `ContaminationGateError` because Ollama/Q-07 is pending.
- Until Q-07 is resolved, M3-112 may report only a
  PARTIAL/PENDING-EXTERNAL contamination-validity statement for the local
  LLM, with the Ollama cutoff listed as unknown/PENDING-EXTERNAL; never
  report full contamination-controlled validity.
- If the selected Ollama model card states a cutoff later than
  `2026-10-30T04:34:32Z`, recompute the cutoff with its source URL and
  re-collect/revalidate the recent test set before M3-112; log the protocol
  impact.
- In this freeze, local M1-009 overlap checks used 37 reference PDFs.
  Future M3 train/val manifests must be re-checked against the 50 test
  rows. Passing local overlap checks **does not exclude contamination in
  closed-model/closed-corpus pretraining** (e.g. C4, BooksCorpus,
  undisclosed web/crawl corpora); this caveat remains required even if the
  code gate later opens.
- M3-112 must report n attempted/evaluated, parse success per parser, all
  metric values with 95% CI, and the contamination-validity status; never
  cherry-pick recent papers.

## 9. Human approval and outstanding blockers

- **Q-09 numeric-targets approval:** `PENDING-EXTERNAL`. Approval fields
  (`team_approver`, `team_signature`, `team_date`, `guide_approver`,
  `guide_signature`, `guide_date`, `approval_record_path`) are blank/null
  and `approved=false`. A human with authority must review and sign/date an
  approval record before any target may be called approved; until then no
  target is approved and all are proposed hypotheses.
- **Q-10 GPU/Colab/Kaggle budget:** unresolved; the 61.0 GPU-h cap is a
  proposed planning budget, not an approved allocation; local hardware has
  no GPU.
- **Q-06b fine-tune mode/checkpoints:** unresolved; exact checkpoints and
  PEFT/full recipe are to be frozen by M3-104 (`config/m3/protocol.yaml`,
  tag `protocol-v1`) with guide OK.
- **Q-07 Ollama model tag/cutoff:** unresolved; blocks full recent-test
  contamination validity (M3-112 gate stays PARTIAL).
- **Licences:** `arXiv`, `PubMed`, `SciTLDR`, `Multi-XScience` are
  `UNKNOWN` and `BAGELS` is `UNKNOWN/PENDING-EXTERNAL`; all remain
  `use: none` with active sizes zero until a human updates
  `m1/data/licence_registry.yaml`. Only `LimitGen` is dataset-level cleared
  (`CC-BY-4.0`, gap-eval); `recent_test` and `own_corpus` are per-paper OK
  only. No restricted PDFs or unknown-licence dataset content may be
  committed.

## 10. Versioning, validation and reproduction

- **Frozen files:** `config/m3/targets.yaml` + `m1/reports/PROTOCOL.md`
  under tag `protocol-m1-v1`. Any change to sizes, splits, metrics, seeds,
  hypotheses, compute cap or contamination policy requires a new protocol
  version/tag, a logged deviation and human approval where applicable.
- **Validation command:** `python m1/scripts/validate_protocol.py`
  Cross-checks the structural invariants in `csmc07.targets`, the licence
  registry, tracked manifests/JSONL/CSV counts and hashes, M1-007/M1-009
  evidence, the contamination gate, the analytic CI grid, the GPU-cap
  arithmetic, report markers and approval blanks. Outputs:
  `results/M1-010/protocol_validation.json`,
  `results/M1-010/validation_console.txt`,
  `results/M1-010/test_log.txt`.
- **Freeze tag command:**
  `git tag -a protocol-m1-v1 -m 'M1-010 protocol freeze protocol-m1-v1' && git push origin protocol-m1-v1`
- M3-102 and M3-104 must import `csmc07.targets.load_targets` /
  `dataset_sizes` (or read the YAML) and record its SHA-256 hash in run
  artefacts; M3-104's later `protocol-v1` tag is distinct from this
  `protocol-m1-v1` freeze.
