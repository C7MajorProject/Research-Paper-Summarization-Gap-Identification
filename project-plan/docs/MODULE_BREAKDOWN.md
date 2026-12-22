# MODULE_BREAKDOWN.md  (REVISED 2026-12-18 — official M0–M3)

Source: `docs/OFFICIAL_MODULE_PLAN.md`. Build scope **M0 → M3**. Full specs in `tasks/`. `[MAND]` official · `[OPT]` optional · `[BRIDGE]` optional link to the existing gap engine (belongs to M5/M6).

## M0 — Foundations (Week 1) → `tasks/M0_EXECUTION_TASKS.md`
| ID | Title | Type |
|---|---|---|
| M0-001 | Base-paper sheet (BAGELS + companions) | MAND |
| M0-002 | Operational definition of "research gap" | MAND |
| M0-003 | Math notes (cross-entropy, O(n²) vs sparse, metrics) | MAND |
| M0-004 | Reference list correction | MAND |
| M0-005 | Base-paper decision note | MAND |

## M1 — Protocol & Datasets (Weeks 1–3) → `tasks/M1_EXECUTION_TASKS.md`
| ID | Title | Official sub-module |
|---|---|---|
| M1-001 | Re-audit and rerun existing M1 artifacts | all |
| M1-002 | Licence registry | 1.1–1.3 |
| M1-003 | Article-level licence verification | 1.4 |
| M1-004 | Full-text inspection + approval record | 1.4 |
| M1-005 | Seed corpus manifest | 1.4 |
| M1-006 | Dataset decision record | 1.1–1.3 |
| M1-007 | BAGELS/LimitGen loaders + splits (**MANDATORY**, official 1.3) | 1.3 |
| M1-008 | M1 closure report | — |
| M1-009 | Contamination-controlled recent-paper test set | 1.4 |
| M1-010 | Numeric targets and split design (pre-registered) | 1.5 |
| M1-011 | Data cards | deliverable |

## M2 — PDF Parsing & Related-Paper Retrieval (Weeks 2–3) → `tasks/M2_EXECUTION_TASKS.md`
| ID | Title | Type |
|---|---|---|
| M2-001 | Scaffold, config, schemas, CI | MAND |
| M2-002 | Legacy snapshot + characterisation tests | MAND (protects existing work) |
| M2-010 | PDF intake & validation | MAND |
| M2-011 | Parser test set + gold annotations | MAND |
| M2-020 | Heading normaliser | MAND |
| M2-021 | PyMuPDF structured parser (baseline/fallback) | MAND |
| M2-022 | GROBID service + client | MAND (2.1) |
| M2-023 | TEI → ParsedPaper | MAND (2.1) |
| M2-024 | Parser router + fallback | MAND |
| M2-030 | Parser evaluation incl. **section-split accuracy** | MAND |
| M2-031 | **papermage** adapter + comparison | **MAND (2.2)** |
| M2-040 | Semantic Scholar client | MAND (2.3) |
| M2-041/042 | Normaliser / dedup | MAND |
| M2-043 | OA PDF fetcher with licence guard | MAND |
| M2-044 | Retrieval evaluation | MAND |
| M2-045 | S2 **citations and references** | **MAND (2.3)** |
| M2-046 | **Related-paper links** for parsed papers | **MAND (deliverable)** |
| M2-047 | Chunk store + embedding service/cache (future-module readiness) | MAND |
| M2-050 | Storage | MAND |
| M2-060/061 | Gap-engine adapter + legacy shape | BRIDGE (OPT) |
| M2-062 | Batch pipeline (parse + links) | MAND |
| M2-063 | API endpoints (parse, search, links) | MAND (convenience) |
| M2-070 | M2 integration + evidence report | MAND |
| M2-080/081 | OpenAlex; BM25/dense/RRF/rerank | OPT |

## M3 — Model Comparison (Weeks 3–6) → `tasks/M3_EXECUTION_TASKS.md`
| ID | Title | Official |
|---|---|---|
| M3-101 | Experiment infra + compute plan (Colab/Kaggle) | — |
| M3-102 | Data loading/preprocessing | 3.1 |
| M3-103 | Pretrained + extractive baselines | 3.1 |
| M3-104 | **Equal-budget protocol (pre-registered)** | 3.1 |
| M3-105 / 106 / 107 | Fine-tune BART / T5 / PEGASUS | 3.1 |
| M3-108 | Section-wise summarise-then-combine | 3.2 |
| M3-109 | LED + LongT5 baselines | 3.3 |
| M3-110 | Local LLM baseline (Ollama) | 3.4 |
| M3-111 | Evaluation harness (ROUGE, BERTScore, time, params) | metrics |
| M3-112 | Recent-paper evaluation | uses M1 1.4 |
| M3-113 | Comparison table + report + best-model choice | **deliverable** |
| M3-114 | Model integration + PDF→summary CLI/API | application through M3 |
| M3-115 | Reproducibility package | — |

## Integration / final → `tasks/INTEGRATION_TASKS.md`, `tasks/FINAL_VALIDATION_TASKS.md`
INT-000 re-audit (first), INT-001…030, FIN-001…007 (scope-limited to M0–M3; the FIN items that reference summarisation/gap synthesis/UI mean `M3-113/114` only — see the scope note in that file).

## Out of scope now
M4–M10 and `tasks/POST_M3_BACKLOG.md` (`BL-xxx`).

## Module dependencies
M0 (what BAGELS did, math) → M1 (protocol/targets, datasets, recent set) → M3 training. M2 (parser) → M3-108/112/114. M1-009/010 gate M3-102/104/112.


## Future-module alignment (2026-12-18)
See `docs/FUTURE_MODULE_ALIGNMENT.md` (readiness matrix, what M1–M3 must preserve, what is deferred) and `docs/MODULE_COMPLETION_CRITERIA.md`. Added tasks: **M2-047** (chunks/embeddings), **INT-040…046** (compatibility checks), **FIN-008** (handover pack).
