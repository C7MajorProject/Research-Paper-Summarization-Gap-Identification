# Model Comparison Report — M3 (official requirement 3.1–3.4)

**Status: NOT AVAILABLE — NO M3 RUN EXECUTED**

**Captured:** 2026-12-20 (UTC)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`

> This report is intentionally empty of results. M3 is **not implemented** (0/26 expected paths exist),
> the M3 protocol is **not frozen** (`config/m3/protocol.yaml` and tag `protocol-v1` absent), human
> approvals are **pending** (Q-06b, Q-07, Q-09, Q-10), five fine-tuning dataset licences are **UNKNOWN**,
> and there is **no GPU**. No training, inference, ROUGE/BERTScore evaluation, or model selection was run.
> **No numbers are invented or estimated.**

## 1. Required comparison matrix (all cells `NOT IMPLEMENTED`)

The official requirement is an equal-budget comparison of T5 / BART / PEGASUS, plus LED/LongT5 long-input
baselines, section-wise summarisation, and a local LLM (Ollama) baseline, evaluated with ROUGE and BERTScore
and reported with training time and parameter counts.

| Model / method | Task | Equal-budget config | Checkpoint | Status | Blocker |
|---|---|---|---|---|---|
| T5 | M3-106 | absent | — | **NOT IMPLEMENTED** | B-07, B-08, B-09, B-10 |
| BART | M3-105 | absent | — | **NOT IMPLEMENTED** | B-07, B-08, B-09, B-10 |
| PEGASUS | M3-107 | absent | — | **NOT IMPLEMENTED** | B-07, B-08, B-09, B-10 |
| Section-wise summarise-then-combine | M3-108 | absent | — | **NOT IMPLEMENTED** | B-04 (M2 chunking), B-10 |
| LED (long-input) | M3-109 | absent | — | **NOT IMPLEMENTED** | B-07, B-09, B-10 |
| LongT5 (long-input) | M3-109 | absent | — | **NOT IMPLEMENTED** | B-07, B-09, B-10 |
| Ollama local LLM | M3-110 | absent | `qwen3:8b`, `qwen2.5-coder:7b` present but no client/prompt/config | **NOT IMPLEMENTED** | B-07 (Q-07), B-11 |
| Non-fine-tuned / extractive baselines | M3-103 | absent | — | **NOT IMPLEMENTED** | B-10 |

## 2. Metrics that would be required (none produced)

For each cell the frozen protocol requires, at minimum:

- ROUGE-1 / ROUGE-2 / ROUGE-L (and ROUGE-Lsum where applicable) — `rouge-score 0.1.2` installed, **not run**.
- BERTScore (precision / recall / F1) — `bert-score 0.3.13` installed and importable, **no model weights downloaded, not run**.
- Training/inference wall time and peak memory.
- Parameter counts and checkpoint identity.
- Seed (master 42; training seeds 42/43/44), dataset & split, config hash.
- Per-paper and aggregate results, plus failure cases.

**None of the above exist**, so the comparison table has no numeric cells.

## 3. Why no "PENDING-GPU-RUN" result is shown either

`PENDING-GPU-RUN` is only meaningful once the code, frozen protocol, and licensed data exist. Right now the
blockers are upstream of GPU: M3 code (B-10), protocol/approvals (B-07), data licences (B-08). Therefore the
correct status is **NOT IMPLEMENTED**, not `PENDING-GPU-RUN`.

## 4. Fixed-format block

**DONE:** Confirmed M3 is unimplemented and not runnable; enumerated every required comparison cell as `NOT IMPLEMENTED` with its blocker; confirmed metric libraries are installed but unused.  
**EVIDENCE:** `results/VALIDATION/phase3/m3_readiness.json`, `m3_readiness_console.txt`, `bert_score_install.txt`, `results/VALIDATION/reports/BLOCKER_REGISTER.md` (B-07…B-12).  
**TESTS EXECUTED:** none (no M3 code/data/protocol/GPU).  
**TESTS PASSED:** none.  
**TESTS FAILED:** none executed.  
**TESTS NOT RUN:** all M3 model comparisons, ROUGE/BERTScore evaluation, section-wise, LED/LongT5, Ollama baseline, model selection.  
**MATURITY:** every M3 comparison item `PLANNED / NOT IMPLEMENTED`.  
**BLOCKED:** B-07, B-08, B-09, B-10, B-11, B-12.  
**NEXT:** implement M3-101…M3-115 and obtain human approvals + licensed data + GPU budget, then run equal-budget comparison with seeds 42/43/44.  
**QUESTIONS:** see `M3_READINESS_REPORT.md` §5.
