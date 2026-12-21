# Independent Validation Package — M2 / M3

**Date:** 2026-12-20 (UTC)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`  
**Scope:** independent Phase 1–5 validation of M2 (parsing, papermage, Semantic Scholar) and M3 (model comparison).
No product code, frozen protocol/target, dataset, or existing evidence file was modified. All artifacts are
untracked under `results/VALIDATION/`. No commits or pushes were made.

## Reports (start here)

| Report | What it answers |
|---|---|
| [`reports/M2_REMEDIATION_REPORT.md`](reports/M2_REMEDIATION_REPORT.md) | **2026-12-21 Batches A–E remediation** (PyMuPDF/GROBID fixes, heading review pack, Papermage VILA subset, retrieval) |
| [`reports/M2_TEST_REPORT.md`](reports/M2_TEST_REPORT.md) | Full M2 test/validation findings (ingestion, PyMuPDF, **live GROBID**, router, schema, papermage, Semantic Scholar, M1→M2); §0 is the 2026-12-21 update |
| [`reports/M3_READINESS_REPORT.md`](reports/M3_READINESS_REPORT.md) | M3 prerequisite & readiness audit (protocol, approvals, licences, 0/26 paths, GPU, Ollama) |
| [`reports/MODEL_COMPARISON_REPORT.md`](reports/MODEL_COMPARISON_REPORT.md) | M3 model comparison — intentionally empty (`NOT IMPLEMENTED`) |
| [`reports/LATENCY_RESOURCE_REPORT.md`](reports/LATENCY_RESOURCE_REPORT.md) | Latency & memory for every parser/stage |
| [`reports/FAILED_TEST_REPORT.md`](reports/FAILED_TEST_REPORT.md) | Failing quality checks + blocked/not-run mandatory tests |
| [`reports/BLOCKER_REGISTER.md`](reports/BLOCKER_REGISTER.md) | B-01…B-14 blockers with owner + evidence |
| [`reports/TRACEABILITY_MATRIX.md`](reports/TRACEABILITY_MATRIX.md) | Requirement → status → evidence → blocker |
| [`reports/REPRODUCTION_COMMANDS.md`](reports/REPRODUCTION_COMMANDS.md) | Exact commands to reproduce every run |
| [`phase1/PHASE1_READINESS.md`](phase1/PHASE1_READINESS.md) | Phase 1 environment + baseline readiness |

## Key findings at a glance

> **2026-12-21 remediation update:** see [`reports/M2_REMEDIATION_REPORT.md`](reports/M2_REMEDIATION_REPORT.md). Batch A/B
> fixed the PyMuPDF structural quality/contract defects and recorded GROBID version evidence; Batch C built the 21-paper
> human-review pack (`human_verified=false`); Batch D added the VILA papermage adapter and a documented 4-PDF subset
> comparison (heuristic-blocks deviation, not stock CoreRecipe); Batch E implemented retrieval (M2-040–046) with live
> refs/links evidence, while live `/paper/search` remains HTTP 429 without an API key. The bullets below are the
> 2026-12-20 baseline unless marked otherwise.

- **Baseline:** 313 passed, 5 skipped (live GROBID, down at baseline). M2 unit subset 166 passed.
- **Ingestion:** 15/15 robustness cases; 26/26 corpus PDFs ingested (median 55 ms).
- **PyMuPDF (30 real PDFs, final rerun 2026-12-21):** 30/30 status ok, schema valid, median 6,456 ms;
  median 23.5 sections / 41 refs, 0/30 refs<10, 0 missing metadata, 1,340/1,340 `b<id>` markers, 0 leaks,
  `provider="parsed"`; provisional P 0.6808 / R 0.9285 / F1 0.7697 (`human_verified=false`, not VALIDATED).
  *Baseline 2026-12-20 defects (F-01..F-06) are resolved.*
- **GROBID (live, 30 real PDFs, rerun 2026-12-21):** 5/5 live pytest passed; 30/30 batch ok, schema valid;
  median 9,050 ms; median 20 sections / 41 refs; 0 missing title/abstract/authors; 1,800/1,800 `b<id>` markers;
  provisional P 0.5956 / R 0.7391 / F1 0.6686; 1/30 reference leak; no bbox coords. **Not human-gold-validated.**
- **Router:** GROBID down → 26/26 fallback to PyMuPDF; GROBID up → 30/30 via GROBID, 0 fallback, cache
  second-pass 18.32 ms (2026-12-20 baseline).
- **Papermage (M2-031):** **IMPLEMENTED / PARTIAL** — VILA adapter + 8 unit tests; 4-reference-PDF subset 4/4 ok,
  0 leaks, median 136,059 ms / 25.0 sections / 36.5 refs, provisional acc 0.9074 (2 papers with outline); compared on
  identical PDFs; stock `CoreRecipe` remains unusable (dead PubLayNet URL + Windows iopath bug), heuristic `blocks`
  deviation documented; full 30-PDF run not performed (B-01 narrowed).
- **Semantic Scholar (M2-040–046):** **IMPLEMENTED / TESTED (unit + live refs)** — 80 tests; dedup P=R=1.0 (50 pairs);
  PDF fetch 10/10; links 9/10 papers OK, 333/435 refs matched (76.6%); live search HTTP 429 / no API key / manual P@10 blank.
- **Missing M2:** 32 expected M2/M3 paths absent as of baseline (eval harness, chunking, storage, pipeline, API, e2e, reports);
  `papermage_parser.py` and `retrieval/` are now added.
- **M3:** **NOT IMPLEMENTED** (0/26 paths). Protocol `protocol-v1` absent, approvals pending (Q-06b/Q-07/Q-09/Q-10),
  5 dataset licences UNKNOWN, no GPU, no pilot CI. No model results exist or were fabricated.
- **Human review:** 10-paper pack ready in [`phase4/`](phase4/README.md); 21-paper heading review pack ready in
  [`phase2/heading_review_sheet.csv`](phase2/heading_review_sheet.csv) (`human_verified=false`); all human fields blank/unsigned.

## Deliverables that require a human (not done by agent)

- Owner/guide manual review + signature of `phase4/manual_review_sheet.csv` and the 21-paper heading review pack.
- Approve/revise M3 protocol (`config/m3/protocol.yaml`, tag `protocol-v1`) and Q-06b/Q-07/Q-09/Q-10.
- Record dataset licences permitting use for arXiv/PubMed/SciTLDR/MultiXScience/BAGELS.
- Decide papermage isolated-env/heuristic-blocks deviation and full-run scope, provide Semantic Scholar API key, and sign M2-011 human gold.
- Accept or reject M2/M3 (agent has not signed on anyone's behalf).

## Evidence folders

- `phase1/` — environment, baseline tests, matrix
- `phase2/` — ingestion, PyMuPDF, **GROBID live** (`realpdf_grobid.json`, `grobid_outputs/{tei,parsed}`,
  `grobid_pytest_live.txt`, `grobid_live_console.txt`), router down/up, schema, papermage, integration
- `phase3/` — readiness snapshot, bert-score install
- `phase4/` — manual review pack (`review_pack.json`, `manual_review_sheet.csv`, `README.md`)
- `reports/` — all Phase 5 reports
- `scripts/` — all validator scripts (read-only wrt product)
