# STATUS.md

Format: `ID | state | date | evidence path | notes`
States: `IMPLEMENTED` → `TESTED` → `VALIDATED`; `PENDING-EXTERNAL` (blocker stated).
Evidence lives under `results/<ID>/` unless a doc path is given.

| ID | state | date | evidence path | notes |
|---|---|---|---|---|
| INT-000 | IMPLEMENTED | 2026-12-18 | docs/PLAN_DELTAS.md; docs/EXISTING_IMPLEMENTATION_AUDIT.md | re-audit of main@1393098; plan copied to project-plan/ |
| M2-001 | TESTED | 2026-12-18 | results/M2-001/test_log.txt; docs/schemas/ | scaffold, settings, 25 Pydantic schemas, JSON-schema export, CI; 15 unit tests pass; pip install -e . OK |
| M2-010 | TESTED | 2026-12-18 | results/M2-010/test_log.txt | PDF intake validate/store (NOT_PDF/TOO_LARGE/ENCRYPTED/CORRUPT/NOT_FOUND), atomic store, 13 tests pass |
| M2-002 | TESTED | 2026-12-18 | results/M2-002/test_log.txt | legacy/gap_engine.py verbatim snapshot (+ pipeline/evaluate copies), golden JSON on 3 fixtures, 6 characterisation tests pass; findings in results/M2-002/observations.md |
| M2-020 | TESTED | 2026-12-18 | results/M2-020/test_log.txt | heading normaliser (numbering strip, 51 parametrised cases) shared by parsers |
| M2-021 | TESTED | 2026-12-18 | results/M2-021/test_log.txt; results/M2-021/real_pdfs.json | PyMuPDF parser (title/authors/abstract, sections, refs cut, coords, citation contexts, NO_TEXT_LAYER); 29 tests pass; 4/4 reference PDFs parsed |
| M2-022 | TESTED | 2026-12-18 | results/M2-022/test_log.txt; results/M2-022/versions.txt | GROBID REST client + docker compose (pinned grobid/grobid:0.8.1) + setup doc; 10 respx-mocked tests pass; live TEI PENDING-EXTERNAL (Docker daemon not running: bash scripts/start_grobid.sh then python scripts/run_grobid_fixtures.py) |
| M2-023 | TESTED | 2026-12-18 | results/M2-023/test_log.txt; results/M2-023/fixture_stats.json | TEI?ParsedPaper converter (lxml, nested heading paths, coords, citation markers/contexts, biblStruct refs) + GrobidParser; 18 tests pass on synthetic TEI fixture; live TEI run PENDING-EXTERNAL (Docker daemon not running) |
