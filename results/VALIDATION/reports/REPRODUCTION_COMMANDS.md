# Reproduction Commands — Independent Validation (M2 / M3)

**Workspace:** repository root (`C:\Users\devir\OneDrive\Documents\pulakesi\college project\Project By Team\Research-Paper-Summarization-Gap-Identification`)
**Date captured:** 2026-12-20
**Shell:** PowerShell on Windows 11, Python 3.10.7 on PATH (`python`), `PYTHONIOENCODING=utf-8` recommended.

All scripts are read-only with respect to product code/frozen configs. Outputs are written under
`results/VALIDATION/`. `papermage==0.20.0` and `bert-score==0.3.13` were installed into the approved global
Python environment during validation (`phase2/papermage_install.txt`, `phase3/bert_score_install.txt`).

## 1. Phase 1 — environment + baseline

```powershell
$env:PYTHONIOENCODING='utf-8'
python --version
python results\VALIDATION\scripts\collect_env.py
python -m pytest -o addopts="" --tb=short -p no:cacheprovider *> results\VALIDATION\phase1\test_baseline.txt
python -m pytest -o addopts="" -q --tb=short tests/unit/test_config.py tests/unit/test_schemas.py `
  tests/unit/test_ingestion.py tests/unit/test_headings.py tests/unit/test_pymupdf_parser.py `
  tests/unit/test_text_clean.py tests/unit/test_grobid_client.py tests/unit/test_tei.py `
  tests/unit/test_router.py *> results\VALIDATION\phase1\m2_unit_tests.txt
```

## 2. Phase 2 — M2 validation scripts

```powershell
$env:PYTHONIOENCODING='utf-8'

# Ingestion/validation robustness + 26 corpus PDFs
python results\VALIDATION\scripts\run_m2_ingestion_robustness.py

# PyMuPDF on 30 real PDFs (4 Pavan + 26 corpus) + robustness synthetic PDFs
python results\VALIDATION\scripts\run_m2_realpdfs.py *> results\VALIDATION\phase2\realpdf_pymupdf_console.txt

# Router / fallback / cache with GROBID DOWN at closed port 127.0.0.1:9
python results\VALIDATION\scripts\run_m2_router.py *> results\VALIDATION\phase2\router_live_down_console.txt

# Schema + contract validation
python results\VALIDATION\scripts\run_m2_schema_validation.py *> results\VALIDATION\phase2\schema_validation_console.txt

# M1->M2 ingest->parse flow, absent-path audit, papermage probe, S2 live probe
python results\VALIDATION\scripts\run_m2_integration_checks.py *> results\VALIDATION\phase2\m2_integration_and_absence_console.txt

# Papermage supplementary raw token probe (NOT the mandatory M2-031 comparison)
python results\VALIDATION\scripts\run_m2_papermage_raw.py *> results\VALIDATION\phase2\papermage_raw_console.txt
```

### Live GROBID (service must be running)

Start (pins `grobid/grobid:0.8.1`, port 8070, `JAVA_OPTS=-Xmx2g`):

```powershell
docker compose -f docker/docker-compose.grobid.yml up -d
# wait until: Invoke-WebRequest http://localhost:8070/api/isalive -> true
```

Then:

```powershell
# Existing live integration tests (5 tests: alive + 4 Pavan PDFs)
python -m pytest -o addopts="" -m grobid tests/integration/test_grobid_live.py `
  *> results\VALIDATION\phase2\grobid_pytest_live.txt

# Validator live batch on the SAME 30 real PDFs (TEI + parsed JSON saved under phase2/grobid_outputs/)
python results\VALIDATION\scripts\run_m2_grobid_live.py *> results\VALIDATION\phase2\grobid_live_console.txt

# Router with GROBID UP (auto -> GROBID; cache second pass)
python results\VALIDATION\scripts\run_m2_router_live_up.py *> results\VALIDATION\phase2\router_live_up_console.txt

# Build side-by-side comparison from actual outputs
python results\VALIDATION\scripts\make_parser_comparison.py
```

Note: `scripts/run_grobid_fixtures.py` was **not** run because it writes into tracked `tests/fixtures/tei/*.tei.xml`
and `results/M2-022/live_run.json`; equivalent live TEI is saved under `results/VALIDATION/phase2/grobid_outputs/tei/`.

### Papermage blocker probe (already executed)

```powershell
python -m pip install --dry-run papermage==0.20.0
python -m pip install papermage==0.20.0
python -c "from papermage.recipes import CoreRecipe"   # ModuleNotFoundError: smashed
```

`papermage[predictors]` dry-run timed out downloading `smashed`; its pins
(`smashed==0.1.10`, `transformers==4.31.0`, `tokenizers==0.13.3`) conflict with installed
`transformers 4.46.3` / `tokenizers 0.20.3` (`phase2/papermage_blocker.json`). Do **not** downgrade the
approved environment without owner approval.

## 3. Phase 3 — M3 readiness (read-only; no M3 code exists)

```powershell
$env:PYTHONIOENCODING='utf-8'
python results\VALIDATION\scripts\run_m3_readiness.py *> results\VALIDATION\phase3\m3_readiness_console.txt
python -m pip install "bert-score==0.3.13" --disable-pip-version-check *> results\VALIDATION\phase3\bert_score_install.txt
```

GPU training commands are **not runnable** because M3 code/configs are absent; see
`results/VALIDATION/reports/M3_READINESS_REPORT.md` §4 for the planned (not-yet-existing) entry points.

## 4. Phase 4 — manual review pack

```powershell
python results\VALIDATION\scripts\build_phase4_review_pack.py
```

Outputs: `results/VALIDATION/phase4/{manual_review_sheet.csv,review_pack.json,README.md}` — human fields
intentionally blank, not signed by the agent.
