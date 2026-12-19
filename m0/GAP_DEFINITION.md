# Operational definition of a "research gap" (M0-002 / official 0.4)

**Status:** draft for Review I; human guide sign-off required (blank at end).

## 1. Definition (falsifiable)
A **potential research gap** is a statement that a study's scope, method, data, evaluation, or application is limited/unaddressed, or that future work is needed, **and that is explicitly supported by at least one evidence sentence in one or more papers**. Each recorded gap item must carry:

- `source_paper_id` (stable paper/corpus identifier), `section` and `evidence_quote` or character/page offsets pointing to the supporting sentence(s);
- `gap_text` (a short paraphrase of the limitation/future-work statement);
- `category` in the five-category taxonomy below;
- `status`: `single_paper_limitation` (evidence in one paper), `future_scope` (forward-looking statement), or `cross_paper` (recurring across ≥2 independent papers);
- `evidence_span_verified` (boolean from an automated substring/offset check).

A **cross-paper gap** is a statement recurring across **≥2 independent papers** (semantic match or manually adjudicated equivalent) **or**, as in the official module 6.4, a cluster of limitation/future-work statements not addressed by later citing papers. Absence of later citation evidence is **not** proof of novelty; it is a scope-limited finding that must state the citation window and corpus used.

**Falsifiability test for a reviewer:** given `source_paper_id` and the offsets/quote, open the paper and check that the sentence exists, supports the paraphrase, and is assigned the declared category. If the quote is missing, does not support the paraphrase, or the category is wrong, the gap item is rejected. Cross-paper claims must list all supporting papers and the matching rule; novelty claims are not accepted without a documented citation search.

## 2. Mapping to the existing prototype's five categories
| Category | Operational rule (when to assign) | Typical linguistic cues |
|---|---|---|
| **Methodological** | The study's approach, assumptions, data-quality handling, or technique is stated to be limited/inapplicable, or a better method is proposed. | "method", "approach", "rely on", "unreliable", "assumption" |
| **Dataset** | Lack of data, limited dataset coverage, dataset bias, or missing benchmark/split. | "dataset", "corpus", "generalizability", "benchmark" |
| **Evaluation** | Missing/inadequate metrics, baselines, ablation, validation, or reporting practice. | "evaluate", "baseline", "metric", "ablation", "underreport" |
| **Application** | Limited real-world use, deployment, domain transfer, or practical applicability. | "real-world", "practical", "domain", "application", "deployment" |
| **Future-Scope** | Explicit future-work direction or out-of-scope input/modality/time span not evaluated. | "future work", "does not include", "we leave", "extension", "beyond the scope" |

Mapping from external labels: LimitGen aspects map as Methodology→Methodological; Experimental Design (limited/inappropriate datasets, no ablation, insufficient baselines)→Dataset or Evaluation; Result Analysis→Evaluation; Literature Review→Methodological unless it concerns application scope. Clarity/Others map to `null`/unmapped unless a human adjudicates. BAGELS author-vs-review limitations are task views, not gap categories; map by content or leave `null`. Record ambiguity rather than force a single label.

The frozen, machine-enforced implementation of this mapping (per subtype, with lossiness notes and `null` policy) is `m1/LABEL_MAPPING.md` and `src/csmc07/data/mapping.py` (M1-007).

## 3. What is NOT claimed
- **Not novelty:** "gap" means an evidence-backed limitation or open direction, not a claim that no one has addressed it. Novelty requires a documented literature/citation search beyond this definition.
- **Not truth:** LLM-generated limitation/future-work statements are hypotheses; the definition requires textual evidence, not that the limitation is factually correct or important.
- **Not author intent:** reviewer-mentioned limitations and LLM-inferred future work are labelled by their source, not attributed to authors.
- **Not cross-paper automatically:** one paper's limitation is not a field-wide gap until recurrence/unsupported-cluster checks pass.
- **Not a substitute for M4–M6:** this file defines the concept only; extraction, clustering and citation checking are later modules.

## 4. Five worked examples (quotes ≤15 words; verified in local source texts)
All quotes were substring-checked against the local extracted paper texts on 2026-12-18 (`results/M0-002/quote_check.txt`); page numbers refer to the local PDF page markers.

| # | Source (page/table) | Exact quote (≤15 words) | Category | Why it qualifies / what evidence a reviewer checks |
|---|---|---|---|---|
| 1 | LimitGen, Table 1, p. 4 | "The data collection method is unreliable, potentially introducing bias" | Methodological | The taxonomy explicitly states a limitation of data collection in a study. Reviewer checks Table 1 row "Low Data Quality" and that the mapped gap text matches the quote. |
| 2 | LimitGen, Table 1, p. 4 | "Rely on limited datasets, which may hinder the generalizability and robustness" | Dataset | States limited datasets reduce generalizability/robustness. Reviewer checks Table 1 row "Limited Datasets". |
| 3 | BAGELS, p. 1 | "authors often underreport limitations in their papers" | Evaluation | States a reporting/evaluation-practice limitation in scholarly communication. Reviewer checks abstract/introduction wording and accepts the reporting→Evaluation mapping (or records disagreement). |
| 4 | LimitGen, p. 3 | "LLM-generated reviews often suffer from generic and paper-unspecific content" | Application | Identifies a practical limitation of using LLM-generated reviews in peer review. Reviewer checks paragraph 2.1 and accepts or remaps to Methodological. |
| 5 | LimitGen, Limitations, p. 10 | "this study does not explore advanced RAG techniques" | Future-Scope | Explicit out-of-scope limitation followed by a suggested future direction (advanced retrieval methods). Reviewer checks the Limitations section on p. 10. |

**Quote verification summary:** 5/5 exact quotes found verbatim in the local source texts; 5/5 quotes ≤15 words; 5/5 assigned to one of the prototype's five categories. This is a mapping example, not gold labels for M5.

## 5. Human guide sign-off
- Guide name: ______________________
- Decision (approve / approve with changes / revise): ______________________
- Date: ______________________
- Comments: ____________________________________________________________

**PENDING-HUMAN:** no signature has been fabricated or recorded in this repository.
