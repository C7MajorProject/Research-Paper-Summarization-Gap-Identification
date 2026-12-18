# RISKS_AND_ASSUMPTIONS.md

## Assumptions
| ID | Assumption | If false |
|---|---|---|
| A-01 | Handover accurately describes the repo | INT-000 re-audit; amend audit doc |
| A-02 | M3 ≈ summarisation eval + extraction + comparison + gap synthesis + UI | BL-000; rewrite M3 tasks |
| A-03 | PaperMage not mandatory | Promote M2-031 |
| A-04 | Docker is available on the dev machine (GROBID) | Use GROBID public demo only for dev tests (not for confidential PDFs) or run PyMuPDF only and document; escalate |
| A-05 | CPU-only 16 GB laptop; GPU via free Colab/Kaggle only | Scale experiments accordingly |
| A-06 | English CS/ML papers are the main domain | Non-English out of scope |
| A-07 | Semantic Scholar API usable (key optional) | Switch provider via interface (OpenAlex) |
| A-08 | Frontend member exists and may own UI | Q-04; reduce BL-030 to API + minimal UI |
| A-09 | Deadline pressure exists (dates unknown, Q-08) | Priority tiers below |

## Priority tiers (if time is short)
- **Tier 1 (must):** M2 parse (GROBID+fallback) + parser eval; S2 retrieval+dedup; integration with gap engine; T5/BART/PEGASUS comparison on a small, honest scale; legacy-compatible output.
- **Tier 2:** gap-engine hardening + labelled eval; cross-paper comparison/synthesis; frontend.
- **Tier 3 (OPT):** PaperMage, OpenAlex, BM25/dense/RRF/rerank, Celery/Postgres, PDF/DOCX export, fine-tuning, NLI factuality.

## Risks
| ID | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R1 | GROBID Docker too heavy/unavailable | M | H | Use lightweight CRF image; fallback parser mandatory; document |
| R2 | S2 rate-limit 429 | H | M | Key, cache, backoff, small query counts, recorded fixtures for tests |
| R3 | `openAccessPdf` mostly null → few PDFs | H | M | Use arXiv IDs to build arxiv.org/pdf URLs (licence-checked); allow uploads |
| R4 | Licence violations (PDF redistribution, dataset use) | M | H | Licence guard (M2-043), registry (M1-002), no PDFs committed unless permitted |
| R5 | Gap-engine low quality on real papers | H | H | Labelled eval, thresholds, state limitations honestly; cross-paper support count as quality signal |
| R6 | Abstractive summaries hallucinate | H | M | Human eval, factuality checks, show source evidence next to summary |
| R7 | Long input vs model limits | H | M | Chunk+hier, compare to truncation |
| R8 | CPU latency for large models | H | M | Subsample test sets, batch, Colab for heavy runs, cache outputs |
| R9 | Dependency conflicts (torch/spacy/transformers) | M | M | Pin lock file; Docker; separate venv for evals |
| R10 | Annotator time shortage | M | M | Start BL-011 early; smaller ≥ 200 sentences; document |
| R11 | Scope creep into hybrid retrieval etc. | M | M | Tier policy; OPT tasks gated |
| R12 | Interface drift between members | M | H | Frozen schemas, contract tests, CP checkpoints |
| R13 | ZIP stale vs team branch | M | H | Q-03 before work |
| R14 | Misleading "confidence" claims | M | M | Rename to `similarity_score` |
| R15 | Evaluation leakage (abstract in input; anchors tuned on test) | M | H | Remove abstract from model input in dataset runs; dev/test split discipline |

## Unresolved questions
See OFFICIAL_REQUIREMENTS §5 (Q-01…Q-08).


---
## Update 2026-12-18 (official plan received)
- A-02 resolved: M3 = model comparison. A-03 resolved: **papermage is mandatory**. Q-06 resolved: fine-tuning required.
- New risks: **R16** no GPU on laptop → M3 training depends on Colab/Kaggle quotas (mitigation: LoRA, subsets fixed in M1-010, resumable runs, prioritise arXiv/PubMed subset first, report unrun cells honestly). **R17** equal-budget fairness disputes (different tokenizers/max lengths/PEFT modules) → pre-register protocol (M3-104), log deviations. **R18** PEGASUS-large is heavy (≈568M params) → LoRA, gradient checkpointing, shorter source; document. **R19** papermage install/model download problems → 1-day time-box, document failures. **R20** local LLM on 16 GB CPU is slow → shared subsample, Q4 quantised 3–8B model. **R21** contamination for recent test set cannot be proven → state limits. **R22** official ref [2] not found → M0-004. **R23** existing prototype (gap engine) belongs to M5/M6, risk of scope drift → bridge tasks optional.
- Tiers revised: **Tier 1** = M2 (parsers incl. papermage, S2 links) + M3 core (3 fine-tuned models on one dataset + equal-budget protocol + comparison table). **Tier 2** = other datasets, section-wise, LED/LongT5, LLM baseline, recent set. **Tier 3** = bridges, multi-seed, full-FT arm, OpenAlex, hybrid retrieval.

- **R24** (2026-12-18) M4–M9 specs are one table line each → alignment is partly *(inferred)*; mitigation: INT-046 forward trace, ask guide for fuller M4–M9 text. **R25** over-engineering for the future → rule: build only the fields/artefacts listed in FUTURE_MODULE_ALIGNMENT §5 and nothing else. **R26** GPU artefacts (adapters) lost between Colab sessions → registry + hashes + save to Drive/HF Hub (private), checkpoint list in INT-044.
