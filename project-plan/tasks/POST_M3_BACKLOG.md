# POST_M3_BACKLOG.md — NOT part of the current build (official M4–M9 reference only)

> **Superseded scope note (2026-12-18):** this file was written when M3 was assumed to be "extraction + comparison + gap synthesis + UI". The official M3 is **model comparison** (see `tasks/M3_EXECUTION_TASKS.md`). The tasks below (IDs renamed `BL-xxx`) roughly correspond to official **M4** (structured summary), **M5/M6** (limitations, gap map), **M7** (multi-paper comparison), **M8** (evaluation/human study) and **M9** (web app). Use them only as design input when those modules start. Do **not** implement them in the M0–M3 build. Note: official M5/M6 use BAGELS code, RAG with Semantic Scholar, BERTopic and "gap = cluster not addressed by later citing papers" — the clustering design in BL-022 differs and must be revised.
> `BL-000` ("confirm M3 scope") is resolved; ignore it.

# M3_EXECUTION_TASKS.md — Downstream analysis, evaluation, UI

> ⚠ **M3's official definition was not available to the planner.** Scope here is ASSUMED from the project abstract outcomes (handover §1.2, §2.1, §2.3 last paragraph, §13). **BL-000 must run first** and may rewrite this file. R-07 (T5/BART/PEGASUS evaluation) is the only M3-ish item explicitly stated as required by the abstract.

Common DoD as in M2 file. Evidence (raw outputs, env.json, seeds) in `results/<ID>/`. Never write results into reports that were not produced by scripts.

---
## BL-000 — Confirm official M3 scope
- **Obj:** Obtain official M3 text (guide/team), compare to this file, amend tasks and `docs/OFFICIAL_REQUIREMENTS.md` §4.
- **Steps:** ask Q-02, Q-04, Q-05, Q-06, Q-07; record answers verbatim in `docs/M3_SCOPE_CONFIRMATION.md` with date and source; update module breakdown.
- **Accept:** document exists; every M3 task below is marked CONFIRMED / MODIFIED / DROPPED. If human unreachable, proceed with assumed scope but keep flag visible.
- **Depends:** none (human input).

## BL-001 — Summariser interface + chunker
- **Create:** `summarization/base.py` (`Summarizer` ABC: `name`, `checkpoint`, `summarize_text(text, params)->str`, `summarize(paper)->Summary`), `summarization/chunking.py::pack_text(text|sections, tokenizer, max_tokens, margin=64)`, `summarization/hier.py::hierarchical_summarize`.
- **Steps:** ALGORITHM_SELECTION §6; chunk at paragraph boundaries, fall back to sentence split if a paragraph exceeds limit; truncation strategy: first N tokens of abstract-free body in order intro→conclusion. Input policy: **abstract excluded** by default when evaluating against abstracts; include a flag.
- **Tests:** chunk lengths ≤ limit for 3 tokenizers; no text lost (concatenated chunks cover the input); deterministic output with seed using a tiny dummy model.
- **Accept:** interface used by BL-002/3/4; handles empty input (returns empty summary + error).
- **Depends:** BL-000, M2-001, M2-021 (for ParsedPaper).

## BL-002 / BL-003 / BL-004 — BART / T5 / PEGASUS adapters
- **Create:** `summarization/{bart,t5,pegasus}.py`; config keys under `summarization.models.<name>` (checkpoint, generation params).
- **Defaults:** BART `facebook/bart-large-cnn`; T5 `t5-base` (prefix `"summarize: "`) or `google/flan-t5-base` (decide in BL-000/Q; record); PEGASUS `google/pegasus-arxiv` (scientific) — also run `google/pegasus-large` only if time. ⚠ verify checkpoint names/availability on the Hugging Face hub at implementation time and log exact revision hashes.
- **Params (document identical policy):** `num_beams=4`, `no_repeat_ngram_size=3`, `length_penalty` per model card default, `max_new_tokens` per condition (chunk summary ≤ 128 tokens; final ≤ 256), `early_stopping=True`; greedy fallback on OOM.
- **Implementation notes:** `torch.inference_mode()`, `device=cpu` unless CUDA present, batch size 1–4, `low_cpu_mem_usage=True`; lazy load; free model between runs when RAM < 16 GB (explicit `del` + `gc.collect()`); store outputs with `Summary` schema incl. checkpoint+strategy+duration.
- **Errors:** model download failure → `ModelUnavailable` with instructions; OOM → retry smaller batch / truncate; input empty → skip.
- **Tests:** smoke test generating a summary from a 200-word text (marked `@pytest.mark.slow`); config validation; param logging; `Summary` validates.
- **Accept:** each adapter summarises one real ParsedPaper in both strategies; timings logged.
- **Depends:** BL-001.

## BL-005 — Summarisation evaluation dataset prep
- **Obj:** Produce fixed, licence-checked evaluation subsets.
- **Inputs:** `m1/reports/DATASET_DECISIONS.md`, registry.
- **Create:** `evaluation/datasets.py`, `scripts/prepare_summ_eval.py` → `data/eval/summ_{dataset}.jsonl` (`id, source_text, reference, split`) + `results/BL-005/manifest.json` (dataset name/version/hash, split sizes, sample size, seed 42, preprocessing).
- **Steps:** load via HF `datasets` (check licence per M1-006 first); test split only for final numbers; sample N=200 (configurable; reduce if CPU time too high, document); also build `own_corpus` set from ≥ 30 project papers using abstract as reference and body-without-abstract as source (leak check: assert abstract text not present in source via 8-gram overlap test).
- **Accept:** manifests exist; leak check test passes; skipped datasets documented with licence reason.
- **Depends:** M1-006, BL-000.

## BL-006 — Summarisation experiment runner
- **Create:** `evaluation/summ_metrics.py` (ROUGE-1/2/L F1 via `rouge-score`; BERTScore F1 via `bert-score` with named model; length stats), `evaluation/baselines.py` (lead-3, first-k tokens, random-3-sentences seed 42), `scripts/run_summ_experiments.py`.
- **Matrix:** models {bart,t5,pegasus} × strategy {truncate,chunk_hier} × datasets {from BL-005}; plus baselines. Cache generated outputs (`results/BL-006/outputs/{model}_{strategy}_{dataset}.jsonl`) so metrics can be recomputed without regenerating.
- **Stats:** per-document scores saved; bootstrap 95% CI (1000, seed 42); paired bootstrap between models; summary table `results/BL-006/summary.csv`.
- **Compute:** if CPU runtime exceeds budget, document a reduced N and/or run on Colab/Kaggle (record hardware); resumable (skip finished items).
- **Tests:** metric unit tests with known strings; resume logic; baseline determinism.
- **Accept:** complete matrix or documented partial with reasons; no number appears in any report without file source.
- **Depends:** BL-002, BL-003, BL-004, BL-005.

## BL-007 — Human evaluation protocol & materials
- **Create:** `docs/HUMAN_EVAL_PROTOCOL.md` (criteria: faithfulness, coverage, coherence, usefulness; 1–5 anchors; instructions; blinding), `scripts/make_human_eval_sheet.py` → CSV with shuffled anonymised systems for 30 papers, `scripts/score_human_eval.py` (means, κ/α).
- **Accept:** sheets generated; scoring script tested on synthetic ratings; **actual ratings must come from humans** — agent must not fill them.
- **Depends:** BL-006.

## BL-008 — Error analysis and model selection
- **Create:** `docs/M3_SUMMARISATION_REPORT.md`, `results/BL-008/error_annotations.csv`.
- **Steps:** sample ≥ 50 outputs stratified by model; annotate (agent drafts candidate flags automatically: numeric mismatch vs source, repeated n-grams; humans confirm) using taxonomy hallucination/omission/redundancy/grammar/truncation; combine quantitative + human results; choose default summariser for app with explicit trade-off statement; limitations.
- **Accept:** report includes tables from CSVs, CI, error categories, threats to validity (TESTING §7).
- **Depends:** BL-006, BL-007 (human ratings optional for first draft; mark pending).

## BL-010 — Gap-engine hardening
- **Obj:** Fix the known weaknesses (EXISTING_IMPLEMENTATION_AUDIT §B/D) while keeping API shape.
- **Modify:** `analysis/gap_engine.py`, `analysis/taxonomy.py` (config-driven anchors in `config/taxonomy.yaml`).
- **Changes (each independently switchable by config flag + individually evaluated in BL-012):**
  1. `tau_gap` minimum similarity for category assignment; below → `below_threshold=True` (not silently labelled).
  2. Heading prior boost for limitation/future-work candidates.
  3. Near-duplicate removal (cosine>0.9).
  4. Negation/hedge cues optional (e.g., "we do not", "left for future") keyword boosters.
  5. Rename misleading messages; remove "SciBERT" wording.
  6. Embedder pluggable (`analysis/embeddings.py`).
- **Tests:** unit tests for each flag; regression test: with all flags off output == M2-060 output.
- **Accept:** flags documented; default values chosen **only after BL-012 dev-set sweep**; until then defaults = legacy.
- **Depends:** M2-060.

## BL-011 — Labelled evaluation set for discourse & gap categories
- **Create:** `docs/ANNOTATION_GUIDELINES.md`, `data/eval/gap_labels/{dev,test}.jsonl`, `scripts/make_annotation_sheet.py`, `scripts/agreement.py`.
- **Steps:** sample ≥ 200 sentences from ≥ 20 papers (manifest `in_gap_dev/test`, disjoint from anchor-design papers), stratified so ≥ 40% are negatives; labels per TESTING §4.2; 2 annotators independently; compute κ; adjudicate; 50/50 dev/test by paper (not sentence) to avoid leakage.
- **Human dependency:** annotation is human work; agent prepares everything and pre-fills nothing.
- **Accept:** guideline + sheets generated; κ script tested; labelled files committed after humans finish (status PENDING-HUMAN otherwise).
- **Depends:** M1-005, M2-024.

## BL-012 — Gap-engine evaluation & ablations
- **Create:** `evaluation/gap_eval.py`, `scripts/run_gap_eval.py`, `docs/M3_GAP_ENGINE_REPORT.md`.
- **Runs:** baselines (keyword cues; current MiniLM legacy-mode) vs variants (BL-010 flags; embedders: MiniLM / SciBERT mean-pool / SPECTER-type ⚠verify model id). Sweep thresholds on **dev**; freeze; evaluate once on **test**.
- **Metrics:** per-class P/R/F1, macro-F1, confusion matrix, PR curves, bootstrap CI over papers.
- **Also:** re-run old 20-sentence benchmark as smoke only.
- **Accept:** frozen default config recorded in `config/settings.yaml` with pointer to dev results; report states limitations (small n, annotators).
- **Depends:** BL-010, BL-011.

## BL-020 — Per-paper structured extraction record
- **Create:** `analysis/extraction.py::build_paper_card(parsed, gap_analysis, summary)->PaperCard` (add `PaperCard` to schemas via CHANGELOG): `{paper_id, problem, objective, method, datasets[], metrics[], key_results[], contributions[], limitations[], future_work[], summary_text, evidence_map}` each entry an extractive snippet + `Evidence`.
- **Steps:** problem/objective: first 2 sentences scoring highest vs anchors "this paper addresses/aims to" within abstract/introduction; datasets/metrics: gazetteer match (`config/gazetteer.yaml`: dataset names from M1 + common ROUGE/BLEU/F1/accuracy…) restricted to experiments/results sections; key results: sentences with numbers in abstract/results/conclusion; others from gap engine.
- **Tests:** on parser test set papers, fields non-empty rate recorded; schema validation.
- **Accept:** card produced for every successfully parsed paper; missing = explicit `null`.
- **Depends:** M2-062, BL-010, BL-001.

## BL-021 — Multi-paper comparison matrix
- **Create:** `comparison/matrix.py::build_matrix(cards)->ComparisonMatrix` (rows=papers, columns=dimensions; cell = snippet + evidence), CSV/Markdown/JSON renderers; `/batch` includes `comparison`.
- **Tests:** 3-card fixture; missing cells; stable ordering.
- **Accept:** matrix displays in export and UI; each cell traceable.
- **Depends:** BL-020.

## BL-022 — Cross-paper gap synthesis
- **Create:** `comparison/synthesis.py::synthesize_gaps(analyses, d_threshold)->list[CrossPaperGap]` per ALGORITHM_SELECTION §7.
- **Steps:** gather statements (limitations, future work, gap items not below threshold); embed; cluster; label = medoid; category majority; compute n_papers; rank; thresholds from dev experiments (BL-023 sweep); output always `status="potential"` with evidence list; wording template in UI "Potential gap supported by n papers".
- **Tests:** synthetic embeddings clusters; single-paper cluster flagged; deterministic; empty input safe.
- **Accept:** for ≥ 3 papers returns ranked clusters each with evidence from distinct papers counted correctly.
- **Depends:** BL-020.

## BL-023 — Cross-paper evaluation
- **Create:** `scripts/run_synthesis_eval.py`, `docs/M3_SYNTHESIS_REPORT.md`, rating sheets.
- **Steps:** TESTING §4.3: 3 topics × 5–8 papers via M2 retrieval/upload; outputs vs baseline (top-k limitation sentences); human sheets for evidence validity/label quality/usefulness; threshold sweep; report honest limits (no novelty verification).
- **Accept:** report with table from rating CSVs (or "pending human ratings"), ablation results, and failure cases.
- **Depends:** BL-022.

## BL-030 — Frontend
- **Decision point (Q-04):** continue with existing UI if any; else default React/Next.js (or Streamlit) per D15.
- **Create:** `frontend/` with pages: Search; Selected papers & upload; Analysis per paper (summary with model selector, extracted elements, gaps with evidence, parser status/errors); Comparison matrix; Cross-paper gaps; Export. Typed API client generated from `docs/openapi.json`.
- **Requirements:** show evidence (section/page/sentence) next to every extracted statement and gap; show label "potential gap"; show `similarity_score` as "similarity" not confidence; show per-paper failures clearly; loading/progress for batch runs; empty/error states.
- **Tests:** component tests or Streamlit smoke; one E2E (Playwright/Cypress or scripted) for search→analyze→export using mock API.
- **Accept:** FIN-002 scenario runs in the UI against the real backend.
- **Depends:** M2-063, BL-020, BL-021, BL-022.

## BL-031 — Report export
- **Create:** `api/export.py` Markdown + JSON (mandatory); PDF/DOCX (OPTIONAL via `python-docx`, `weasyprint`).
- **Content:** per-paper cards, matrix, cross-paper gaps with evidence, method/provenance footnote (parser, models, versions, run id).
- **Tests:** snapshot test of Markdown; JSON validates schema.
- **Accept:** downloadable from API/UI.
- **Depends:** BL-022.

## BL-040 — Docker compose + reproducibility package
- **Create:** `docker/Dockerfile.api`, `docker/docker-compose.yml` (grobid + api [+ frontend]), `Makefile` targets (`setup`, `test`, `eval-m2`, `eval-m3`, `demo`), `docs/REPRODUCE.md`, `scripts/run_all_experiments.sh`.
- **Notes:** model cache volume; document disk/RAM needs; pin GROBID image digest.
- **Accept:** fresh clone → `docker compose up` → `/health` OK and demo runs (FIN-005).
- **Depends:** M2-063.

## BL-050 — Performance & robustness tests
- **Create:** `scripts/perf_batch.py`, `tests/robustness/*`, `results/BL-050/perf.json`.
- **Steps:** TESTING §1/§6: 20-PDF batch timings; corrupt/encrypted/huge/scanned/non-English inputs; provider outage simulation; concurrent API requests (basic).
- **Accept:** no unhandled crash; failures reported per paper; numbers recorded not targeted.
- **Depends:** BL-020.
