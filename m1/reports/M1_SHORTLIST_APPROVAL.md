# M1-004 — Shortlist full-text inspection and approval record

**Status:** full-text inspection TESTED; approval **PENDING-HUMAN** (no human signature recorded).
**Inputs:** `m1/data/shortlist_licence_check.csv` (M1-003; 30/30 rows checked, 0 UNKNOWN: 19 OK / 11 RESTRICTED), `Gnana Prasuna/reference/m1_4_manual_review_shortlist.csv` (prior manual screening labels, read-only).
**Outputs:** `m1/data/shortlist_final.csv` (30 rows, 26 columns, no empty cells); `results/M1-004/fulltext_checks.json`, `inspect_console.txt`, `summary.json`.

## Criteria (applied per paper)

1. **On-topic:** prior manual screening decision is INCLUDE or MAYBE (EXCLUDE = N).
2. **English:** heuristic check on extracted text (common English stopwords >= 20 in first 8000 chars; latin letter ratio >= 0.6).
3. **Parseable PDF / text layer:** arXiv PDF downloaded locally to ignored `data/shortlist_pdfs/` (3 s rate limit; never committed), `%PDF` verified, PyMuPDF text extraction has **> 3000 characters**.
4. **Limitations/future-work text:** at least one detected line-heading for limitations or a future-work phrase in the extracted text.
5. **Licence OK:** M1-003 status `OK` (CC BY/CC BY-SA/CC0); `RESTRICTED` papers are not approved (they may be parsed locally for inspection, but redistribution/clear reuse is not established).
6. **Final decision `Y`** only if all criteria pass **and** the prior manual screening decision is `INCLUDE`. `MAYBE` and `EXCLUDE` are `N` pending further human review; no row is human-approved yet.

## Results

- Shortlisted papers inspected: **30/30**; all 30 PDFs had a text layer > 3000 chars; all 30 passed the English heuristic.
- Licence status: **OK 19**, **RESTRICTED 11**, **UNKNOWN 0**.
- Final decision prefill: **Y 6**, **N 24**.
- `approved_by` and `approval_date` are `PENDING-HUMAN` for all 30 rows; **no approval is claimed**.
- Restricted-licence PDFs (11) were downloaded only into the local ignored cache for text-layer inspection; no PDF files are committed to git.

## Per-paper decisions

| arXiv ID | Prior manual | Licence | Status | Pages | Chars | English | Lim. section | Future text | Final | Reason |
|---|---|---|---|---:|---:|---|---|---|---|---|
| 2609.05505 | INCLUDE | CC BY 4.0 | OK | 22 | 81246 | Y | N | Y | **Y** | all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending |
| 2608.11973 | MAYBE | CC BY 4.0 | OK | 5 | 25546 | Y | N | N | **N** | prior manual screening decision MAYBE (not approved without human review); no limitations heading/future-work text detected |
| 2608.26150 | MAYBE | CC BY 4.0 | OK | 12 | 43505 | Y | N | Y | **N** | prior manual screening decision MAYBE (not approved without human review) |
| 2606.05494 | EXCLUDE | CC BY-SA 4.0 | OK | 6 | 31684 | Y | N | Y | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic |
| 2606.05436 | MAYBE | CC BY 4.0 | OK | 24 | 64240 | Y | Y | N | **N** | prior manual screening decision MAYBE (not approved without human review) |
| 2606.03867 | MAYBE | arXiv non-exclusive distribution 1.0 | RESTRICTED | 31 | 108276 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2604.15385 | EXCLUDE | arXiv non-exclusive distribution 1.0 | RESTRICTED | 42 | 188863 | Y | N | Y | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic; licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2604.11307 | INCLUDE | CC BY-NC-SA 4.0 | RESTRICTED | 26 | 90308 | Y | Y | Y | **N** | licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2603.23849 | MAYBE | CC BY 4.0 | OK | 24 | 118727 | Y | Y | N | **N** | prior manual screening decision MAYBE (not approved without human review) |
| 2602.08709 | EXCLUDE | CC BY-SA 4.0 | OK | 10 | 38936 | Y | Y | N | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic |
| 2601.04377 | MAYBE | CC BY 4.0 | OK | 31 | 108096 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review) |
| 2610.38267 | EXCLUDE | CC BY 4.0 | OK | 13 | 38522 | Y | N | Y | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic |
| 2610.19003 | MAYBE | CC BY-NC-SA 4.0 | RESTRICTED | 10 | 25073 | Y | N | N | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse); no limitations heading/future-work text detected |
| 2610.09529 | MAYBE | CC BY 4.0 | OK | 12 | 39073 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review) |
| 2609.19601 | INCLUDE | CC BY 4.0 | OK | 12 | 73513 | Y | Y | Y | **Y** | all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending |
| 2609.17291 | INCLUDE | CC BY 4.0 | OK | 32 | 114005 | Y | N | Y | **Y** | all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending |
| 2609.22248 | INCLUDE | CC BY 4.0 | OK | 23 | 58563 | Y | Y | Y | **Y** | all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending |
| 2609.03235 | EXCLUDE | arXiv non-exclusive distribution 1.0 | RESTRICTED | 12 | 38069 | Y | N | N | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic; licence status RESTRICTED (not OK for redistribution/clear reuse); no limitations heading/future-work text detected |
| 2608.26500 | MAYBE | CC BY-NC-ND 4.0 | RESTRICTED | 24 | 134353 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2608.18988 | MAYBE | CC BY-NC-SA 4.0 | RESTRICTED | 40 | 139419 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2608.14055 | MAYBE | CC BY 4.0 | OK | 37 | 76311 | Y | N | N | **N** | prior manual screening decision MAYBE (not approved without human review); no limitations heading/future-work text detected |
| 2608.10047 | MAYBE | CC BY 4.0 | OK | 89 | 355687 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review) |
| 2608.07250 | INCLUDE | CC BY 4.0 | OK | 45 | 163166 | Y | Y | Y | **Y** | all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending |
| 2607.28006 | MAYBE | arXiv non-exclusive distribution 1.0 | RESTRICTED | 20 | 68195 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2608.00036 | MAYBE | arXiv non-exclusive distribution 1.0 | RESTRICTED | 32 | 114674 | Y | N | N | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse); no limitations heading/future-work text detected |
| 2608.14626 | EXCLUDE | CC BY 4.0 | OK | 13 | 50774 | Y | N | Y | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic |
| 2607.15829 | EXCLUDE | CC BY 4.0 | OK | 23 | 86462 | Y | N | Y | **N** | prior manual screening decision EXCLUDE (off-topic); not on-topic |
| 2607.13123 | MAYBE | CC BY-NC-ND 4.0 | RESTRICTED | 22 | 109859 | Y | Y | Y | **N** | prior manual screening decision MAYBE (not approved without human review); licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2607.24799 | INCLUDE | arXiv non-exclusive distribution 1.0 | RESTRICTED | 7 | 22303 | Y | Y | N | **N** | licence status RESTRICTED (not OK for redistribution/clear reuse) |
| 2608.26145 | INCLUDE | CC BY 4.0 | OK | 10 | 42438 | Y | Y | Y | **Y** | all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending |

## Provisionally passing papers (still require human approval)

| arXiv ID | Title | Licence | Evidence |
|---|---|---|---|
| 2609.05505 | SciLitBench: Benchmark and Design Principles for LLM-Powered Systematic Literature Reviews | CC BY 4.0 | https://arxiv.org/abs/2609.05505 |
| 2609.19601 | FootprintRAG: Visual Analytics for Evidence Context Refinement in RAG-based Scientific Literature Exploration | CC BY 4.0 | https://arxiv.org/abs/2609.19601 |
| 2609.17291 | Extracting ontology-compliant knowledge from scientific text describing irradiated materials using large language models | CC BY 4.0 | https://arxiv.org/abs/2609.17291 |
| 2609.22248 | Checkpoints Are Not Enough: Trust Calibration in CoSLR, a Human-AI System for Systematic Literature Reviews | CC BY 4.0 | https://arxiv.org/abs/2609.22248 |
| 2608.07250 | Artificial Intelligence Can Match Domain Experts in Evidence Extraction and Critical Appraisal of Microbial Oncogenesis Research Publications | CC BY 4.0 | https://arxiv.org/abs/2608.07250 |
| 2608.26145 | LLMs for Academic Workflows: An Evaluation of Literature Reviews Generated with Short and Long Context Windows of LLMs | CC BY 4.0 | https://arxiv.org/abs/2608.26145 |

## Approval sign-off — PENDING-HUMAN

No guide/team approval has been recorded. A human must review the table above, add the sign-off below, and replace the `PENDING-HUMAN` cells in `m1/data/shortlist_final.csv` for approved rows before any corpus use.

- Approver name: ______________________
- Role / guide: ______________________
- Approval date (YYYY-MM-DD): __________
- Approved arXiv IDs / exceptions: ______________________________________________
- Decision: **PENDING-HUMAN**
