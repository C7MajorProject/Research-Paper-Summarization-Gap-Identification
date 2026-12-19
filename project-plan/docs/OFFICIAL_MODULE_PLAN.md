# OFFICIAL_MODULE_PLAN.md — source of truth (transcribed from the user's registration form and module table, 2026-12-18)

This file supersedes every assumption in the handover document. If anything elsewhere in this folder conflicts with this file, **this file wins**.

## Registration form
- Batch CSM-C07, research-oriented. Date 31-07-2026. Guide Dr. P. Sri Hari.
- Team: 23BQ1A42E6 Pulagam Gnana Prasuna; 23BQ1A42J3 Devireddy Venkata Pavan Sathwik; 24BQ5A4217 Tinnaluri Pavan Sai; 23BQ1A42G6 Shaik Shazia.
- **Base paper:** not designated on the form; one from 2023+ is required. **Suggested:** Al Azher et al., *BAGELS: Benchmarking the Automated Generation and Extraction of Limitations from Scholarly Text* (Findings of EMNLP 2025; arXiv 2505.18207) — covers limitations/gaps, provides data+code, includes fine-tuned T5, BART, PEGASUS baselines. Form ref [1] (Daraghmi et al., 2025) remains the model-comparison reference.
- Supporting references (form): [1] Daraghmi, Atwe & Jaber, *A Comparative Study of PEGASUS, BART, and T5 for Text Summarization Across Diverse Datasets*, Future Internet 17(9):389, 2025 (CONFIRMED; tests news and dialogue datasets only, not scientific papers). [2] *Multi-Document Text Summarization Using Ensemble of Attention-Based Transformer Models*, DOI 10.5220/0014207300004932 (NOT FOUND — verify on SCITEPRESS or replace). [3] *Evaluating LLMs and Pre-trained Models for Text Summarization Across Diverse Datasets*, arXiv 2502.19339 (CONFIRMED). [4] *Summarization from Leaderboards to Practice: Choosing a Representation Backbone and Ensuring Robustness*, arXiv 2306.10555, GEM 2023 (CONFIRMED). [5] *An Analysis of Abstractive Text Summarization Using Pre-trained Models*, arXiv 2303.12796 (CONFIRMED).
- All references list only titles and links; add authors, venue, year. Suggested additions: BAGELS (base), LimitGen (arXiv 2507.02694), FutureGen (arXiv 2503.16561). None of the current references covers limitation/gap identification.

## Abstract (summary of official text)
Generates structured summaries, automatically identifies research gaps, extracts limitations, suggests future research directions, and performs comparative analysis of multiple papers on the same topic. Evaluates T5, BART and PEGASUS to determine the most effective approach. English-language papers. Expected outcome: an intelligent research-assistance system.

## Hierarchical Implementation Modules

| ID | Module | Sub-modules | Key tools / techniques | Math to present (Review II) | Deliverable / checkpoint | Timeline |
|---|---|---|---|---|---|---|
| M0 | Foundations: Summarisation & Limitation Mining | 0.1 Abstractive summarisation: T5, BART, PEGASUS · 0.2 Long-document models: LED, LongT5 · 0.3 Limitation and future-work generation (BAGELS, LimitGen, FutureGen) · 0.4 Defining a "research gap" operationally | Refs 1, 3–5; BAGELS | Seq2seq cross-entropy; attention complexity O(n²) vs sparse attention | Base-paper sheet and gap definition (Review I) | Week 1 |
| M1 | Protocol & Datasets | 1.1 arXiv/PubMed long-summarisation subset · 1.2 SciTLDR, Multi-XScience · 1.3 BAGELS, LimitGen splits · 1.4 Recent-paper test set (contamination control) · 1.5 Numeric targets | Hugging Face datasets | Split design; sample sizes | Protocol and data cards (Review I) | Weeks 1–3 |
| M2 | PDF Parsing & Related-Paper Retrieval | 2.1 GROBID sections and references · 2.2 papermage comparison · 2.3 Semantic Scholar citations and references | GROBID, papermage, semanticscholar | Section-split accuracy | Parsed papers with related-paper links (Review I) | Weeks 2–3 |
| M3 | Model Comparison | 3.1 T5, BART, PEGASUS fine-tuning (equal budgets) · 3.2 Section-wise summarise-then-combine · 3.3 LED and LongT5 long-input baselines · 3.4 Local LLM baseline | transformers, PEFT, Ollama | ROUGE, BERTScore; training time; parameter counts | Comparison table (Review II) | Weeks 3–6 |
| M4 | Structured Summary | 4.1 Section mapping (problem, method, data, results) · 4.2 Template filling with the best model · 4.3 TLDR line (SciTLDR) | GROBID + best model | Per-field ROUGE and factuality | Structured summaries (Review II) | Weeks 5–7 |
| M5 | Limitation Extraction & Generation | 5.1 Explicit extraction from limitation sections · 5.2 Generation with citation-aware RAG · 5.3 Evaluation on BAGELS (coverage F1) and LimitGen-Syn | BAGELS code, Semantic Scholar, local LLM | Coverage P/R/F1; LLM-judge κ with humans | Limitation module with benchmark results (Review III) | Weeks 6–8 |
| M6 | Future Work & Cross-Paper Gap Map | 6.1 Future-work extraction (regex + LLM filter) · 6.2 One-round feedback refinement (FutureGen) · 6.3 BERTopic clusters of limitations and future work · 6.4 Gap = cluster not addressed by later citing papers | BERTopic, Semantic Scholar, FutureGen ideas | Topic coherence; coverage of later work | Gap map for one topic (Review III) | Weeks 7–9 |
| M7 | Multi-Paper Comparison | 7.1 Column-wise retrieval (task, method, data, metric, result, limitation) · 7.2 Table generation with evidence links · 7.3 Multi-XScience evaluation; PaperQA2 comparison | FlagEmbedding, FAISS, PaperQA2 | Cell-level accuracy on a sample | Comparison tables (Final) | Weeks 8–10 |
| M8 | Evaluation | 8.1 ROUGE, BERTScore · 8.2 Factuality: AlignScore, SummaC · 8.3 Limitation coverage F1 · 8.4 Human study (3 raters, 30 papers, κ) | evaluate, bert_score, AlignScore, SummaC | Bootstrap CIs; Cohen's κ; paired tests | Full results (Final) | Weeks 6–11 |
| M9 | Web Application | 9.1 FastAPI with GROBID service · 9.2 React views with evidence links · 9.3 Streamlit prototype; Docker | FastAPI, React, Streamlit, Docker | Latency per paper | Running app (Final) | Weeks 7–11 |
| M10 | Manuscript & Release | 10.1 Corrected references · 10.2 Results vs base paper and ref [1] · 10.3 Limitations: contamination, label noise, field coverage · 10.4 Release code and splits | Overleaf, GitHub | Reporting of intervals | Submission-ready manuscript (Final) | Weeks 9–12 |

## Scope of THIS plan
Per the user: build **through M3** (M0 foundations, M1, M2, M3). M4–M10 are out of scope for the first build; earlier-drafted post-M3 ideas are kept in `tasks/POST_M3_BACKLOG.md` as a reference for M4–M9 only (not mandatory).
