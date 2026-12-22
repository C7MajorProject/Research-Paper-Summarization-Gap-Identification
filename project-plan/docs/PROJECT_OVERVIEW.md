# PROJECT_OVERVIEW.md

## Title
Research Paper Summarization and Gap Identification Using Transformers (CSM-C07, VVIT Dept. of CSM; guide Dr. P. Sri Hari; registered 31 Jul 2026).

## Team
Pulagam Gnana Prasuna (M1 dataset research artifacts under `Gnana Prasuna/`), Devireddy Venkata Pavan Sathwik (backend; `Pavan/gap_engine.py`), Tinnaluri Pavan Sai, Shaik Shazia (frontend member exists per `Connections with members.txt`; identity not stated in handover).

## Problem
Literature review is slow. Single-paper summarisers do not compare papers or surface evidence-backed gaps.

## Goal
A pipeline: **PDF → structured parse → summary + extraction → multi-paper comparison → evidence-grounded potential gaps**, with T5/BART/PEGASUS evaluated for summarisation.

## One-paragraph architecture
Through M3 the system is a Python library + CLI (FastAPI optional): ingestion, parsing (GROBID, papermage, PyMuPDF fallback), Semantic Scholar retrieval with citations/references, and a fine-tuned-model comparison pipeline. (The text below also describes the later full system, M4–M9.) Parsing uses GROBID (TEI-XML) with a PyMuPDF fallback. Related papers are retrieved from Semantic Scholar through a provider interface, normalised and deduplicated. Parsed papers feed the existing SBERT-based gap engine (wrapped, not rewritten), a summarisation module with T5/BART/PEGASUS adapters, and a multi-paper comparison/gap-synthesis layer. A thin frontend presents results with evidence links. SQLite (default) / PostgreSQL (optional) stores records.

## Module map

| Module | Theme | Status (per handover) |
|---|---|---|
| M1 | Datasets, licences, paper collection | Substantially done; closure items open |
| M2 | PDF parsing + related-paper retrieval | Not implemented beyond PyMuPDF baseline |
| M3 (official) | Model comparison: fine-tune T5/BART/PEGASUS at equal budgets, section-wise summarise-then-combine, LED/LongT5, local LLM; ROUGE/BERTScore/time/params | Not implemented |
| M0 (official) | Base-paper sheet, gap definition, math | Not started per handover |
| M4–M10 | Structured summary … web app … manuscript | Out of current build scope |

## Success definition
A user supplies a topic and/or PDFs; the system returns, per paper, a structured summary and extracted elements, and across papers a comparison table and a ranked list of *potential* research gaps each citing source evidence; plus a reproducible evaluation report for T5/BART/PEGASUS and for gap-engine quality.

## Non-goals (unless the guide says otherwise)
Training a new foundation model; full-scale web crawling; production-grade multi-tenant deployment; advanced hybrid retrieval (BM25+dense+RRF+reranker) — OPTIONAL enhancements only.
