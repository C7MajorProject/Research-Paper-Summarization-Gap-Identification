# External label mapping to CSM-C07 gap taxonomy (M1-007)

**Status:** frozen for M1-007 / BL-011; ambiguous categories remain `null` for
human adjudication.

This file is the stable mapping reference shared by:

- `m0/GAP_DEFINITION.md` §2 (conceptual taxonomy and mapping rules);
- `src/csmc07/data/mapping.py` (machine-enforced mapping used by the loaders);
- `m1/data/external_limitations_eval.jsonl` (M1-007 evaluation supplement);
- `m1/reports/M1_007_GAP_EVAL_DECISION.md` (decision record).

## 1. Canonical taxonomy

The five gap categories are the ones declared in `csmc07.schemas` /
`m0/GAP_DEFINITION.md` §2 (contract v1):

1. `Methodological Gap`
2. `Dataset Gap`
3. `Evaluation Gap`
4. `Application Gap`
5. `Future Scope Gap`

Discourse type for external limitation texts is `limitation`
(`mapped_discourse = "limitation"`); future-work items would be
`future_work` (none are produced by LimitGen).

## 2. LimitGen-Syn (11 human-designed limitation subtypes)

Source: `yale-nlp/LimitGen`, revision
`b31bf061d6a111245ce97e51792fdcd7e0eb9233`, `syn/sections/<category>.json`.
Each JSON file gives `element` (the perturbed section element) and
`ground_truth` (a rewritten limitation statement). The evaluator item `text`
is `ground_truth`; `context` is `element`.

| LimitGen-Syn category | Paper definition (LimitGen README) | `mapped_label` | `mapped_discourse` | Lossiness / rationale |
|---|---|---|---|---|
| `data` | Low Data Quality: data-collection method unreliable/bias, lacking preprocessing | `Methodological Gap` | `limitation` | Matches `m0/GAP_DEFINITION.md` worked example 1; data-quality handling is Methodological. A reader could argue Dataset Gap, but the definition names the collection method. |
| `inappropriate` | Inappropriate Method: methods unsuitable for the research question | `Methodological Gap` | `limitation` | Direct methodological limitation. |
| `baseline` | Insufficient Baselines | `Evaluation Gap` | `limitation` | Evaluation practice (baselines). |
| `ablation` | Lack of Ablation Studies | `Evaluation Gap` | `limitation` | Evaluation practice (ablation). |
| `analysis` | Limited Analysis / insufficient evaluation metrics | `Evaluation Gap` | `limitation` | Evaluation practice (analysis). |
| `metric` | Insufficient Metrics | `Evaluation Gap` | `limitation` | Evaluation practice (metrics). |
| `dataset` | Limited Datasets: narrow datasets hinder generalisability/robustness | `Dataset Gap` | `limitation` | Matches `m0/GAP_DEFINITION.md` worked example 2; data coverage is Dataset. |
| `replace` | Inappropriate Datasets: data does not reflect target task/real world | `Dataset Gap` | `limitation` | Data-selection limitation. Could border Application Gap when the wording is about real-world deployment; label at category level is Dataset. |
| `review` | Limited Scope of Review/literature | `null` | `limitation` | Ambiguous between Methodological Gap and Future Scope Gap; not guessed. |
| `citation` | Irrelevant Citations | `null` | `limitation` | Citation-practice issue with no unambiguous canonical category; not guessed. |
| `description` | Inaccurate Description of existing methods | `null` | `limitation` | Ambiguous between Methodological Gap and other categories; not guessed. |

Mapping lossiness: mapping is at the *subtype* level, not the sentence level.
A subtype mapped to one canonical category can still contain sentences that
fit another category (e.g. `replace` mentioning deployment), and the three
`null` subtypes must be adjudicated (`m0/GAP_DEFINITION.md`: "Record ambiguity
rather than force a single label").

## 3. LimitGen-Human (4 reviewer limitation categories)

Source: `yale-nlp/LimitGen` revision
`b31bf061d6a111245ce97e51792fdcd7e0eb9233`,
`human/classified_limitations.json`. Each paper maps to
`limitations: {category: [comment, ...]}`. One item is emitted per non-empty
comment with `text` = comment and `mapped_discourse = "limitation"`.

| LimitGen-Human category | `mapped_label` | `mapped_discourse` | Lossiness / rationale |
|---|---|---|---|
| `methodology` | `Methodological Gap` | `limitation` | `m0/GAP_DEFINITION.md` §2: Methodology → Methodological. |
| `experimental design` | `null` | `limitation` | Covers limited/inappropriate datasets, no ablation and insufficient baselines; `m0/GAP_DEFINITION.md` maps it to Dataset **or** Evaluation depending on content. Category-level label is ambiguous, left null. |
| `result analysis` | `Evaluation Gap` | `limitation` | `m0/GAP_DEFINITION.md` §2: Result Analysis → Evaluation. |
| `literature review` | `Methodological Gap` | `limitation` | `m0/GAP_DEFINITION.md` §2: Literature Review → Methodological unless it concerns application scope. Comments about application scope could be Application/Future Scope Gap; mapping is **lossy** and flagged in each item's `mapping_note`. |

## 4. BAGELS (no canonical category labels)

Source: `IbrahimAlAzhar/limitation-generation-dataset-bagels`, revision
`cf1c39780540695b86e20950fdcdc465e01fe496`.

BAGELS records do not carry a gap category. `Author Limitation` and
`Reviewer Comment` are **task views**, not gap categories
(`m0/GAP_DEFINITION.md` §2: "BAGELS author-vs-review limitations are task
views, not gap categories; map by content or leave `null`"). Therefore:

| BAGELS view | `mapped_label` | `mapped_discourse` | Rationale |
|---|---|---|---|
| `author_limitation` | `null` | `limitation` | No source category; content-level mapping requires a human or validated classifier. |
| `reviewer_comment` | `null` | `limitation` | Same; reviewer comments may include strengths/questions and are not pre-filtered as limitations. |

BAGELS content is **not downloaded or included** in
`m1/data/external_limitations_eval.jsonl` because the dataset licence is
`UNKNOWN` (`PENDING-EXTERNAL`; see `m1/data/licence_registry.yaml`). The
mapping policy above is encoded in `BAGELS_VIEW_TO_DISCOURSE` in
`src/csmc07/data/mapping.py` for future use if the licence is cleared.

## 5. Machine enforcement and coverage evidence

- `src/csmc07/data/mapping.py` holds `GAP_CATEGORIES`,
  `LIMITGEN_SYN_MAP`, `LIMITGEN_HUMAN_MAP`, `map_limitgen_label()` and
  `BAGELS_VIEW_TO_DISCOURSE`; unknown categories raise `KeyError`.
- The build script `m1/scripts/build_limitgen_eval.py` writes:
  - `m1/data/limitgen_split_manifest.csv`
  - `m1/data/external_limitations_eval.jsonl`
  - `results/M1-007/external_eval_summary.json` (authoritative counts,
    per-category and per-mapped-label counts, mapping coverage, SHA-256).
- The BAGELS ID-only split manifest is generated by
  `m1/scripts/build_bagels_split_manifest.py`; summary is
  `results/M1-007/bagels_split_summary.json`.

## 6. Human sign-off

- Guide name: ______________________
- Decision (approve / approve with changes / revise): ______________________
- Date: ______________________

**PENDING-HUMAN:** no signature has been fabricated or recorded in this
repository; mappings to `null` are deliberately left unmapped until human
adjudication.
