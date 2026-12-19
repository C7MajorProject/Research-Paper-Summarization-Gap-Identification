# CHANGELOG

Schema and contract changes (newest first). Plan: `project-plan/`; contracts: `project-plan/docs/DATA_AND_API_CONTRACTS.md`.

## 2026-12-19
- **M1-006 - dataset selection decision record**: added `m1/reports/DATASET_DECISIONS.md` (per-dataset use/splits/sample size/seed/licence/preprocessing/known issues, BL-005 recipe, registry cross-refs) and `m1/scripts/check_dataset_decisions.py` -> `results/M1-006/decisions_check.json` (6 registry datasets, limitgen `gap-eval`; arxiv/pubmed/scitldr/multixscience/bagels `none` due to UNKNOWN licences; recent_test/own_corpus per-paper cleared; checks pass). No schema change.
- **M1-005 — frozen seed corpus manifest**: added `src/csmc07/manifest.py`, `m1/scripts/build_corpus_manifest.py`, `m1/scripts/fetch_corpus_pdfs.py`, `tests/unit/test_manifest.py`, and `m1/data/corpus_manifest.csv` (26 OK-licensed arXiv papers: 19 shortlist + 7 targeted extras). Deterministic hash splits seeded 42: parser test 16, gap dev/test 13/13 disjoint, synthesis 3 topics x 5-8 (8/8/5). `fetch_corpus_pdfs.py` downloads only `licence_status=OK` rows (3 s spacing, `%PDF` check, SHA-256; reuses ignored `data/shortlist_pdfs/` cache, writes ignored `data/corpus_pdfs/`).
- **M1-002 — licence registry**: added `m1/data/licence_registry.yaml` (6 dataset entries, 8 paper entries; UNKNOWN never guessed), `src/csmc07/licences.py` (`load_registry`, `is_use_permitted`, paper PDF redistribution guard), and `tests/unit/test_licences.py` (16 tests including config tests). Added `evaluation_datasets` config field (`config/settings.yaml`, `Settings.evaluation_datasets`) listing only dataset-level cleared evaluation datasets (`limitgen`); remaining dataset licences stay `UNKNOWN`/`PENDING-EXTERNAL` pending human confirmation.

## 2026-12-18
- **M2-001 — schemas v1 frozen** (`src/csmc07/schemas.py`, JSON Schemas in `docs/schemas/`, 25 models). Additive extensions recorded with the freeze: `Summary.model` adds `"led"`, `"longt5"`, `"ollama"` and `Summary.strategy` adds `"sectionwise"` (needed by M3-108/109/110/114; all previous v1 values remain valid). Added `schema_version: "1"` to persisted models; `PaperLinks.truncated: bool = False` (M2-045); `MergeEvent` (M2-042); `make_paper_id` helper. No fields renamed or removed.
- **INT-000**: Added verified audit (`docs/EXISTING_IMPLEMENTATION_AUDIT.md`), plan deltas (`docs/PLAN_DELTAS.md`), and verified `docs/OFFICIAL_REQUIREMENTS.md` (Q-03 answer; M1 reality note). Plan copied to `project-plan/` (read-only reference).
- No schema change yet (schemas v1 to be frozen in M2-001).
