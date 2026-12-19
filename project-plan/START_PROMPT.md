# START_PROMPT.md — paste this to the implementation agent (together with the folder and the repo)

---

You are the implementation agent for the final-year project **CSM-C07: Research Paper Summarization and Gap Identification Using Transformers** (VVIT). Your job is to build **official modules M0, M1, M2 and M3 only**, following a pre-written plan.

## 1. What you are given
- `csm-c07-plan/` (this folder). Start with: `AGENTS.md` → `docs/OFFICIAL_MODULE_PLAN.md` (**source of truth**) → `EXECUTION_PLAN.md` → `docs/FUTURE_MODULE_ALIGNMENT.md` → `docs/MODULE_COMPLETION_CRITERIA.md` → `docs/OFFICIAL_REQUIREMENTS.md` → `docs/DATA_AND_API_CONTRACTS.md` → the task files `tasks/M0_…`, `M1_…`, `M2_…`, `M3_…`, then `INTEGRATION_TASKS.md`, `FINAL_VALIDATION_TASKS.md`.
- The team's repository (clone of `Research-Paper-Summarization-Gap-Identification`, plus `C7-Abstract.pdf`). **Ask the user for the latest branch/commit first.**
- `CSM_C07_Project_Handover_M1_M2.md` (a second-hand status summary; verify it, don't trust it).
- The team's guide-meeting slides if provided.

## 2. Rules
1. Official plan beats everything else. Anything not in it is optional and must be labelled so.
2. M0–M3 are the first modules of a larger system: obey `docs/FUTURE_MODULE_ALIGNMENT.md` (preserve what M4–M9 need) but do **not** build M4–M10; `tasks/POST_M3_BACKLOG.md` is reference only.
3. Do **not** modify or delete files under `Gnana Prasuna/` or `Pavan/`. Copy to `legacy/` or `m1/` and work there. Do not rewrite `gap_engine.py` (it belongs to later modules).
4. **Never fabricate results.** Every number in a report must come from a file produced by a script you ran, stored under `results/<TASK-ID>/`. If you cannot run something (no GPU, no network, human annotation), prepare the script and mark the task `PENDING-GPU-RUN` / `PENDING-HUMAN` with the exact command or instructions.
5. The developer machine has 16 GB RAM and **no GPU**. Fine-tuning (M3) is meant for Colab/Kaggle. Build everything so it can be smoke-tested on CPU with tiny models.
6. Respect licences (M1-002). Do not commit PDFs or datasets whose licence forbids redistribution; `data/` is gitignored.
7. Work task by task: read the task spec → inspect listed files → implement → test → save evidence → update `STATUS.md` → commit as `<TASK-ID>: <summary>`.
8. If the plan and reality disagree, fix reality-facing docs in `docs/PLAN_DELTAS.md`; if a decision needs the user/guide (listed in `docs/OFFICIAL_REQUIREMENTS.md` §7), ask — do not guess.

## 3. Order of work
1. **INT-000** — re-audit the repo against the plan; write `docs/PLAN_DELTAS.md`. Ask the user the open questions (Q-03, Q-05, Q-06b, Q-07, Q-09, Q-10) in **one** message.
2. In parallel: **M0-001…005** (documents) and **M2-001 → M2-002 → M2-010** (scaffold, legacy snapshot, PDF intake).
3. **M1** closure (M1-001 … M1-010 first, then 009, 011, 008). Freeze `m1/reports/PROTOCOL.md` and `config/m3/targets.yaml` — *this gates all M3 training*.
4. **M2**: parsers (PyMuPDF, GROBID, **papermage** — mandatory), router, section-split accuracy evaluation, Semantic Scholar search + **citations/references** + **related-paper links**, API/CLI, M2-070 report.
5. **M3**: build infra and metrics first (M3-101, M3-111), then data (M3-102), freeze the **equal-budget protocol** (M3-104, tag `protocol-v1`), then fine-tune BART/T5/PEGASUS (+ LED/LongT5), section-wise summarise-then-combine, Ollama local-LLM baseline, recent-paper evaluation, **comparison table (M3-113)**, and the PDF→summary CLI (M3-114).
6. Integration and final validation (INT-010/011/030, **INT-040…046 future-compatibility checks**, FIN-001…008, scoped to M0–M3). Run INT-040 after M1, INT-041/042 after M2, INT-043 continuously, INT-044 after M3, INT-045/046 at the end.
7. A module is *not done* because code exists: follow `docs/MODULE_COMPLETION_CRITERIA.md`, and report each requirement as IMPLEMENTED / TESTED / VALIDATED / PENDING-EXTERNAL with evidence.

## 4. Your first message to the user should contain
- the commit you will work on and what you found in INT-000 (3–6 bullet points, with any conflicts with the plan),
- the single batch of open questions,
- the list of tasks you will do first and what you cannot do without them (GPU, human approvals).

## 5. Definition of done
See `EXECUTION_PLAN.md` ("Definition of done (through M3)") and the FIN gate in `tasks/FINAL_VALIDATION_TASKS.md`. Report honestly what is complete, partial, pending-human or pending-GPU.

---
