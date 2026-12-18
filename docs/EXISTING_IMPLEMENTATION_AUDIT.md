# EXISTING_IMPLEMENTATION_AUDIT.md (verified by INT-000, 2026-12-18)

**Audit basis:** direct inspection of repository at commit `1393098` (main) + branch `origin/gnana/m1-m5-update` (read-only) + `Pavan/` PDFs. No row below is "UNVERIFIED-BY-PLANNER".

Status labels: `COMPLETE-VERIFIED` · `IMPLEMENTED-UNTESTED` · `PARTIAL` · `PLANNED` · `MISSING` · `REPLACE/CORRECT`.
Line references are to the files as committed in `main` unless noted.

## A. M1 artifacts (`Gnana Prasuna/`) — re-audited in M1-001 (2026-12-18)

**M1-001 evidence:** `m1/reports/M1_AUDIT.md`, `results/M1-001/inventory.csv` (80 files, sizes+SHA-256), `results/M1-001/rerun_summary.json` + `results/M1-001/rerun/*.log` (22 local-only scripts re-run in isolated copies, all exit 0; 27 NOT-RERUN with reasons), `results/M1-001/claims_check.json` (28 claims: 10 Y, 1 N, 17 NA). Nothing in `Gnana Prasuna/` was modified.

| Item | Verified evidence | Label | Notes / action |
|---|---|---|---|
| Dataset investigation arXiv/PubMed | `docs/M1_1_Dataset_Card.md` (published counts); scripts `src/inspect_arxiv.py`, `inspect_pubmed.py`, `verify_all_datasets.py` (HF streaming); M1-001: 6 HF scripts NOT-RERUN (network/HF), generated M1.1 report reproduces after date normalisation only | IMPLEMENTED-UNTESTED | Streaming sample checks only; external split counts not re-fetched; conflict: M1.1 report says 3 records/split, Dataset Card says 1 sample/split; historical datasets 3.6.0 vs pinned 3.0.1. M1-002/006. |
| Multi-XScience inspection | `reference/M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md` (30,369/5,066/5,093; HF `allenai/multixscience_dense_max`; licence unknown); M1-001: script NOT-RERUN (HF), but live HF API + datasets-server on 2026-12-18 confirm splits/total 40,528 and `license:unknown` (`results/M1-001/external_checks.json`); report markdown is escaped | IMPLEMENTED-UNTESTED | Counts/licence externally confirmed; script not re-executed; PR #1 adds metadata file. M1-006/011. |
| SciTLDR inspection | No report on `agent/m0-m3`; `src/inspect_scitldr.py` exists (HF streaming, NOT-RERUN); PR #1 branch has a report not merged | PARTIAL | M1-006/011 must document SciTLDR split + licence (no local data). |
| BAGELS inspection | `reference/BAGELS_INSPECTION_REPORT.md`: 13,986 JSON files, folder counts, 30-record pilot, licence pending; M1-001: generator `create_bagels_report.py` contains only hard-coded text (reproduces after date normalisation); HF inspection scripts NOT-RERUN; count conflict: report NeurIPS = 404+2,830+4,239=7,473 vs selection matrix 7,069 across two folders; internal arithmetic consistent | PARTIAL | Template reproduces, data counts not re-verified locally; pilot only; annotation noise noted; licence pending. M1-007. |
| LimitGen inspection | `reference/LIMITGEN_INSPECTION_REPORT.md`: syn 1,000 records/11 categories, human 1,000 papers/6,046 comments, mapping 1,000/1,000, licence pending; M1-001: generator `create_limitgen_report.py` hard-coded text regenerates byte-identically; HF inspection scripts NOT-RERUN; internal arithmetic consistent | PARTIAL | Data counts not independently verified locally; licence pending in old report (paper says CC BY 4.0 — check in M1-002). M1-007. |
| Licence audit / selection matrix | `M1_3_LICENSE_REVIEW.md`, `M1_3_DATASET_SELECTION_MATRIX.md`, `PUBMED_LICENSE_AUDIT_REPORT.md`, `licence_registry.csv` (2 rows only); M1-001: PubMed report regenerates from `batch_license_results.csv` after date normalisation; `verify_complete_license_audit.py` confirms 10 rows (arXiv 5/PubMed 5), status 3 excluded_unclear/7 pending_review, 5 PubMed not_determined; selection matrix generator is hard-coded; `classify_pubmed_licenses.py` + `create_pubmed_compatibility_review.py` are non-idempotent mutators that overwrite later PMC3770628 evidence text | PARTIAL | Registry incomplete; BAGELS/LimitGen PENDING; PubMed pilot `not_determined`; do not rerun mutators on final CSV. M1-002. |
| Recent-paper collection (arXiv) | `src/collect_m1_4_recent_papers.py`, `collect_m1_4_targeted_papers.py` (NOT-RERUN, arXiv network); JSON/CSV present; report §3–§5 (200 broad + 200 targeted; 30 reviewed: 8 INCLUDE/15 MAYBE/7 EXCLUDE; all licence PENDING §6); M1-001: `compare_m1_4_collections.py` + targeted/broad screening scripts rerun with byte-identical CSV outputs; 200/200 unique, overlap 0, all dates/categories valid, HIGH 60/MEDIUM 123/LOW 17 | PARTIAL | Metadata only, no PDFs; collection step unverified from network; local screening/overlap reproducible; 0 overlap only between the two pools. M1-009. |
| Relevance screening + shortlist | `M1_4_MANUAL_SCREENING_REPORT.md` §5.1 table, `m1_4_manual_review_shortlist.csv` (30 rows; 8/15/7; licence PENDING 30; final NOT_APPROVED 30); M1-001: `create_m1_4_screening_report.py` reproduces report after date normalisation; `create_m1_4_manual_review_shortlist.py` rerun resets all 30 manual labels to PENDING/blank and row `2610.09529` abstract in saved CSV has appended note text (CSV quoting bug) | PARTIAL | Manual decisions not script-reproducible; saved shortlist has 1 corrupted abstract field; final approval NOT_APPROVED; full-text inspection pending. M1-003/004. |
| Protocol / numeric targets (M1.5) | Not in `main`; on PR #1 branch (`M1_5_NUMERIC_TARGETS.md`, `M1_MASTER_PROTOCOL_AND_LICENSES.md`) | PLANNED (PR #1) | Not merged; our M1-010 produces the frozen root `m1/reports/PROTOCOL.md` + `config/m3/targets.yaml`. |
| Data files / scripts hygiene | 49 `.py` in `Gnana Prasuna/` (47 in `src/` + `reference/scientific_papers.py` HF loader copy + `test.py` greeting), 80 files total in inventory; M1-001 reran 22 local-only scripts (all exit 0), 27 NOT-RERUN (25 network/HF, 1 missing original ZIP archives, 1 library copy); no tests/CLI/package; hard-coded report generators; report date/timestamp normalisation required for 5 generators | PARTIAL | Keep as-is; wrap in `m1/`; do not edit. Non-idempotent CSV mutators documented in `M1_AUDIT.md` §4. |

## B. Backend prototype (`Pavan/`)

| Item | Verified evidence | Label | Notes / action |
|---|---|---|---|
| `gap_engine.py` (136 lines): functions `clean_pdf`, `parse_discourse`, `build_recommendation`, `classify_gaps`, `identify_research_gaps` | `fitz` import line 9, `spacy.load` line 15, `SentenceTransformer("all-MiniLM-L6-v2")` line 16; banner "SciBERT/SBERT" line 14; TAXONOMY lines 18–24; anchors lines 29–34; embeddings computed at import lines 27, 35 | IMPLEMENTED-UNTESTED (legacy) | Uses **MiniLM not SciBERT**. Snapshot to `legacy/` in M2-002; do not modify original. |
| `clean_pdf` | lines 38–52: page text joined, references cut only on pages after 75% via regex `\n(References\|BIBLIOGRAPHY\|REFERENCES)\n` (41–47); NFKD, de-hyphenation (50), punctuation map (51), whitespace collapse (52) | IMPLEMENTED-UNTESTED | Page/section provenance lost; flattened text. |
| `parse_discourse` | sentences 8–60 words, filters `[n]`, `(YYYY)`, `section/table/figure` (60); cosine vs anchor embeddings; keep if ≥ 0.28; top 4 per kind (69–75); extra keyword pass for methodology (77–81) | IMPLEMENTED-UNTESTED | Threshold 0.28, top-4 internal. |
| `classify_gaps` | lines 97–115: cosine vs category prototypes, `argmax`, **no minimum threshold**, `confidence_score = round(cos,3)` (108–111), sorted desc | PARTIAL / REPLACE-CORRECT | Cosine is not a probability; no provenance. |
| `identify_research_gaps` output | lines 130–136: contributions/methodology/limitations/future_work = top-3, identified_gaps = top-4; gap keys `gap_category`, `confidence_score`, `statement`, `recommendation` (109–113) | PARTIAL (contract mismatch v0) | Frontend sample (`Connections with members.txt` lines 21–27) uses `category`/`confidence`; see PLAN_DELTAS D-03. |
| `gap_pipeline.py` (164 lines) | imports `torch`/`transformers`/`AutoModel` lines 7–8; loads SciBERT lines 21–24; `extract_scibert_embeddings` lines 64–71 never referenced afterwards; TAXONOMY lines 27–33; keyword list adds `batch size` line 97; output has `paper_name`, `total_*`, `methodologies` lines 145–154; `__main__` processes PDFs in its own dir lines 157–164 | PARTIAL | SciBERT helper dead code in main path; hard-coded paths. |
| `evaluate_pipeline.py` (87 lines) | hard-coded 20 `GROUND_TRUTH` sentences lines 48–73; multi-prototype taxonomy lines 15–36; prints accuracy + classification report (86–87) | PARTIAL | Smoke check only; taxonomy not shared. |
| `Connections with members.txt` | sample JSON lines 4–53 (keys verified above); backend note line 56–57 | COMPLETE (contract artefact) | Treat as frontend contract v0; preserve sample key set. |
| `Pavan/README.md` (75 lines) | describes SBERT, `facebook/bart-large-cnn`, BERTopic, FAISS, Streamlit, PDF/DOCX reports (lines 5, 15–29, 57, 61, 69–70) | PLANNED (docs only) | None of BART/BERTopic/FAISS/Streamlit/report export exists in code. |
| Reference PDFs | `Pavan/*.pdf` (4 files), readable text | COMPLETE (reading material) | Keep untouched; not re-committed by agent. |

## C. Missing at audit time (verified)

GROBID integration/client/docker · parser comparison · papermage adapter · PyMuPDF structured parser (new) · heading normaliser · Semantic Scholar adapter/search/graph (citations, references, links) · metadata normaliser/dedup · PDF intake/validation · T5/BART/PEGASUS evaluation/fine-tuning · LED/LongT5 · section-wise summarisation · Ollama LLM client · `Summarizer` interface/registry · metrics harness/comparison table · chunk store/embeddings · storage layer · API · tests · CI · Docker compose · `requirements*.txt`/`pyproject.toml` · `.env.example` · data cards generated by script · licence registry YAML · protocol/targets config · recent-test-set CSV · scripts for reproducibility. (No frontend/UI: out of scope through M3.)

## D. Technical debt and risks (verified)

1. Script-style code; models loaded at import (gap_engine 15–16, gap_pipeline 15–24) → slow import/tests.
2. Heuristic reference stripping (gap_engine 41–47) can truncate or leak references; no section structure.
3. Output lacks page/section/para provenance.
4. Three overlapping scripts with **divergent** taxonomies/anchors (`gap_engine` 18–34 vs `gap_pipeline` 27–44 vs `evaluate_pipeline` 15–36).
5. No tests, no pinned dependencies, no requirements file.
6. Hard-coded paths (`gap_pipeline.py` 157–160 processes its own directory).
7. spaCy model `en_core_web_sm`, `all-MiniLM-L6-v2`, SciBERT and (for M3) HF models need downloads; not documented in a requirements/setup file.
8. `Pavan/README.md` overstates implementation; must not be cited as evidence of features.

## E. Reusable assets

- Gap taxonomy (5 categories) and anchor phrases → port verbatim to `analysis/taxonomy.py` only in optional bridge M2-060; legacy copy stays in `legacy/`.
- Text cleaning functions (NFKD, de-hyphenation, punctuation map, whitespace) → port into `parsing/text_clean.py` with equivalence tests (M2-021).
- `Gnana Prasuna/reference/` CSVs/JSON/XML (recent candidates, shortlist, licence evidence, metadata XML) → seed data for M1-005/009 and M1-002.
- Frontend sample JSON → contract v0 (M2-061 optional).

## F. Conflicts / open items

- Q-03: PR #1 (`gnana/m1-m5-update`) is open and contains M1 drafts + an M5 script (`Gnana Prasuna/m5_limitations.py`, out of scope).
- Q-04: frontend is M9 and out of scope; sample legacy JSON shape preserved for later.
- Licence uncertainty for BAGELS, LimitGen, Multi-XScience, SciTLDR (pending verification) → PENDING-EXTERNAL where needed.
- Python dependency load on 16 GB CPU-only machine: pin versions in `requirements.lock`; keep heavy ML imports lazy.
