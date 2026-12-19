# INTEGRATION_TASKS.md

## INT-000 — Re-audit actual repository and reconcile this plan (FIRST TASK OF ALL)
- **Obj:** Replace second-hand assumptions with verified facts.
- **Steps:**
  1. Ask the team for latest branch/commit (Q-03); clone it; record commit hash.
  2. Open `C7-Abstract.pdf`, root and `Pavan/README.md`, `Pavan/*.py`, `Connections with members.txt`, the slides `CSM_C07_Guide_Meeting_13_Slides.pptx`, and any official M1/M2/M3 module-plan documents provided; extract exact module requirements; compare with `docs/OFFICIAL_REQUIREMENTS.md`; **edit that file** where reality differs (note edits in CHANGELOG).
  3. Read `gap_engine.py`, `gap_pipeline.py`, `evaluate_pipeline.py` fully: list functions, constants (anchors, threshold, taxonomy), models loaded, inputs/outputs, dependencies, Python version; check handover claims (MiniLM not SciBERT; no min-threshold in classify; flatten text; ref-removal heuristic).
  4. Check for any frontend/backend code besides `Pavan/` (handover says none found).
  5. Update `docs/EXISTING_IMPLEMENTATION_AUDIT.md` with verified labels and line references; list mismatches in `docs/PLAN_DELTAS.md`.
  6. Verify the 4 reference PDFs open; skim for the ⚠verify items in `docs/RESEARCH_PAPER_ANALYSIS.md` and fix.
- **Accept:** `PLAN_DELTAS.md` exists (even if "no deltas"); audit doc has no "UNVERIFIED-BY-PLANNER" labels left.
- **Depends:** none.

## INT-001 — Interface freeze review
After M2-001: confirm with frontend member that `schemas.py` + legacy JSON shape fit UI needs; record sign-off in `docs/INTERFACE_SIGNOFF.md` (human).

## INT-002 — CP1 parser integration check
After M2-024/030: run all parser test PDFs through router → engine; check provenance fields non-null rates; file `results/INT-002/report.md`.

## INT-003 — CP3 M2 end-to-end
Covered by M2-070; INT-003 verifies the same flow through the **API** and legacy endpoint with the real frontend/mocks.

## INT-010 — CP4/5 analysis integration
After BL-008, BL-012, BL-022: choose default summariser & engine config; wire into pipeline defaults (`config/settings.yaml`); regression run of M2-070 scenarios; verify BatchResult includes summaries, cards, comparison, cross-paper gaps.

## INT-011 — Contract tests across stages
`tests/contracts/test_pipeline_contracts.py`: validate every stage output against schemas on 5 real PDFs; failing contract = blocker.

## INT-020 — UI ↔ API integration
Run frontend against real backend; verify every endpoint used matches `docs/openapi.json`; error-state checks (GROBID down, S2 429, invalid upload).

## INT-030 — Dependency/environment reconciliation
Single `requirements.lock`; check `pip check`; Docker build from scratch; record sizes and cold-start time.

## Integration rules
- Any schema change → update DATA_AND_API_CONTRACTS.md, schemas.py, JSON schemas, tests, openapi export in one commit.
- Features must not bypass `ParserRouter` or `Repo`.


---
# Future-module compatibility checks (2026-12-18) — INT-040 … INT-045
Each check is a script `scripts/check_readiness_<n>.py` writing `results/INT-04x/readiness.json`: list of `{requirement, source (FUTURE_MODULE_ALIGNMENT row), check, status: PASS|FAIL|PENDING-EXTERNAL, evidence}`. A FAIL blocks the checkpoint; PENDING-EXTERNAL is allowed only with an exact blocker. **These checks test that data/interfaces M4–M9 need exist; they do not build M4–M9.**

## INT-040 — M1 → M2/M3 readiness (after M1-011)
Checks: licence registry covers all datasets/papers used and `is_use_permitted` works; split manifests exist for arXiv/PubMed, SciTLDR, Multi-XScience, BAGELS, LimitGen (or PENDING-EXTERNAL with blocker); sizes equal `targets.yaml`; leakage tests pass; recent-set cutoff/overlap tests pass; `corpus_manifest` entries feed M2-011 (all referenced PDFs/ids resolvable); data cards regenerate from script; protocol hash recorded.

## INT-041 — M2 core readiness (after M2-046)
Checks on ≥ 10 real PDFs: every `ParsedPaper` validates; ≥ 1 section with `heading_norm`; paragraphs carry `page`; GROBID-parsed papers carry `coords` and `citation_contexts` (report non-null rates); references present; raw TEI stored; `PaperLinks` generated (resolution rate reported) with `publication_date`/year populated for linked papers; dedup `paper_id` deterministic across runs; section-split accuracy report exists for all three parsers.

## INT-042 — Storage/chunk/pipeline readiness (after M2-047, M2-062)
Checks: chunk store round-trip; chunks cover ≥ 99% of body text characters; embeddings interface callable with cache; `StageTiming` rows exist per paper; re-running a batch is idempotent (no duplicate rows; cache hit logged); per-paper failure isolation test passes; DB schema creates on SQLite and on a PostgreSQL URL (PostgreSQL optional → PENDING-EXTERNAL allowed).

## INT-043 — Layering & deployability readiness
Checks: **import-lint test** — no module under `src/csmc07/` except `api/` imports fastapi/starlette/streamlit/uvicorn; OpenAPI JSON exported and validates; Docker compose starts GROBID with healthcheck (PENDING-EXTERNAL if Docker unavailable); `config/*.yaml` loads without code changes; logs structured with `paper_id`, `stage`.

## INT-044 — M3 outputs readiness (after M3-113/114)
Checks: `summarizers.yaml` has `best` and `best_tldr` (or PENDING-EXTERNAL with the missing runs); each entry's artefacts exist or are flagged; every `RunSummary` valid and has protocol hash equal to the frozen one (else `PROTOCOL-DEVIATION` listed); preds files + per-doc scores exist for each reported cell; metric registry can add a dummy metric and recompute table without regenerating predictions (test); `LLMClient` has no summarisation imports; section-wise outputs contain `per_section` with section ids; CLI summarises a PDF with the selected model (CPU).

## INT-045 — Legacy preservation & bridge check
Checks: `legacy/` copy of the gap engine unchanged (hash equals original); characterisation tests still pass; if M2-060 bridge was built, output carries provenance; no module under `src/` imports from `legacy/` except the bridge.

## INT-046 — Forward requirement trace (M4–M9)
Create `results/INT-046/forward_trace.md`: for each M4–M9 sub-module in the official table, list the M1–M3 artefact(s) that it will consume (path + schema), their status in the vocabulary (IMPLEMENTED/TESTED/VALIDATED/PENDING-EXTERNAL), and any gap. Must match `docs/FUTURE_MODULE_ALIGNMENT.md`; discrepancies are fixed there.
