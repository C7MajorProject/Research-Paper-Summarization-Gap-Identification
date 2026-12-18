# CHANGELOG

Schema and contract changes (newest first). Plan: `project-plan/`; contracts: `project-plan/docs/DATA_AND_API_CONTRACTS.md`.

## 2026-12-18
- **M2-001 — schemas v1 frozen** (`src/csmc07/schemas.py`, JSON Schemas in `docs/schemas/`, 25 models). Additive extensions recorded with the freeze: `Summary.model` adds `"led"`, `"longt5"`, `"ollama"` and `Summary.strategy` adds `"sectionwise"` (needed by M3-108/109/110/114; all previous v1 values remain valid). Added `schema_version: "1"` to persisted models; `PaperLinks.truncated: bool = False` (M2-045); `MergeEvent` (M2-042); `make_paper_id` helper. No fields renamed or removed.
- **INT-000**: Added verified audit (`docs/EXISTING_IMPLEMENTATION_AUDIT.md`), plan deltas (`docs/PLAN_DELTAS.md`), and verified `docs/OFFICIAL_REQUIREMENTS.md` (Q-03 answer; M1 reality note). Plan copied to `project-plan/` (read-only reference).
- No schema change yet (schemas v1 to be frozen in M2-001).
