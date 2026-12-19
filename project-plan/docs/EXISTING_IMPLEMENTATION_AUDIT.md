# EXISTING_IMPLEMENTATION_AUDIT.md

**Audit basis:** second-hand, from `CSM_C07_Project_Handover_M1_M2.md` §3–§5, §9. The planner could not open the repository. Every row below is **UNVERIFIED-BY-PLANNER**; task `INT-000` re-audits against real files and updates this table with actual line-level evidence.

Status labels: `COMPLETE-VERIFIED` · `IMPLEMENTED-UNTESTED` · `PARTIAL` · `PLANNED` · `MISSING` · `REPLACE/CORRECT`.

## A. M1 artifacts (`Gnana Prasuna/`)

| Item | Handover evidence | Planned label | Notes / action |
|---|---|---|---|
| Dataset investigation (arXiv, PubMed, SciTLDR, Multi-XScience) | M1_1, M1_2 reports, inspection scripts | IMPLEMENTED-UNTESTED (reports present) | Re-run scripts; confirm outputs match reports (M1-001) |
| BAGELS / LimitGen inspection | Reports present | IMPLEMENTED-UNTESTED | Relevant to limitation/gap supervision (M3 eval) |
| Licence audit/review, selection matrix | M1_3 docs, PUBMED audit | PARTIAL | Some article-specific verification pending |
| Recent-paper collection (arXiv), overlap analysis | Scripts + CSV/JSON | IMPLEMENTED-UNTESTED | Reuse as seed corpus for M2/M3 evaluation |
| Relevance screening + shortlist | M1_4 report | PARTIAL | Final approval, licence checks, full-text inspection pending |

## B. Backend prototype (`Pavan/`)

| Item | Handover evidence | Planned label | Notes / action |
|---|---|---|---|
| `gap_engine.py` PDF text (PyMuPDF) | §4.1 | IMPLEMENTED-UNTESTED | Page-flattened; no provenance → wrap with parser abstraction |
| spaCy sentence split, 8–60 word filter | §4.1 | IMPLEMENTED-UNTESTED | Keep |
| SBERT (`all-MiniLM-L6-v2`) anchor-similarity extraction, threshold 0.28, top-4/category | §4.1 | IMPLEMENTED-UNTESTED | Anchors hand-written; no eval on real papers |
| 5-category gap classification | §4.1 | PARTIAL / REPLACE-CORRECT | argmax with **no minimum threshold**; score mislabelled as confidence; recommendation templates not evidence-based |
| Init message says "SciBERT/SBERT" | §4.1 | REPLACE/CORRECT | Message is misleading; code uses MiniLM |
| `gap_pipeline.py` (SciBERT helper) | §4.2 | PARTIAL | SciBERT helper unused in main path; candidate for ablation only |
| `evaluate_pipeline.py` (20-sentence benchmark) | §4.3 | PARTIAL | Sanity check only; replace with larger labelled set (M3) |
| `Connections with members.txt` + sample JSON | §3.3 | COMPLETE (contract artifact) | Treat sample JSON as frontend contract v0; preserve fields |
| `Pavan/README.md` architecture (BART, BERTopic, FAISS, Streamlit, reports) | §5 | PLANNED (docs only) | Do NOT treat as implemented |
| Reference PDFs (Transformer, BART, PEGASUS, SciBERT) | §3.3 | COMPLETE (reading material) | Used in research/ analysis |

## C. Missing (per handover §3.4, §9)

GROBID integration · parser comparison report · Semantic Scholar adapter · metadata normalisation/dedup · PDF intake/validation service · T5/BART/PEGASUS evaluation · BART summariser (README-only) · BERTopic/FAISS · frontend/UI · report export · multi-paper comparison · evidence-grounded cross-paper gap synthesis · database/storage · API · tests · Docker · end-to-end workflow.

## D. Technical debt and risks identified (from the handover descriptions)

1. Script-style code; models loaded at import time → slow tests, hard to reuse. (Action: lazy-load singleton.)
2. Heuristic reference stripping ("References" heading late in doc) can truncate or leak refs.
3. Output lacks page/section provenance.
4. Three overlapping scripts (`gap_engine`, `gap_pipeline`, `evaluate_pipeline`) → duplicated anchors/taxonomy. (Action: single `taxonomy.py`.)
5. No tests, no pinned dependencies known.
6. Hard-coded paths (`gap_pipeline.py` processes its own directory).
7. Unknown: spaCy model download instructions, Python version, requirements file.

## E. Reusable assets

- Gap taxonomy (5 categories) and anchor phrases → move to config.
- Text cleaning functions (unicode normalisation, de-hyphenation) → reuse in fallback parser.
- Arxiv-collection scripts and CSVs → seed paper set.
- Sample output JSON → API contract v0.

## F. Potential conflicts

- Streamlit (README) vs Next.js/React skills of the backend author vs unknown frontend member's choice → Q-04.
- Python dependency clash risk: torch + transformers + sentence-transformers + spaCy on 16 GB CPU-only machine; pin versions.
