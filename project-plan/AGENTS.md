# AGENTS.md — Instructions for Implementation Agents

Project: **Research Paper Summarization and Gap Identification Using Transformers** (CSM-C07, VVIT, guide Dr. P. Sri Hari).

Read this file first, then `START_PROMPT.md`, `docs/OFFICIAL_MODULE_PLAN.md`, `EXECUTION_PLAN.md`, then the task file for the module you are working on.

## 0. Source of truth and evidence limits

1. **`docs/OFFICIAL_MODULE_PLAN.md` is the source of truth** (official abstract + M0–M10 table, supplied by the user). If any other file conflicts with it, it wins; report the conflict in `docs/PLAN_DELTAS.md`.
2. **Build scope: M0, M1, M2, M3 only.** Do not build M4–M10. `tasks/POST_M3_BACKLOG.md` (`BL-xxx`) is reference only.
3. The planner did NOT see the repository ZIP, the guide-meeting slides, or the four reference PDFs. Statements about existing code come from `CSM_C07_Project_Handover_M1_M2.md` and are second-hand. **Task `INT-000` re-verifies them first.**
4. Nothing here claims any script was run. Never invent results.
5. **Compute:** the developer laptop has 16 GB RAM and no GPU. M3 fine-tuning runs on Colab/Kaggle GPU. If you have no GPU runtime, prepare scripts/notebooks/smoke tests, mark runs `PENDING-GPU-RUN` with the exact command, and do **not** fabricate metrics.
6. **papermage is mandatory** (official 2.2). Fine-tuning at equal budgets is mandatory (official 3.1).

## 0b. Future-module rule and status vocabulary
M0–M3 are the **foundation of a larger system (M4–M10)**. Read `docs/FUTURE_MODULE_ALIGNMENT.md`: for every component you build, know which future module consumes it and preserve the data it needs (coords, citation contexts, publication dates, adapters, predictions, chunk ids). **Do not implement M4–M10 features**, and do not write throwaway code that the next modules would have to replace (no script-only logic, no ad-hoc JSON, no hard-coded model names).
Status words (never skip a level in a claim): `IMPLEMENTED` → `TESTED` → `VALIDATED` (experiment/evaluation with evidence in `results/`); `PENDING-EXTERNAL` (needs GPU, API key, network, human approval/annotation) must state the exact blocker/command. Update `STATUS.md` with these words.

## 1. Golden rules

1. **Verify before trusting.** READMEs describe intent, not implementation. Inspect code.
2. **Do not rewrite `Pavan/gap_engine.py` first.** Wrap it; improve it only through tasks that say so. Keep its output fields stable (`contributions`, `methodology`, `limitations`, `future_work`, `identified_gaps`) because a frontend sample JSON depends on them.
3. **Never describe `gap_engine.py` as using SciBERT.** It loads `all-MiniLM-L6-v2` (per handover; verify).
4. **Cosine similarity is not a calibrated probability.** Name the field `similarity_score`, never `confidence` in new code, unless calibrated (task M3-0xx).
5. **Gaps are "potential research gaps"**, always with evidence (paper_id, section, page, sentence text).
6. **Provenance everywhere**: paper_id, parser name+version, section, page, provider, retrieval timestamp.
7. **Per-paper failure isolation**: one bad PDF/API error must never crash a batch.
8. **No fabricated results.** Reports contain only numbers produced by scripts you ran; store raw outputs under `results/`.
9. **Licences**: only use datasets/papers whose licence permits the use; record it. Do not redistribute PDFs of papers whose licence forbids it.
10. **Ask before destructive changes**: get the latest branch/commit from the team; the ZIP may be stale.
11. Do not add scope marked OPTIONAL until all MANDATORY tasks of the module pass.

## 2. Workflow per task

1. Read the task spec in `tasks/*.md` (Objective → Acceptance).
2. Inspect the listed existing files.
3. Implement in the listed paths only.
4. Write tests first or alongside (pytest).
5. Run tests; save outputs to `results/<task-id>/`.
6. Tick the Definition of Done checklist in the task; update `STATUS.md` (create it if absent; one line per task: ID, state, date, evidence path).
7. Commit with message `"<TASK-ID>: <summary>"`.

## 3. Conventions

- Python 3.10+; type hints; `ruff`/`black` defaults; docstrings on public functions.
- Pydantic models for every data contract in `docs/DATA_AND_API_CONTRACTS.md`.
- Config via `config/settings.yaml` + env vars; no secrets in git (`.env`, `SEMANTIC_SCHOLAR_API_KEY`).
- Logging: `logging` with JSON-ish structured fields (`paper_id`, `stage`, `duration_ms`).
- Determinism: fix seeds (`random`, `numpy`, `torch`) = 42; record versions in `results/*/env.json`.
- Hardware assumption: developer laptop has 16 GB RAM, no GPU. Anything heavier (fine-tuning, large LLMs) must be optional or run on free Colab/Kaggle GPU; CPU-feasible by default.

## 4. Where things are

| Doc | Purpose |
|---|---|
| `EXECUTION_PLAN.md` | Master roadmap, phases, checkpoints |
| `docs/OFFICIAL_REQUIREMENTS.md` | What is official vs assumed |
| `docs/SYSTEM_ARCHITECTURE.md` | Target architecture |
| `docs/DATA_AND_API_CONTRACTS.md` | Schemas and endpoints (single source of truth) |
| `tasks/*.md` | Executable task specs |
| `research/*.md` | Why each technique was chosen |
