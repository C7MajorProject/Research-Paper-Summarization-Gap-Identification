# FINAL_VALIDATION_TASKS.md

All results must be produced by actually running the listed scripts.

## FIN-001 — Requirements traceability check
Produce `docs/TRACEABILITY.md`: every R-01…R-09 and each M1/M2/M3 requirement (OFFICIAL_REQUIREMENTS) → implementing tasks → evidence file → status {Met, Partially, Not met, Pending-human}. Zero blank cells.

## FIN-002 — End-to-end scenario run
Scenario: topic query (e.g., from an M1 topic) → select 5 papers (incl. 1 without OA PDF → upload) → parse → summaries (default model) → cards → comparison → cross-paper gaps → export. Execute via UI and via API; save outputs, logs, screenshots in `results/FIN-002/`. Include one induced failure (GROBID down) and show graceful fallback.

## FIN-003 — Full test suite & coverage
`pytest -q --cov=src/csmc07`; save `results/FIN-003/{pytest.txt,coverage.xml}`; all non-slow tests green; slow/GROBID tests run in docker profile; list skips with reasons.

## FIN-004 — Evaluation consolidation
`docs/FINAL_EVALUATION_REPORT.md`: parser comparison (M2-030), retrieval/dedup (M2-044/042), summarisation (BL-006/008), gap engine (BL-012), synthesis (BL-023), performance (BL-050). Each table sourced from CSV paths; threats to validity (TESTING §7); explicit statement of what is NOT claimed (e.g., no novelty guarantee for gaps; similarity ≠ probability).

## FIN-005 — Reproducibility from scratch
Fresh clone on clean machine/container: follow `docs/REPRODUCE.md`; run `make setup test demo`; verify key metrics regenerate within stated tolerance (ROUGE ±0.5 abs when same seeds/subsets; document nondeterminism). Save log.

## FIN-006 — Documentation & handover
README (install, run, API, UI, evaluation), `docs/ARCHITECTURE_AS_BUILT.md` (diffs from plan), `docs/KNOWN_LIMITATIONS.md`, final `STATUS.md`; verify no secrets committed; licence notice for datasets/models/papers.

## FIN-007 — Review/demo pack (supports project review)
Slides/notes outline for the demo path (parser choice rationale, retrieval, gap engine, evaluation honesty), anticipated reviewer questions with evidence pointers. **Do not fabricate results**; use FIN-004 data only.

## Final quality gate (all must be true)
- [ ] FIN-001 has no unmapped requirement
- [ ] Every MANDATORY task Done with evidence
- [ ] Open human items listed (approvals, annotations, ratings) with owners
- [ ] No claim in docs lacks a results file
- [ ] `legacy output shape` endpoint still works


---
## SCOPE NOTE (2026-12-18)
Build scope is official M0–M3. Interpret the FIN tasks as follows: FIN-002 end-to-end scenario = *search → select/upload → parse (GROBID with fallback, papermage compared) → related-paper links → section-wise summary with the selected model* via CLI/API (no UI, no gap synthesis). FIN-004 consolidates: parser comparison incl. section-split accuracy (M2-030/031), retrieval/links (M2-044/046), model comparison (M3-113), recent-set results (M3-112). References to `BL-xxx` in the text above are historical and not part of the current gate. Add to the gate: [ ] comparison table has training time + parameter counts for every trained model; [ ] protocol hash in every run; [ ] pending-GPU/pending-human items listed.


---
## ADDENDUM (2026-12-18) — completion honesty and extensibility
- **FIN-001 (extended):** the traceability table must have columns: Requirement · Task(s) · Implemented · Tested · Validated (evidence path) · Pending-external (what exactly) · Future module consumers. See `docs/MODULE_COMPLETION_CRITERIA.md`.
- **FIN-008 — Future handover pack:** run INT-040…046 again from a clean checkout; produce `docs/HANDOVER_TO_M4_M9.md` (what exists, how to run it, where artefacts live, known limitations, the exact PENDING-EXTERNAL list, interface cheat-sheet for each future module). A future agent must be able to start M4 without reading M1–M3 code first.
- Gate additions: [ ] INT-040…046 report no FAIL; [ ] no claim in docs exceeds its status level; [ ] `docs/FUTURE_MODULE_ALIGNMENT.md` readiness column matches INT-046.
