# M3 Readiness & Test Report (Model comparison — official M3)

**Validation date:** 2026-12-20 (UTC)  
**Repository:** branch `agent/m0-m3`, HEAD `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`  
**Evidence:** `results/VALIDATION/phase3/m3_readiness.json`, `m3_readiness_console.txt`, `bert_score_install.txt`

> **Headline:** M3 is **NOT IMPLEMENTED** (0/26 expected M3 paths exist). No training, fine-tuning,
> evaluation, comparison, Ollama baseline, or section-wise summarisation was or could be executed.
> **No M3 results are claimed or fabricated.** Every model-comparison cell is `NOT IMPLEMENTED` /
> `PENDING-GPU-RUN` (only after code/data/protocol exist).

## 1. Prerequisites verified live

| Prerequisite | Observed state | Verdict |
|---|---|---|
| Frozen M1 protocol | `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`; tag `protocol-m1-v1` present | OK as M1 freeze only |
| M3 protocol (`protocol-v1`, `config/m3/protocol.yaml`) | **absent**; tag list = `["protocol-m1-v1"]` only | **BLOCKED** |
| Human approvals (`approval` field / `numeric_targets.approval_status` / `compute_budget.status`) | `approval: null`; Q-09 `PENDING-EXTERNAL`; Q-10 `PROPOSED_PENDING_EXTERNAL`; hypotheses `PROPOSED_PENDING_APPROVAL` | **PENDING-EXTERNAL** |
| Unresolved questions | Q-06b fine-tune mode/checkpoints; Q-07 Ollama model tag/cutoff (contamination gate `PARTIAL`, `m3_112_full_claim_permitted=false`); Q-09; Q-10 | **PENDING-EXTERNAL** |
| Dataset licences | `arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels`: `use=none`, licence `UNKNOWN`; `limitgen`: `use=gap-eval`, `CC-BY-4.0`; `recent_test` (50 rows) per-paper licences OK; `own_corpus` 26 per-paper OK | **BLOCKED for fine-tuning datasets** |
| Pilot CI | `pilot_run_exists=false`, `empirical_half_width=null`; no pilot run | **PENDING** |
| M3 implementation paths | **0 present / 26 absent** (see §2) | **NOT IMPLEMENTED** |
| GPU | no `nvidia-smi`; `torch 2.5.1+cpu`, `torch.cuda.is_available()=False` | **CPU-only**; GPU runs `PENDING-GPU-RUN` |
| Python stack | transformers 4.46.3, peft 0.13.2, accelerate 1.0.1, datasets 3.0.1, sentencepiece 0.2.0, rouge-score 0.1.2, nltk 3.10.4, huggingface-hub 0.36.2 | present |
| `bert-score` | not installed at baseline; `bert-score==0.3.13` installed during Phase 3 (`phase3/bert_score_install.txt`); `import bert_score` + `score` callable verified (30.26 s first import); no BERTScore model weights downloaded and no evaluation run | installed/import OK; no evaluation run |
| Ollama runtime | 0.40.22; CLI/API show `qwen3:8b`, `qwen2.5-coder:7b` (HTTP 200 `/api/tags`) | runtime ready; no M3 client/prompt/config; Q-07 unresolved |
| Inputs | `m1/data/recent_test_set.csv` 50 rows SHA-256 `f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5`; `m1/data/corpus_manifest.csv` 26 rows; 26 corpus PDFs; 63 recent PDFs; LimitGen cache present | inputs exist only |

## 2. M3 implementation audit (M3-101 … M3-115)

All expected paths are absent (`phase3/m3_readiness.json` `m3_expected_paths`):
`train/`, `notebooks/colab_finetune.ipynb`, `config/m3/{base,protocol,bart,t5,pegasus,led,longt5,llm}.yaml`,
`config/summarizers.yaml`, `Makefile`, `docs/M3_COMPUTE_PLAN.md`, `docs/M3_REPRODUCE.md`,
`requirements-train.txt`, `scripts/{prepare_m3_data.py,run_m3_all.sh,run_baselines.py,run_llm_baseline.py,make_comparison_table.py}`,
`src/csmc07/data/summ_datasets.py`, `src/csmc07/summarization/`, `src/csmc07/llm/client.py`,
`src/csmc07/evaluation/`, `src/csmc07/train/`, `prompts/`.

| Task | Requirement | Status | Blocker |
|---|---|---|---|
| M3-101 | experiment infrastructure, compute plan, smoke mode | **PLANNED / BLOCKED** | paths absent; no GPU; Q-10 |
| M3-102 | data loading/preprocessing | **PLANNED / BLOCKED** | `summ_datasets.py` absent; fine-tuning datasets licence `UNKNOWN`/`use=none` |
| M3-103 | non-fine-tuned + extractive baselines | **PLANNED** | `scripts/run_baselines.py`, `evaluation/baselines.py` absent |
| M3-104 | equal-budget pre-registered protocol | **PLANNED / BLOCKED** | `config/m3/protocol.yaml` + tag `protocol-v1` absent; Q-06b, Q-09, Q-10 |
| M3-105 | fine-tune BART | **PLANNED / BLOCKED / PENDING-GPU-RUN** | code/config absent, no GPU, protocol not frozen, no licensed train data |
| M3-106 | fine-tune T5 | **PLANNED / BLOCKED / PENDING-GPU-RUN** | same |
| M3-107 | fine-tune PEGASUS | **PLANNED / BLOCKED / PENDING-GPU-RUN** | same |
| M3-108 | section-wise summarise-then-combine | **PLANNED / BLOCKED** | `summarization/sectionwise.py` absent; M2 chunking (M2-047) absent; needs fine-tuned model |
| M3-109 | LED + LongT5 long-input baselines | **PLANNED / BLOCKED / PENDING-GPU-RUN** | configs/adapters absent; no GPU |
| M3-110 | local LLM baseline via Ollama | **PLANNED / BLOCKED** | client/prompt/config absent; Q-07 tag/cutoff unresolved (runtime + 2 models present only) |
| M3-111 | evaluation harness (ROUGE, BERTScore, time, params) | **PLANNED / BLOCKED** | `evaluation/summ_metrics.py` absent; `rouge-score` present; `bert-score` installed but no harness/model weights run |
| M3-112 | recent-paper contamination-controlled evaluation | **PLANNED / BLOCKED** | contamination gate `PARTIAL`; M2 extraction pipeline incomplete; M3 models absent; Q-07 |
| M3-113 | comparison table, analysis, model selection | **PLANNED** | no runs/results; report absent |
| M3-114 | integrate models into app CLI/registry | **PLANNED** | `summary`/registry/CLI/API absent |
| M3-115 | reproducibility package | **PLANNED** | `docs/M3_REPRODUCE.md`, `scripts/run_m3_all.sh`, `requirements-train.txt` absent |

Official requirements 3.1 (equal-budget T5/BART/PEGASUS), 3.2 (section-wise), 3.3 (LED/LongT5), 3.4 (Ollama LLM),
metrics (ROUGE/BERTScore/training time/parameter counts), deliverable (comparison table / Review II), and
integration with M1/M2 are all **PLANNED / NOT VALIDATED**. No `MODEL COMPARISON` result exists: there is
nothing to put in the comparison table except explicit `NOT IMPLEMENTED / PENDING-GPU-RUN` cells.

## 3. Model / evaluation settings required for any future M3 run (none executed)

For every future cell, the frozen protocol requires recording: model & checkpoint, config hash, dataset & split,
seed (master 42; training seeds 42/43/44), optimizer steps / effective batch size, inference settings, GPU/CPU
usage, training/inference wall time, peak memory, per-paper and aggregate metrics, and failure cases. **None of
these can be produced now because no M3 code, frozen M3 protocol, licensed training data, or GPU exists.**

## 4. Planned PENDING-GPU-RUN commands (NOT executable yet)

The M3 task spec names these entry points; **all are absent** in the repo, so commands fail with
`No module named ...` / file not found and were not executed:

- `python -m csmc07.train.runner --config config/m3/<bart|t5|pegasus|led|longt5>.yaml` — `csmc07.train` absent.
- `python scripts/prepare_m3_data.py --dataset <dataset>` — script absent; datasets unlicensed.
- `python scripts/run_baselines.py` — script absent.
- `python scripts/run_llm_baseline.py --config config/m3/llm.yaml` — script/config/prompt absent.
- `python scripts/make_comparison_table.py` — script absent.

GPU requirement: NVIDIA T4 16 GB (Colab/Kaggle) per protocol; current laptop has no GPU. Do not run training on CPU
to emulate GPU results.

## 5. Fixed-format report

**DONE:** Phase 3 prerequisite/readiness audit; verified frozen targets hash/tag, absence of `protocol-v1`, pending approvals, dataset licence flags, 0/26 M3 paths, CPU-only environment, Ollama runtime/models, input manifests; installed `bert-score==0.3.13` (no evaluation run).  
**EVIDENCE:** `results/VALIDATION/phase3/m3_readiness.json`, `m3_readiness_console.txt`, `bert_score_install.txt`.  
**TESTS EXECUTED:** read-only readiness audit; package version/import checks; Ollama `/api/tags` probe; no M3 training/inference/evaluation could be executed.  
**TESTS PASSED:** readiness audit completed (verified expected blocked state); Ollama HTTP 200 with 2 models; manifest inputs present.  
**TESTS FAILED:** none executed; M3 cannot run.  
**TESTS NOT RUN:** ALL M3 tests (M3-101…M3-115), fine-tuning T5/BART/PEGASUS/LED/LongT5, section-wise summarisation, Ollama baseline generation, ROUGE/BERTScore evaluation, recent-test evaluation, comparison table, reproducibility scripts — **NOT IMPLEMENTED / BLOCKED**.  
**MATURITY:** every M3 task/requirement `PLANNED` or `PLANNED/BLOCKED`; GPU cells `PENDING-GPU-RUN` (no code); **no `TESTED`, `VALIDATED`, or `ACCEPTED` M3 item**.  
**BLOCKED:** no M3 code/configs/notebooks; no `config/m3/protocol.yaml` or tag `protocol-v1`; Q-06b/Q-07/Q-09/Q-10 pending; five fine-tuning datasets `UNKNOWN` licence (`use=none`); no GPU; contamination gate `PARTIAL`; no pilot CI.  
**NEXT:** implementation of M3-101…M3-115 and human resolutions (protocol, licences, Q-06b/Q-07/Q-09/Q-10) before any run; then run CPU smoke tests and `PENDING-GPU-RUN` on Colab/Kaggle with seeds 42/43/44 and record all metrics.  
**QUESTIONS:** (a) approve or revise `config/m3/protocol.yaml` + `protocol-v1` and Q-06b mode/checkpoints; (b) approve Q-07 Ollama tag/cutoff or accept partial contamination gate; (c) approve Q-09 numeric targets and Q-10 GPU budget; (d) clear dataset licences or restrict M3 to licensed `limitgen` gap-eval and per-paper cleared recent/own corpus.
