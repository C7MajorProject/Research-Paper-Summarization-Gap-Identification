# OFFICIAL_REQUIREMENTS.md  (REVISED 2026-12-18 — now based on the official module plan)

Source of truth: `docs/OFFICIAL_MODULE_PLAN.md`. Source tags: **[OFF]** official plan/abstract · **[H]** handover note (team's interpretation) · **[REC]** planner recommendation.
**Build scope: M0, M1, M2, M3.** (M4–M10 are later; do not build.)

## 1. Project-level [OFF]
Structured summaries · gap identification · limitation extraction · future-work suggestions · multi-paper comparison · evaluate T5, BART, PEGASUS to find the most effective. English papers. (Only the summariser evaluation and the data/parsing foundations fall inside M0–M3; the rest is M4–M7.)

## 2. M0 — Foundations (Week 1) [OFF]
| Req | Text | Deliverable |
|---|---|---|
| 0.1 | Abstractive summarisation: T5, BART, PEGASUS (study) | Base-paper sheet (Review I) |
| 0.2 | Long-document models: LED, LongT5 (study) | same |
| 0.3 | Limitation/future-work generation: BAGELS, LimitGen, FutureGen (study) | same |
| 0.4 | Define "research gap" operationally | Gap definition (Review I) |
Math to present: seq2seq cross-entropy; attention O(n²) vs sparse attention.
Also in the form: choose/confirm a 2023+ **base paper** (suggested BAGELS), fix references (authors/venue/year; replace/verify ref [2]; add BAGELS, LimitGen, FutureGen).

## 3. M1 — Protocol & Datasets (Weeks 1–3) [OFF]
1.1 arXiv/PubMed long-summarisation subset · 1.2 SciTLDR, Multi-XScience · 1.3 BAGELS and LimitGen splits · 1.4 Recent-paper test set with **contamination control** · 1.5 **Numeric targets**. Deliverable: protocol + data cards. Math: split design, sample sizes.
Team status [H]: investigation artifacts largely exist; closure items open (shortlist approval, licence verification).
**INT-000 verified reality (2026-12-18):** reports/scripts exist for M1.1–M1.4 (see `docs/EXISTING_IMPLEMENTATION_AUDIT.md` §A); licence registry has only 2 rows; BAGELS/LimitGen licensing PENDING; M1.4 shortlist all NOT_APPROVED; M1.5 numeric-target draft exists only on open PR #1 (`gnana/m1-m5-update`), not on `main`. Real work (frozen splits, registry, recent set, protocol, data cards) is performed by M1-001…011 now.

## 4. M2 — PDF Parsing & Related-Paper Retrieval (Weeks 2–3) [OFF]
2.1 GROBID sections and references · 2.2 **papermage comparison (MANDATORY — answers old Q-01)** · 2.3 Semantic Scholar **citations and references** (the `semanticscholar` library is the named tool). Metric: **section-split accuracy**. Deliverable: parsed papers **with related-paper links**.
Not in the official M2 (demoted to optional bridge): feeding the existing gap engine (belongs to M5/M6).

## 5. M3 — Model Comparison (Weeks 3–6) [OFF]
3.1 **Fine-tune** T5, BART, PEGASUS at **equal budgets** · 3.2 Section-wise summarise-then-combine · 3.3 LED and LongT5 long-input baselines · 3.4 Local LLM baseline (Ollama).
Tools: transformers, PEFT, Ollama. Metrics: ROUGE, BERTScore, **training time, parameter counts**. Deliverable: **comparison table** (Review II).
Consequence: fine-tuning IS required (old Q-06 resolved: yes); needs GPU → Colab/Kaggle (laptop has no GPU).

## 6. "Application goal until M3"
Through M3 there is **no web app** (that is M9). The deliverable through M3 is: a reproducible data/protocol package (M1), a parsing + related-paper library with evaluation (M2), a fully evaluated model-comparison table plus a working CLI/API-level summarisation pipeline (PDF → parse → section-wise summary using the best model) (M3). A small FastAPI layer is included as a convenience, not as an official requirement.

## 7. Open questions (remaining)
| ID | Question | Impact |
|---|---|---|
| Q-03 | Latest repo branch/commit (is the ZIP stale)? | INT-000 — verified 2026-12-18: `main` = `1393098`; older local copy was `4d18a52`. Still open: whether open PR #1 (`gnana/m1-m5-update`) is to be merged by the team; agent works on `agent/m0-m3` from `main`. |
| Q-05 | Final base paper (BAGELS?) confirmed by guide? | M0 |
| Q-06b | Fine-tune mode: LoRA/PEFT for all models (recommended) or full fine-tuning for base-size? Which exact checkpoints (PEGASUS has no "base" in the original release)? | M3-104 (needs guide OK) |
| Q-07 | Local LLM choice allowed on 16 GB RAM (e.g., 3B–8B quantised)? Any specific model required? | M3-110 |
| Q-08 | Review I / II dates? (Week-based timeline only) | schedule |
| Q-09 | Numeric targets (1.5): who sets them — team proposes, guide approves? | M1-010 |
| Q-10 | Is there a GPU/Colab Pro budget for M3? | M3 feasibility |
Resolved: Q-01 (papermage mandatory), Q-02 (M3 = model comparison), Q-04/frontend (M9, out of scope).

## 8. Rule
Anything not in the official plan is [REC] or optional and must be labelled so.
