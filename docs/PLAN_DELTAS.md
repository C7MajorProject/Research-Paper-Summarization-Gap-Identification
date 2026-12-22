# PLAN_DELTAS.md — plan vs. verified repository reality (INT-000)

Audit date: 2026-12-18. Auditor: implementation agent.
Starting commit (after fast-forward of local `main`): `139309808346f52d661237a646c4593afa79d2c3` ("Add Mathematical Prediction project documentation").
Plan copy committed at `project-plan/` (verbatim copy of `Sathwik/csm-c07-plan/`; read-only reference).
Source of truth: `project-plan/docs/OFFICIAL_MODULE_PLAN.md`.

## 1. Repository state found

| Fact | Evidence |
|---|---|
| `origin/main` = `1393098`; local clone was one commit behind (`4d18a52`) and was fast-forwarded. | `git log --oneline -3` |
| Other remote branches: `origin/sathwikD` (`8b12e27`), `origin/gnana/m1-m5-update` (`c7f6155`). | `git ls-remote origin` |
| Open pull request #1: `gnana/m1-m5-update` → `main`, title "Complete Module 1 (SciTLDR, M1.5 targets, master license protocol) and add M5 starter" (not merged, not draft). It adds `M1_5_NUMERIC_TARGETS.md`, `M1_MASTER_PROTOCOL_AND_LICENSES.md`, `M1_2_SCITLDR_INSPECTION_REPORT.md`, SciTLDR/MultiXScience metadata, and `Gnana Prasuna/m5_limitations.py`. | `gh pr list`, `gh pr view 1` |
| Working tree had untracked `Sathwik/csm-c07-plan/` (the plan handed to the agent). Copied to `project-plan/` and left `Sathwik/` untracked. | `git status` |
| No guide-meeting slides (`*.pptx`), no `CSM_C07_Project_Handover_M1_M2.md`, no `cs-*.pdf` of the handover. | filesystem search |
| `C7-Abstract.pdf` contains the registration form + abstract + reference list [1]–[5]; it does **not** contain the M0–M10 module table (the plan's `OFFICIAL_MODULE_PLAN.md` is the transcription supplied by the user). | pypdf text extraction, 2 pages |
| Four reference PDFs exist under `Pavan/`: Attention (15 pp.), BART (10 pp.), PEGASUS (55 pp. file), SciBERT (6 pp.). All open and yield text with `pypdf`. | pypdf extraction |
| No frontend/backend code outside `Pavan/`, no `requirements*.txt`, no tests, no Docker, no GROBID/S2 code. | `git ls-files` |

## 2. Verified findings in `Pavan/` (contradictions with README/handover)

1. **`gap_engine.py` uses MiniLM, not SciBERT.** It loads `spacy.load("en_core_web_sm")` and `SentenceTransformer("all-MiniLM-L6-v2")` at import (lines 15–16) and prints the misleading banner `"Initializing SciBERT/SBERT Inference Engine..."` (line 14). No SciBERT import in this file.
2. **Frontend sample JSON keys differ from the engine output keys.** `Pavan/Connections with members.txt` (lines 4–53) uses `identified_gaps[].category` and `.confidence`; `gap_engine.py` emits `gap_category` and `confidence_score` (lines 109–113), plus different recommendation texts. There is also a top-level mismatch: sample has all five keys; engine truncates to 3 items for contributions/methodology/limitations/future_work and 4 gaps (lines 130–136).
3. **`gap_pipeline.py` loads SciBERT at import (lines 21–24) but never calls `extract_scibert_embeddings` (defined lines 64–71).** Its `TAXONOMY` differs slightly from `gap_engine.py` ("gradient vanishing" without "optimization", line 29), its keyword list adds `"batch size"` (line 97), and its output shape differs (`total_*`, `methodologies` plural, top-2/top-3; lines 145–154).
4. **`evaluate_pipeline.py` is a 20-sentence hard-coded smoke check** (lines 48–73) using its own multi-prototype taxonomy (lines 15–36) that is not shared with the engine. It is not a labelled benchmark.
5. **`Pavan/README.md` describes an architecture that is not implemented**: BART (`facebook/bart-large-cnn`), BERTopic, FAISS, Streamlit, report export, citation fetching. Only 3 Python scripts exist.
6. **Model loading at import time** in `gap_engine.py` (lines 15–16, 27, 35) and `gap_pipeline.py` (15–24, 27–44).
7. `gap_engine.py` flattens all pages to one string (`clean_pdf`, lines 38–52) and only looks for a references heading in pages after 75% of the document (lines 43–47) — provenance is lost.
8. `classify_gaps` uses `argmax` with **no minimum similarity threshold** and rounds cosine similarity into `confidence_score` (lines 105–115); threshold `0.28` and top-4 are used for extraction (lines 72–75).
9. `Pavan/README.md` and root `README.md` are narrative only; root README lists BART/T5/PEGASUS as "under consideration", no implementation.

## 3. Verified findings in `Gnana Prasuna/` (M1 work)

- 47 scripts under `Gnana Prasuna/src/`, 25 files under `Gnana Prasuna/reference/` plus `docs/M1_1_Dataset_Card.md`. Most scripts are one-shot inspection helpers that load Hugging Face `datasets` in streaming mode or call arXiv APIs (e.g. `verify_all_datasets.py`, `collect_m1_4_recent_papers.py`); no package, tests, or CLI.
- Reports exist for M1.1 (arXiv/PubMed), M1.2 (Multi-XScience only in `main`; SciTLDR report is only on `origin/gnana/m1-m5-update`), M1.3 (BAGELS/LimitGen inspection, selection matrix, licence review), M1.4 (recent-paper collection and screening), PubMed licence audit, and `M1_1_Dataset_Card.md`.
- **Licences are unresolved for BAGELS and LimitGen** (`M1_3_LICENSE_REVIEW.md`: both "PENDING LICENCE REVIEW"; BAGELS HF metadata `"license": "other"`, LimitGen metadata `{}`). Multi-XScience report says HF metadata licence unknown (PR #1 adds a metadata file stating MIT — must be re-verified from the HF card/repo before use).
- **`licence_registry.csv` has only 2 rows** (one PubMed sample CC BY-NC-SA 3.0; one arXiv 1405.3379 excluded_unclear) — not a machine-readable registry covering all datasets.
- **M1.4 recent collection**: broad 200 + targeted 200 arXiv records in 2026-01-01…2026-10-31; 30 HIGH candidates manually reviewed (8 INCLUDE, 15 MAYBE, 7 EXCLUDE); all 30 licence statuses PENDING and NOT_APPROVED; no PDFs downloaded; overlap between the two arXiv pools = 0 only.
- No frozen split manifests, no numeric-target config, no data cards for BAGELS/LimitGen/SciTLDR in `main` (partial drafts exist in PR #1 branch).
- Raw data files in `reference/` include metadata XML (≈500 KB each), CSVs (up to ≈350 KB) and two large candidate JSON files (≈450 KB each). No PDFs or HF caches committed.

## 4. Plan deltas (conflicts / clarifications vs `OFFICIAL_MODULE_PLAN.md`)

| # | Plan assumption | Reality | Resolution (plan wins) |
|---|---|---|---|
| D-01 | Plan says Q-03 "latest branch/commit" unknown | `main` at `1393098`; open PR #1 branch has extra M1 drafts + an M5 script | Work on `agent/m0-m3` from `main`; do not merge PR #1; copy nothing from M5. Recorded as open question Q-03. |
| D-02 | INT-000 says open guide slides + handover | Neither file exists in repo or branches | Slides/handover not available; audit based on actual files. If slides exist elsewhere the team must supply them. |
| D-03 | `Docs/DATA_AND_API_CONTRACTS.md` §2 says verify exact field names in `Connections with members.txt` | Verified: sample uses `category`/`confidence`; engine uses `gap_category`/`confidence_score` | M2-061 bridge (OPTIONAL) is out of the official M1–M3 critical path; when/if built, `to_legacy` must match the sample JSON key set (section 2 wins). |
| D-04 | Plan lists `semanticscholar` as named tool (official 2.3) | Package not installed yet; live S2 API returned HTTP 429 on a first unauthenticated request on 2026-12-18 | Implement client behind our interface; attempt `semanticscholar` package where feasible, otherwise raw `httpx` with identical endpoints/params documented; live run is PENDING-EXTERNAL if rate limits persist. |
| D-05 | Plan expects BAGELS/LimitGen loaders + splits (M1-007) | Licence status PENDING for both | Build loaders/split manifests; mark use PENDING-EXTERNAL with blocker (licence clarification); do not redistribute data. |
| D-06 | M1.4 "recent-paper set" cutoff after all model cut-offs | Existing collection window 2026-01-01…2026-10-31 is after public cut-offs (T5/BART/PEGASUS/LED/LongT5 2019–2021; Ollama model card must be recorded); all licences still PENDING | Build `recent_test_set.csv` from existing candidates with metadata; mark licence status; human confirms UNKNOWN licences. |
| D-07 | `Pavan/README.md` implies BART/BERTopic/FAISS/Streamlit exist | Not implemented | Audit rows marked IMPLEMENTED-UNTESTED / PLANNED / MISSING; no claim of SciBERT use. |
| D-08 | `OFFICIAL_REQUIREMENTS.md` §3 "Team status [H]: investigation artifacts largely exist" | Verified: reports/scripts exist; reproducibility partial (network dependent); licence registry tiny | Updated root `docs/OFFICIAL_REQUIREMENTS.md` wording; no change to official scope. |

## 5. Existing assets reusable

- `Pavan/*.py` copied verbatim to `legacy/` (M2-002) for characterisation only; `Pavan/` and `Gnana Prasuna/` are never modified.
- `Gnana Prasuna/reference/*.csv|json|xml` as seed data for M1 corpus/recent set and licence evidence.
- The 4 PDFs under `Pavan/` are local fixtures (already tracked in `main`; not re-committed by agent). Note licences of those PDFs are not verified for redistribution — existing repo state not changed.
- `Pavan/Connections with members.txt` frontend contract v0 (key names verified above).

## 6. Environment verified

- Windows 11, Python 3.10.7 (global interpreter), no `nvidia-smi` → no GPU. 16 GB RAM class laptop assumed.
- Global site-packages already include: pydantic 2.10.4, pydantic-settings 2.7.0, fastapi 0.115.6, httpx 0.28.1, SQLAlchemy 2.0.36, pytest 8.3.4, PyYAML 6.0.3, pypdf 6.17.0, torch 2.5.1 (CPU), numpy 2.2.1, pandas 2.2.3, scikit-learn 1.6.0, matplotlib 3.9.2.
- Missing at audit time (to be installed / listed in requirements): PyMuPDF, transformers, peft, datasets, rouge-score, bert-score, rapidfuzz, lxml, respx, `semanticscholar`, spacy, sentence-transformers, papermage.
- Network: arXiv API reachable (HTTP 200 for `id_list=2505.18207`); PyPI reachable; Semantic Scholar Graph API returned HTTP 429 without an API key at first attempt. GitHub CLI authenticated as `Sathwik-Devireddy` with `repo`/`workflow` scopes.
- Git identity for commits set locally to `Sathwik-Devireddy <165791347+Sathwik-Devireddy@users.noreply.github.com>` (repo-local config; no secrets stored).
