# EXECUTION_PLAN.md — Master roadmap (REVISED 2026-12-18 for official M0–M3)

Project: Research Paper Summarization and Gap Identification Using Transformers (CSM-C07).
Read `AGENTS.md` and `docs/OFFICIAL_MODULE_PLAN.md` first. **Build scope: M0, M1, M2, M3.** The repo ZIP and slides were not seen by the planner (INT-000 re-checks them).

## Phase 0 — Reconcile (day 1)
| Task | Output |
|---|---|
| INT-000 re-audit repo against this plan | `docs/PLAN_DELTAS.md`, verified audit |
| Resolve Q-03, Q-05, Q-06b, Q-07, Q-09, Q-10 with the team | OFFICIAL_REQUIREMENTS §7 |
| M0-001…005 (reading/writing; can run in parallel with code setup) | `m0/*` (Review I) |

## Phase 1 — Foundations
M2-001 → M2-002 → M2-010; M1-001 → 002 → 003 → 004 → 005 → 006 → **010 (pre-register targets)** → 009 → 011 → 008.
Gate G1: `m1/reports/PROTOCOL.md` + `config/m3/targets.yaml` frozen before any M3 training.

## Phase 2 — M2 (Weeks 2–3 official)
- Lane A: M2-020 → M2-021 ∥ M2-022 → M2-023 → M2-024 → M2-011 → M2-030 ∥ **M2-031 (papermage)**
- Lane B: M2-040 → 041 → 042 → 043 ∥ 044 → **045 → 046 (related-paper links)**; then **M2-047 (chunks/embeddings)** after M2-023/050
- Join: M2-050 → M2-062 → M2-063 → M2-070. (M2-060/061 only if time remains — bridge.) CP0–CP3.

## Phase 3 — M3 (Weeks 3–6 official)
- Start code now (laptop, tiny models): M3-101 → M3-111 → M3-103.
- After G1: M3-102 → **M3-104 (freeze protocol, tag `protocol-v1`)** → M3-105 ∥ 106 ∥ 107 ∥ 109 (GPU runs on Colab/Kaggle by the human, or by the agent if a GPU runtime exists).
- With M2 done: M3-108 (section-wise) and M3-112 (recent set).
- Independent: M3-110 (Ollama LLM, CPU).
- Join: M3-113 (comparison table, **Review II deliverable**) → M3-114 (PDF→summary CLI/API) → M3-115.

## Phase 4 — Integrate & validate (scope: M0–M3)
INT-010 (adjusted), INT-011, INT-030 → **INT-040 (after M1) · INT-041/042 (after M2) · INT-043 (continuous) · INT-044 (after M3) · INT-045/046 (end)** → FIN-001 … FIN-008. Future-module alignment: `docs/FUTURE_MODULE_ALIGNMENT.md`; completion rules: `docs/MODULE_COMPLETION_CRITERIA.md`.

## Mandatory vs optional
Mandatory = every task tagged MAND in `docs/MODULE_BREAKDOWN.md`. Optional/gated: M2-060/061 bridge, M2-080/081, PostgreSQL/Celery, LoRA of the local LLM, second PEFT/full-FT arm, multi-seed (beyond 1 seed if compute short — say so).

## Time-boxed priority path (if the weeks are tight)
1. INT-000, M0-001/002 · 2. M2-001/002/010/020–024 · 3. M1-010 (freeze protocol) · 4. M2-030/031/040–046 · 5. M3-101/111/102/104 · 6. fine-tune BART+T5+PEGASUS on the arXiv/PubMed subset first · 7. M3-108/110/109 · 8. M3-113/114.

## Definition of done (through M3)
- M0: base-paper sheet + gap definition + references (human-reviewed or marked pending).
- M1: protocol, data cards, licence registry, recent test set, closure report.
- M2: parsed papers with related-paper links, parser comparison (PyMuPDF vs GROBID vs papermage) with section-split accuracy, retrieval report.
- M3: comparison table with ROUGE, BERTScore, training time, parameter counts for equal-budget T5/BART/PEGASUS, section-wise results, LED/LongT5, local-LLM baseline, recent-set evaluation, selected best model usable via CLI.
- Every number traceable to a results file; pending-human/pending-GPU items listed with exact commands.

## Folder map
```
AGENTS.md  START_PROMPT.md  EXECUTION_PLAN.md
docs/   OFFICIAL_MODULE_PLAN (source of truth), OFFICIAL_REQUIREMENTS, PROJECT_OVERVIEW, MODULE_BREAKDOWN,
        RESEARCH_PAPER_ANALYSIS, EXISTING_IMPLEMENTATION_AUDIT, SYSTEM_ARCHITECTURE, TECHNOLOGY_DECISIONS,
        DATA_AND_API_CONTRACTS, TESTING_AND_EVALUATION_PLAN, INTEGRATION_STRATEGY, RISKS_AND_ASSUMPTIONS
tasks/  M0_, M1_, M2_, M3_EXECUTION_TASKS, INTEGRATION_TASKS, FINAL_VALIDATION_TASKS, POST_M3_BACKLOG (reference only)
research/ PAPER_TO_FEATURE_MAPPING, ALGORITHM_SELECTION, ALTERNATIVES_AND_TRADEOFFS
```
