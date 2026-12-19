# M1-006 — Dataset selection decision record for M3 (and BL-005)

**Decision date:** 2026-12-19
**Inputs:** `Gnana Prasuna/reference/M1_3_DATASET_SELECTION_MATRIX.md`
(read-only), `m1/data/licence_registry.yaml` (M1-002), M1-003 shortlist
licence check, M1-004 shortlist full-text inspection, M1-005 frozen corpus
manifest, M1-007 LimitGen/BAGELS decision (this task series).
**Machine-readable use gate:** `csmc07.licences.is_use_permitted(dataset_id, use)`
and `config/settings.yaml` → `evaluation_datasets: [limitgen]`.

## 1. Decision summary (what M3 / BL-005 may use and why)

`use` values are exactly `summarisation-eval`, `gap-eval`, or `none`.

| Dataset | Registry / evidence id | `use` | Split(s) | Sample size / seed | Licence status | Evidence |
|---|---|---|---|---:|---|---|
| arXiv/PubMed long-summarisation subset | `arxiv`, `pubmed` | `none` | none | 0 (seed 42 reserved) | dataset-level **UNKNOWN** | `results/M1-002/registry_check.json`, `results/M1-001/external_checks.json` |
| SciTLDR | `scitldr` | `none` | none | 0 (seed 42 reserved) | dataset-level **UNKNOWN** | `results/M1-002/registry_check.json`, `m1/reports/M1_AUDIT.md` |
| Multi-XScience (`dense_max`) | `multixscience` | `none` | none | 0 (seed 42 reserved) | dataset-level **UNKNOWN** | `results/M1-002/registry_check.json`, `results/M1-001/external_checks.json` |
| BAGELS | `bagels` | `none` (blocked `gap-eval`) | ID-level dev/test manifest only | 13,986 IDs (dev 6,993 / test 6,993), seed 42, **no content** | **UNKNOWN** / PENDING-EXTERNAL | `results/M1-007/bagels_split_summary.json` |
| LimitGen | `limitgen` | `gap-eval` (optional external limitation evaluation supplement) | deterministic paper-level dev/test per subset | 1,442 papers (syn 221/221, human 500/500); 7,046 items; seed 42 | **CC-BY-4.0** (attribution) | `results/M1-007/external_eval_summary.json` |
| Recent-paper test set (planned M1-009) | `recent_test` (settings.rating_features name; per-paper, no dataset-level registry entry) | `summarisation-eval` (planned, M1-009) | held-out test only | target ≥30 papers (aim 50), seed 42 — **not yet built** | per-paper arXiv licence `OK` only (CC BY 4.0 / CC BY-SA 4.0); restricted/unknown excluded | M1-009 pending; per-paper evidence will be `m1/data/recent_test_set.csv` |
| Own seed corpus | `own_corpus` (`m1/data/corpus_manifest.csv`; per-paper, no dataset-level registry entry) | `summarisation-eval` + `gap-eval` + parser test + synthesis subset | manifest splits | 26 OK-licensed papers: parser test 16; gap dev 13, gap test 13 (disjoint); synthesis 21 across 3 topics (8/8/5), seed 42 | per-paper **OK** (licence verified per `corpus_manifest.csv`) | `results/M1-005/manifest_summary.json` |

**Licence constraint restated:** only datasets whose registry status permits
research use may be used. At dataset level only LimitGen is cleared
(`CC-BY-4.0`). arXiv, PubMed, SciTLDR, Multi-XScience and BAGELS are
`UNKNOWN` → `is_use_permitted` returns false for every use, so their content
must not be downloaded, trained on, evaluated on, or redistributed until a
human records a known licence in `m1/data/licence_registry.yaml`. Per-paper
cleared arXiv records in `m1/data/corpus_manifest.csv` are the allowed
workaround for arXiv text (19 shortlist OK + 7 targeted extra OK; 11
restricted shortlist papers excluded — `results/M1-003/summary.json`).

## 2. Per-dataset decisions, splits, sample sizes, preprocessing, issues

### 2.1 arXiv / PubMed long-summarisation subset (`arxiv`, `pubmed`)

- **Use:** `none` for now. Dataset-level licence is **UNKNOWN** for both
  configurations (`armanc/scientific_papers`; HF metadata `license:unknown`).
  The original GitHub repository's Apache-2.0 licence covers code, not article
  texts. Do not download or evaluate either long-summarisation configuration
  until a human records a known licence permitting research use.
- **Split used:** none. Published counts (from
  `Gnana Prasuna/reference/M1_1_DATASET_AND_LICENSING_REPORT.md`, not
  independently re-verified here): arXiv train 203,037 / validation 6,436 /
  test 6,440 (total 215,913); PubMed train 119,924 / validation 6,633 / test
  6,658 (total 133,215). The M1.1 pilot of 10 records found 3
  `excluded_unclear` and 7 `pending_review`, none cleared.
- **Sample size / seed:** 0 items; seed 42 reserved for any future cleared
  subset.
- **Preprocessing (if later cleared):** input is `article_text`; target is
  `abstract_text`; remove the abstract text from the input before
  summarising (M1.1/M1.2 rule, enforced by an 8-gram leak check in BL-005);
  strip `<S>`/`</S>` sentinel tokens and section markers; normalise
  whitespace.
- **Known issues:** licence unknown at dataset level; individual PubMed
  articles carry article-specific licences; no dataset download was
  performed for M1-006.
- **Registry cross-ref:** `m1/data/licence_registry.yaml` ids `arxiv`,
  `pubmed` (accessed 2026-12-18).

### 2.2 SciTLDR (`scitldr`)

- **Use:** `none`. Dataset-level licence is **UNKNOWN**
  (`allenai/scitldr`; HF metadata `license:unknown`). The repository's
  Apache-2.0 licence covers code and does not establish rights to underlying
  arXiv text or crowd-written summaries. No SciTLDR inspection report exists
  on this branch (`m1/reports/M1_AUDIT.md` §9 note 9: script
  `inspect_scitldr.py` is NOT-RERUN; M1-006 must document decision and
  licence).
- **Split used:** none.
- **Sample size / seed:** 0 items; seed 42 reserved.
- **Preprocessing (if later cleared):** source = paper text/abstract minus
  the target summary; target = TL;DR summary; whitespace normalisation;
  leak check that the target is not contained in the input.
- **Known issues:** licence unknown; no local inspection report; code
  licence does not cover data.
- **Registry cross-ref:** `m1/data/licence_registry.yaml` id `scitldr`.

### 2.3 Multi-XScience (`multixscience`, HF `allenai/multixscience_dense_max`)

- **Use:** `none`. Dataset-level licence is **UNKNOWN** (HF card
  `license:unknown`); the original `yaolu/Multi-XScience` GitHub repository
  is MIT for code, which does not clear the third-party paper abstracts in the
  dataset and conflicts with the HF card. Mandatory evaluation use of the
  dataset is PENDING-EXTERNAL until a human confirms the licence.
- **Split used:** none. Published statistics verified by
  `results/M1-001/external_checks.json` (`multixscience_hf_size`): 40,528
  rows total — train 30,369 / validation 5,066 / test 5,093; the `dense_max`
  test inputs were replaced by dense-retriever results per the HF card.
- **Sample size / seed:** 0 items; seed 42 reserved.
- **Preprocessing (if later cleared):** fields `aid`, `mid`, `abstract`,
  `related_work`, `ref_abstract`; target `related_work`; source is the
  `abstract` plus referenced-paper abstracts (`ref_abstract.abstract` with
  citation markers removed); input must not contain the target `related_work`
  (8-gram leak check); citation markers need stripping/normalisation.
- **Known issues:** licence unknown; dataset contains abstracts only, not
  full papers; no explicit gap labels (related-work sections are not gap
  annotations); `dense_max` test inputs use a dense retriever; mandatory
  Multi-XScience evaluation in later modules stays blocked until cleared.
- **Registry cross-ref:** `m1/data/licence_registry.yaml` id
  `multixscience`.

### 2.4 BAGELS (`bagels`)

- **Use:** `none` now; intended future use is `gap-eval` only if the licence
  is cleared by a human. Licence is **UNKNOWN/PENDING-EXTERNAL**
  (`IbrahimAlAzhar/limitation-generation-dataset-bagels`; HF metadata
  `license:other` with no terms; BAGELS paper states no dataset licence;
  GitHub LICENSE API 404). The loader fails closed
  (`ensure_bagels_permitted` → `DatasetLicenceError`).
- **Split used:** ID-level deterministic split manifest only
  (`m1/data/bagels_split_manifest.csv`), generated from the public HF file
  listing at pinned revision
  `cf1c39780540695b86e20950fdcdc465e01fe496` **without downloading any
  content**: 13,986 JSON items across 8 folders, dev 6,993 / test 6,993,
  seed 42. Per-folder counts are in
  `results/M1-007/bagels_split_summary.json`.
- **Sample size / seed:** 0 content items used; 13,986 IDs reserved; seed 42.
- **Preprocessing (if later cleared):** read JSON per item; normalise
  `Title`, `abstractText`, `Limitation` (author limitation) and
  `Reviewer Comment`; `Author Limitation` and `Reviewer Comment` are task
  views, not gap categories — map by content or leave `mapped_label = null`
  (`m1/LABEL_MAPPING.md` §4); whitespace normalisation.
- **Known issues:** licence unknown (blocker); counts are JSON file counts,
  not confirmed unique papers; some folders are `no_limitation`; no
  canonical category labels; review comments are not pre-filtered
  limitations.
- **Registry cross-ref:** `m1/data/licence_registry.yaml` id `bagels`.

### 2.5 LimitGen (`limitgen`)

- **Use:** `gap-eval` — optional external limitation-evaluation supplement
  for limitation identification/classification (BL-011/012); not a training
  corpus for M3 summarisers. Licence **CC-BY-4.0** (paper arXiv:2507.02694
  p. 10; attribution required) is the only dataset-level clearance in the
  registry; loader gate `ensure_limitgen_permitted("evaluation")` passes.
- **Split used:** deterministic per-subset dev/test at the **paper id**
  level (`m1/data/limitgen_split_manifest.csv`; seed 42, hash-ranked
  alternating): LimitGen-Syn 221 dev / 221 test papers; LimitGen-Human 500
  dev / 500 test papers. Every comment/record inherits its paper's split.
- **Sample size:** 7,046 items from `m1/data/external_limitations_eval.jsonl`
  — 1,000 Syn items (one `ground_truth` per annotated paper/category) and
  6,046 Human comments; item split counts Syn dev 493 / test 507, Human dev
  2,992 / test 3,054. Seed 42. Pinned revision
  `b31bf061d6a111245ce97e51792fdcd7e0eb9233`.
- **Preprocessing:** fetched only 11 `syn/sections/<category>.json` and
  `human/classified_limitations.json` into ignored `data/limitgen/`;
  whitespace-normalised text; Syn `text = ground_truth`, `context =
  element`; Human `text` = each non-empty comment; category → mapped label
  via `m1/LABEL_MAPPING.md` / `src/csmc07/data/mapping.py`.
- **Known issues / mapping lossiness:** 750/1,000 Syn and 3,912/6,046 Human
  items have a non-null canonical label; `null` items (Syn `review`,
  `citation`, `description`; Human `experimental design`) are deliberate and
  require human adjudication. No item maps to `Application Gap` or
  `Future Scope Gap`. Human categories are reviewer limitations, not
  author-stated gaps. Syn categories map at subtype level (e.g. `replace`
  could border Application Gap). HF dataset card has no license metadata
  (caveat recorded in registry; paper statement authoritative). See
  `results/M1-007/external_eval_summary.json` for all counts.
- **Registry cross-ref:** `m1/data/licence_registry.yaml` id `limitgen`;
  `config/settings.yaml` `evaluation_datasets: [limitgen]`.

### 2.6 Recent-paper test set (`recent_test`) — planned in M1-009

- **Use:** `summarisation-eval` (held-out, contamination-controlled test set
  for M3 summarisers).
- **Split used:** **test only**; never train/validate on it. Separately kept
  free of overlap with training corpus ids/titles (8-gram guard) per M1-009.
- **Sample size / seed:** target ≥30 papers, aim 50; seed 42; published
  after the maximum of all evaluated models' pre-training cut-offs plus a
  safety margin (exact cutoffs, source URLs and the computed margin go in
  `m1/reports/CONTAMINATION_CONTROL.md`).
- **Licence status:** per-paper arXiv licence `OK` only (shortlist observed
  CC BY 4.0 / CC BY-SA 4.0); restricted/unknown excluded. `recent_test` has
  no dataset-level licence registry entry; licence is checked per paper at
  collection time (with `pdf_sha256` recorded in `m1/data/recent_test_set.csv`).
- **Preprocessing:** source is the paper body without the abstract; target
  is the abstract; whitespace normalisation; 8-gram leak check against
  sources; no abstract text in input.
- **Status:** **PENDING** — M1-009 creates `m1/data/recent_test_set.csv` and
  `m1/reports/CONTAMINATION_CONTROL.md`. BL-005 should read that CSV once it
  exists (columns: `arxiv_id, doi, title, submitted_date, category,
  licence_status, pdf_sha256, has_abstract, n_pages`).

### 2.7 Own seed corpus (`own_corpus`, `m1/data/corpus_manifest.csv`)

- **Use:** `summarisation-eval` + `gap-eval` + parser test set + synthesis
  subset. This is the M1-005 frozen corpus of 26 OK-licensed arXiv papers
  (19 from the M1-004 shortlist + 7 targeted extras; 12 extras checked → 7
  OK / 5 RESTRICTED). All 26 PDFs verified `%PDF` with SHA-256; PDFs live in
  ignored `data/corpus_pdfs/` and are never committed.
- **Splits used (seed 42, deterministic hash assignment):**
  - parser test set: 16 papers (`in_parser_testset=true`);
  - gap dev: 13 papers (`in_gap_dev=true`), gap test: 13 papers
    (`in_gap_test=true`), disjoint (overlap 0);
  - synthesis subset: 21 papers across 3 topics — `limitations_and_gaps` 8,
    `summarization_evaluation` 8, `scientific_literature` 5.
  Exact ids are in `results/M1-005/manifest_summary.json`.
- **Sample size / seed:** 26 papers total; seed 42.
- **Preprocessing (for BL-005 summarisation eval):** target = paper abstract;
  source = paper body **with the abstract removed** (extract via the M2 PDF
  parser, title/abstract/body separation); enforce an 8-gram overlap test
  proving the abstract target is not present in the input source; whitespace
  normalisation. For gap eval use full text section provenance; for synthesis
  use the topic-tagged subset.
- **Known issues:** 26 papers is below the BL-005 "≥30 project papers"
  target — M1-009's recent test set is expected to add held-out papers; 11
  restricted shortlist papers were excluded; 6 shortlist papers have prior
  manual `INCLUDE` prefill (Y) but shortlist approval remains
  `PENDING-HUMAN` (`m1/reports/M1_SHORTLIST_APPROVAL.md`); per-paper licence
  and SHA-256 are recorded per row; `doi=N/A` when no DOI exists.
- **Registry cross-ref:** no dataset-level entry; per-row
  `licence_status=OK` + `licence_evidence_url` in
  `m1/data/corpus_manifest.csv`; licence evidence gathered by M1-003.

## 3. BL-005 implementation recipe (sufficient from this file alone)

1. **Dataset allowlist:** consult `config/settings.yaml`
   `evaluation_datasets` (currently `[limitgen]`) and
   `m1/data/licence_registry.yaml`. Do not load `arxiv`, `pubmed`, `scitldr`,
   `multixscience`, or `bagels` content; their `use` is `none` and the
   fail-closed loader gate (`csmc07.licences.is_use_permitted`) must reject
   them.
2. **`own_corpus` summarisation-eval (`data/eval/summ_own_corpus.jsonl`):**
   read `m1/data/corpus_manifest.csv`; for every `licence_status=OK` row
   parse `data/corpus_pdfs/<arxiv_id>.pdf`, emit
   `{id: corpus_id, source_text: body_without_abstract, reference: abstract,
   split: "test"|"dev"}` using the manifest flags (the whole 26-paper corpus
   is available; record which split subset is exported). Seed 42; assert the
   8-gram overlap leak check passes.
3. **`recent_test` summarisation-eval (`data/eval/summ_recent_test.jsonl`):**
   after M1-009, read `m1/data/recent_test_set.csv` (only
   `licence_status=OK`, `has_abstract=true`), parse each PDF from ignored
   storage, emit the same JSONL schema with `split: "test"`; assert no
   8-gram overlap with any corpus/training source.
4. **LimitGen external gap eval (`data/eval/gap_limitgen.jsonl`):** copy/load
   `m1/data/external_limitations_eval.jsonl` as-is (already contains
   `text, source_dataset, mapped_label, subset, split, source_category,
   mapped_discourse`); report metrics on non-null `mapped_label` items only
   and report `null` count separately; use the frozen dev/test split; seed 42.
5. **Skipped datasets:** SciTLDR, Multi-XScience, arXiv/PubMed subset and
   BAGELS are skipped/documented above with exact licence blockers; record
   them as skipped in `results/BL-005/manifest.json`.

## 4. Registry cross-reference table

| Registry id | `licence_spdx` | `commercial_ok` / `redistribution_ok` / `derivative_ok` | `evidence_url` | Decision |
|---|---|---|---|---|
| `arxiv` | `UNKNOWN` | null / null / null | https://huggingface.co/datasets/armanc/scientific_papers | none (dataset-level) |
| `pubmed` | `UNKNOWN` | null / null / null | https://huggingface.co/datasets/armanc/scientific_papers | none (dataset-level) |
| `scitldr` | `UNKNOWN` | null / null / null | https://huggingface.co/datasets/allenai/scitldr | none |
| `multixscience` | `UNKNOWN` | null / null / null | https://huggingface.co/datasets/allenai/multixscience_dense_max | none |
| `bagels` | `UNKNOWN` | null / null / null | https://huggingface.co/datasets/IbrahimAlAzhar/limitation-generation-dataset-bagels | none / blocked gap-eval |
| `limitgen` | `CC-BY-4.0` | true / true / true | https://arxiv.org/abs/2507.02694 | gap-eval |

## 5. Human sign-off

- Guide name: ______________________
- Decision (approve / approve with changes / revise): ______________________
- Date: ______________________

**PENDING-HUMAN:** no signature has been fabricated or recorded in this
repository. Any change to the `use` decisions for UNKNOWN-licensed datasets
must be accompanied by a human-recorded licence in
`m1/data/licence_registry.yaml` first.
