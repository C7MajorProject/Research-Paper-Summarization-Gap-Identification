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
| M2-024 | TESTED | 2026-12-18 | results/M2-024/test_log.txt | ParserRouter quality gate (title, >=3 sections, >=3000 chars), GROBID?PyMuPDF fallback, forced modes, failed result object, JSON cache keyed (sha256, parser version), force bypass; 16 tests pass |
| M0-001 | IMPLEMENTED | 2026-12-18 | m0/BASE_PAPER_SHEET.md; m0/paper_sheets/; results/M0-001/sources.json | 12 structured paper sheets (BAGELS, LimitGen, FutureGen, refs 1/3/4/5, T5, BART, PEGASUS, LED, LongT5) with page/table refs; BAGELS settings + code/data links; BAGELS licence UNKNOWN/PENDING-EXTERNAL; guide review pending |
| M0-002 | IMPLEMENTED | 2026-12-18 | m0/GAP_DEFINITION.md; results/M0-002/quote_check.txt | falsifiable potential/cross-paper gap definition, 5-category mapping, non-claims, 5 worked quotes (5/5 exact substring verified, <=15 words); human guide sign-off pending |
| M0-003 | IMPLEMENTED | 2026-12-18 | m0/MATH_NOTES.md; m0/scripts/check_math.py; results/M0-003/check_math.txt | cross-entropy/label smoothing, O(n^2 d) vs O(n(w+g)d)/TGlobal, n=1024/16384 numeric example, ROUGE-N/L, BERTScore, bootstrap/paired bootstrap; script outputs saved |
| M0-004 | IMPLEMENTED | 2026-12-18 | m0/REFERENCES.bib; m0/REFERENCES_REPORT.md; results/M0-004/verification.json | refs [1]-[5] completed; ref [2] FOUND via Crossref (SCITEPRESS 2025) so no replacement; BAGELS/ACL DOI verified; added BAGELS/LimitGen/FutureGen/T5/BART/PEGASUS/LED/LongT5/SciTLDR/Multi-XScience/GROBID/papermage/S2 entries |
| M0-005 | IMPLEMENTED | 2026-12-18 | m0/BASE_PAPER_DECISION.md | recommends BAGELS (2023+, limitations data/code, T5/BART/PEGASUS recipe); risks (UNKNOWN licence, count discrepancy, LLM-derived labels) + fallbacks; PENDING-HUMAN guide confirmation (Q-05) |
| M1-001 | TESTED | 2026-12-18 | m1/reports/M1_AUDIT.md; results/M1-001/{inventory.csv,rerun_summary.json,claims_check.json,rerun/} | re-audit of Gnana Prasuna (80 files, 49 scripts): 22 local scripts re-run in isolated copies all exit 0, 27 NOT-RERUN with reasons; 28 claims (10 Y/1 N/17 NA); mismatches: BAGELS NeurIPS 7,473 vs 7,069, sampling 1 vs 3, shortlist CSV defect, non-idempotent PubMed mutators; audit doc section A updated |
| M1-002 | TESTED | 2026-12-19 | m1/data/licence_registry.yaml; src/csmc07/licences.py; results/M1-002/{test_log.txt,registry_check.json,env.json,hf_dataset_metadata.json,github_license_checks.json} | registry covers arxiv/pubmed/scitldr/multixscience/bagels/limitgen + 8 papers; 5 datasets UNKNOWN/PENDING-EXTERNAL (human review), limitgen CC-BY-4.0 per paper p.10; settings evaluation_datasets=[limitgen]; 16 tests pass |
