# TESTING_AND_EVALUATION_PLAN.md

**Rule: no results are provided here.** Every experiment below must be actually run; outputs saved under `results/<task>/` with env dump, commit hash, seeds, and raw predictions.

## 1. Software testing

| Level | Scope | Tooling | Where |
|---|---|---|---|
| Unit | validators, heading normaliser, TEI converter, normaliser, dedup, chunker, thresholds | pytest | `tests/unit` |
| Contract | each stage output validates against Pydantic schemas | pytest | `tests/contracts` |
| Characterisation | legacy `gap_engine` output frozen on 3 PDFs before refactor | pytest + golden JSON | `tests/characterization` |
| Integration | upload→parse→analyze; search→dedup→fetch→parse; GROBID down→fallback | pytest + docker | `tests/integration` |
| API | all endpoints incl. error codes | FastAPI TestClient | `tests/api` |
| HTTP mocking | Semantic Scholar 200/429/500/timeouts/missing fields | `responses`/`respx` + recorded fixtures | `tests/fixtures/s2/` |
| Performance | time/paper per parser, memory, batch of 20 | script | `results/FIN/perf.json` |
| Robustness | corrupt PDF, encrypted, scanned, 0-page, huge, non-English | pytest parametrise | |

Coverage target: ≥ 80% line coverage on `src/csmc07` excluding `api` glue (report only; not a research claim).

## 2. M1 evaluation
Not model evaluation; completeness checks: every dataset has card (fields, splits, size, licence+evidence URL, access date); licence registry has no `UNKNOWN` for datasets actually used; shortlist items each have licence status + inspector initials.

## 3. M2 evaluation

### 3.1 Parser comparison (M2-030)
Test set: ≥ 10 PDFs (target 15) chosen to vary: single/double column, arXiv vs publisher, with tables/equations, one scan-like, ≥ 2 reference styles; include the 4 reference PDFs in the repo.
Manual ground truth for each (JSON): title, authors, abstract, section headings list, reference count, 10 sampled reference titles.
Metrics per parser:
- Title exact/normalised match; author set F1; abstract token-F1 (and ROUGE-L).
- Section heading precision/recall (normalised string match, fuzzy ≥ 90).
- Reference count error |pred−gold|/gold; reference title match rate on sampled refs.
- Body-text quality: character-level similarity of 3 sampled pages vs manually corrected text (`rapidfuzz`); manual 1–3 readability rating of 3 random paragraphs/paper (record reviewer).
- Column-order errors (manual flag).
- Failure rate; seconds/paper (median, p95).
Report table per field and winner; justify router policy. Include confidence caveat: n≈10–15, report per-paper rows, no significance claims.

### 3.2 Retrieval (M2-044)
Not a retrieval-benchmark claim. Use 10 topic queries (derived from M1 shortlist topics) and record: results count, % with abstract, % with DOI, % with OA PDF URL, duplicate rate before/after dedup, API errors. Manually judge top-10 relevance for 5 queries (binary, one reviewer; Precision@10), documenting criteria. Dedup: build 50 record-pair set (25 true duplicates incl. arXiv/DOI variants, 25 near-miss different papers) → report precision/recall of dedup rule.

## 4. M3 evaluation [ASSUMED scope]

### 4.1 Summarisation (T5 vs BART vs PEGASUS)
- **Datasets:** licence-checked per M1-006. Scientific-domain: arXiv/PubMed summarisation (abstract as reference) and SciTLDR (TLDR) if licences permit; subsample test split (e.g., 200 articles, fixed seed) because of CPU cost. Optionally ≤ 30 papers from the project's own corpus (abstract as reference; remove abstract from input).
- **Splits:** use official test splits; no tuning on test. If any fine-tuning (OPT, needs Q-06) use official train/validation; report validation for selection, test once.
- **Conditions:** (a) truncation to model max length; (b) section-aware chunk+hierarchical; same decoding params per model documented (beam 4, length penalties, min/max length).
- **Metrics:** ROUGE-1/2/L F1, BERTScore F1 (e.g. `roberta-large` or `microsoft/deberta-xlarge-mnli`; state which), compression ratio, latency/summary, peak RAM. [OPT] NLI factuality (SummaC) on 50 summaries.
- **Statistics:** bootstrap 95% CI over documents (1000 resamples); paired bootstrap between models.
- **Human evaluation (BL-007):** 30 summaries × 3 systems, ≥ 2 raters, 1–5 scales: faithfulness, coverage, coherence, usefulness for literature review; blind & shuffled; report mean, inter-rater agreement (Cohen's κ or Krippendorff α).
- **Error analysis:** categorise ≥ 50 outputs: hallucination, omission, redundancy, wrong numbers, truncation artefacts (cf. handover §13 error types).
- **Baselines:** Lead-3 / first-k sentences, random sentences, abstract-as-summary sanity (leak check).

### 4.2 Gap engine / extraction (BL-011, BL-012)
- **Labelled set:** ≥ 200 sentences from ≥ 20 papers not used for anchor design; labels: {contribution, methodology, limitation, future_work, none} for discourse; for limitation/future sentences additionally {5 gap categories, none}. Two annotators, written guideline, κ reported; adjudicate disagreements. Seed negatives from regular sentences (≥ 40%).
- **Optional external supervision:** BAGELS/LimitGen items if licence/format permit (M1-007) — report separately.
- **Split:** 50% development (tune thresholds/anchors) / 50% held-out test; never tune on test.
- **Baselines:** keyword/regex cue baseline; MiniLM anchor method (current); SciBERT/SPECTER embedding ablation; [OPT] zero-shot NLI classifier.
- **Metrics:** per-class precision/recall/F1, macro-F1, confusion matrix; threshold sweep (PR curve) to set min similarity; calibration plot if "confidence" is to be claimed (otherwise keep `similarity_score`).
- **Existing 20-sentence benchmark:** keep as smoke test only.

### 4.3 Cross-paper comparison & gap synthesis (BL-023)
- Corpus: ≥ 3 topics × 5–8 papers.
- Evidence validity: for each reported cross-paper gap, rater checks each cited sentence really expresses a limitation/future-work (precision of evidence); and whether the cluster label is representative (1–3).
- Usefulness: 2–3 rater judgments "would this help writing a research-gap paragraph?" (1–5); compare to baseline = top-k limitation sentences without clustering.
- Ablation: clustering threshold sweep; effect on #gaps, avg support.
- Stated limitation: cannot establish truth/novelty of a gap, only evidence support.

## 5. Reproducibility package
`requirements.lock`, Docker image tags/digests (GROBID version), seeds, `scripts/run_all_experiments.sh`, raw outputs, `env.json`, dataset versions/hashes, README "reproduce results".

## 6. Performance testing
Batch of 20 PDFs on the 16 GB CPU laptop: wall time per stage, peak RSS, GROBID throughput; summariser latency per model; report medians. No claimed targets; record and flag outliers.

## 7. Threats to validity (must appear in final report)
Small n; single-domain bias (CS/NLP papers); abstract-as-reference leakage; ROUGE limitations; annotator subjectivity; API drift (Semantic Scholar); PDF layout variance; models pretrained on news (BART-cnn) vs scientific text.


---
## OVERRIDE 2026-12-18 — official M2/M3 evaluation (this supersedes §4.2–§4.3 and the M3 parts of §4.1)
- **M2 official metric:** section-split accuracy (see M2 addendum) for PyMuPDF, GROBID and papermage on the human-verified gold set; plus metadata/reference metrics in §3.1.
- **M3 official evaluation:** fine-tuned T5/BART/PEGASUS at equal budgets (M3-104), section-wise summarise-then-combine (M3-108), LED/LongT5 (M3-109), local LLM (M3-110). Metrics: ROUGE-1/2/L, BERTScore, training time, parameter counts (+ latency, peak memory). Splits/sizes from `m1/reports/PROTOCOL.md`; val for any tuning, test once; bootstrap 95% CI; paired bootstrap vs best; seeds reported. Recent-paper contamination-controlled set (M3-112). Human evaluation and factuality (AlignScore/SummaC) belong to official **M8** — out of scope now; if a quick sanity check is desired, mark OPTIONAL.
- Gap-engine labelled evaluation, cross-paper synthesis evaluation: official **M5/M6/M8**, out of scope now.
