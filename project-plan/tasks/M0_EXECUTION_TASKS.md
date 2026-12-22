# M0_EXECUTION_TASKS.md — Foundations (official M0, Week 1)

Official deliverable: **base-paper sheet and gap definition (Review I)**. These are mostly reading/writing tasks; the agent drafts, a human reviews. Outputs under `m0/`. Common DoD: file exists, claims are sourced to the paper section/page, ⚠ items flagged, `STATUS.md` updated.

## M0-001 — Base-paper sheet (BAGELS) and companion papers
- **Obj:** One structured sheet per paper: BAGELS (arXiv 2505.18207), LimitGen (2507.02694), FutureGen (2503.16561), ref [1] Daraghmi 2025, [3] 2502.19339, [4] 2306.10555, [5] 2303.12796; plus T5, BART, PEGASUS, LED, LongT5 originals.
- **Create:** `m0/BASE_PAPER_SHEET.md` + `m0/paper_sheets/<id>.md`.
- **Fields per paper (use the 10-point format from `docs/RESEARCH_PAPER_ANALYSIS.md`):** problem, data (name/size/licence/splits), methods, models/hyper-parameters, metrics, headline results (**copy numbers exactly with page/table refs**), limitations, what we reuse (code/data/protocol), how our M1/M3 differs.
- **Steps:** fetch each paper from arXiv/ACL (WebFetch/curl allowed; check licence for storing PDFs); for BAGELS extract: dataset construction, label schema, the fine-tuned T5/BART/PEGASUS baselines and their metrics, code/data URLs and licences.
- **Rules:** never fill a number from memory; if a table is unreadable write "not extracted".
- **Accept:** all listed papers covered; BAGELS sheet includes data/code links and the exact baseline settings it used (feeds M3-104).
- **Depends:** none.

## M0-002 — Operational definition of "research gap"
- **Obj:** Official 0.4. A written, testable definition used later by M5/M6 and documented for Review I.
- **Create:** `m0/GAP_DEFINITION.md`.
- **Content:** (a) definition: a *potential research gap* = a statement (limitation, unaddressed future work, missing evaluation/dataset/method/application) **explicitly supported by evidence sentence(s)** in ≥1 paper; stronger "cross-paper gap" = recurring across ≥2 papers or (official 6.4) a cluster not addressed by later citing papers; (b) mapping to the existing prototype's 5 categories (Methodological, Dataset, Evaluation, Application, Future-Scope); (c) what is NOT claimed (novelty/truth); (d) 5 worked examples from the BAGELS/LimitGen papers (quote ≤ 15 words each, cite).
- **Accept:** definition is falsifiable (a reviewer can check evidence); 5 examples present; human guide sign-off line left blank for the team.
- **Depends:** M0-001.

## M0-003 — Math notes for Review II
- **Create:** `m0/MATH_NOTES.md`: seq2seq cross-entropy `L = −Σ_t log p(y_t | y_<t, x)` (teacher forcing, label smoothing optional); attention cost O(n²·d) memory/time vs sparse/local+global attention (Longformer/LED: O(n·w), LongT5 TGlobal), worked numeric example (n=1024 vs 16384, w=512); ROUGE-N/L formulas; BERTScore (token cosine matching, P/R/F1); bootstrap CI formula.
- **Accept:** each formula has symbol table and one small numeric example computed by a script in `m0/scripts/check_math.py` (script outputs saved).
- **Depends:** none.

## M0-004 — Reference list correction
- **Create:** `m0/REFERENCES.bib` + `m0/REFERENCES_REPORT.md`.
- **Steps:** complete authors/venue/year for refs [1]–[5]; try to locate ref [2] (DOI 10.5220/0014207300004932) via Crossref/SCITEPRESS search — if not found report "NOT FOUND, replace" and propose a replacement candidate with justification; add BAGELS, LimitGen, FutureGen, T5, BART, PEGASUS, LED, LongT5, SciTLDR, Multi-XScience, GROBID, papermage, Semantic Scholar API paper.
- **Accept:** every entry has authors, venue, year, DOI/URL verified by opening it.
- **Depends:** M0-001.

## M0-005 — Base-paper recommendation note
- **Create:** `m0/BASE_PAPER_DECISION.md`: confirm BAGELS suits as 2023+ base paper (covers limitations/gaps; data/code; T5/BART/PEGASUS baselines); risks (licence, reproducibility); fallback candidates. **Human (guide) decision pending.**
- **Depends:** M0-001.
