# M3_EXECUTION_TASKS.md — Model Comparison (OFFICIAL M3, Weeks 3–6)

Official scope (docs/OFFICIAL_MODULE_PLAN.md): **3.1** fine-tune T5, BART, PEGASUS at **equal budgets** · **3.2** section-wise summarise-then-combine · **3.3** LED and LongT5 long-input baselines · **3.4** local LLM baseline (Ollama). Tools: transformers, PEFT, Ollama. Metrics: ROUGE, BERTScore, **training time, parameter counts**. Deliverable: **comparison table** (Review II).

Compute reality: dev laptop = 16 GB RAM, **no GPU**. All training/fine-tuning runs on **Colab/Kaggle GPU** (free T4 16 GB, session limits ~9–12 h; Kaggle ~30 h/week GPU ⚠verify current quotas). Scripts must be resumable, checkpoint to Google Drive/Kaggle output/HF Hub (private), and runnable CPU-only in a tiny "smoke" mode so the agent can test on the laptop. The agent cannot run GPU training itself unless a GPU runtime is available: in that case it prepares scripts + notebooks + smoke tests and marks runs `PENDING-GPU-RUN` (human launches). **Never write a result that was not produced by a run.**

Common DoD: code in `src/csmc07/...`, configs in `config/m3/*.yaml`, tests pass, outputs in `results/<ID>/` (metrics JSON/CSV, logs, `env.json`, commit hash), `STATUS.md` updated.

Dependencies on other modules: M1 (datasets, splits, contamination test set, numeric targets), M2 (ParsedPaper sections for 3.2 and the recent-paper test).

---
## M3-101 — Experiment infrastructure and compute plan
- **Create:** `src/csmc07/train/{config.py,runner.py,logging.py}`, `notebooks/colab_finetune.ipynb` (thin: pip install, mount Drive, call `python -m csmc07.train.runner --config ...`), `config/m3/base.yaml`, `docs/M3_COMPUTE_PLAN.md`, `Makefile` target `m3-smoke`.
- **Steps:** HF `Seq2SeqTrainer` (or custom loop) with: seed 42 (python/numpy/torch, `set_seed`, dataloader generator), deterministic flags where possible, fp16/bf16 per hardware, gradient accumulation to a fixed **effective batch size**, checkpoint every N steps + resume, `GenerationConfig` stored per run; logging: per-step loss CSV, wall-clock timer around training only (exclude eval), GPU name, peak GPU memory (`torch.cuda.max_memory_allocated`), parameter counts (total, trainable) via helper `count_params(model)`; `env.json` (package versions, git hash). Smoke mode: tiny model (`sshleifer/tiny-bart`-style or `t5-small`) on 32 examples on CPU in < 2 min.
- **Errors:** OOM → documented fallback ladder (reduce batch, enable gradient checkpointing, 8-bit optimizer, shorter source length) recorded in the run log; runs never silently change protocol (changes are logged and mark the run `PROTOCOL-DEVIATION`).
- **Tests:** smoke test; param-count test on tiny model; resume test (stop at step 5, resume to 10, loss curve continuous).
- **Accept:** `make m3-smoke` passes on the laptop; Colab notebook runs the same smoke config.
- **Depends:** M2-001 (scaffold).

## M3-102 — Data loading and preprocessing for fine-tuning
- **Inputs:** M1 outputs (`m1/reports/DATASET_DECISIONS.md`, split manifests, numeric targets from M1-010).
- **Create:** `src/csmc07/data/summ_datasets.py`, `scripts/prepare_m3_data.py` → `data/m3/{dataset}/{train,val,test}.jsonl` (`id, source, target, meta`), `results/M3-102/data_stats.json`.
- **Datasets (official M1 1.1–1.2):** arXiv/PubMed long-summarisation subsets (source = body, target = abstract), SciTLDR (source = abstract[+intro/conclusion], target = TLDR), Multi-XScience (multi-doc; source = abstract + cited abstracts, target = related-work paragraph). ⚠ confirm HF dataset ids/versions and licence status (M1-002) before loading.
- **Steps:** subsample by seed to sizes fixed in M1-010 (proposal if undefined: train 5,000 / val 500 / test 500 per dataset; SciTLDR full splits); **remove the abstract from the source** when it is the target (assert via 8-gram overlap check); strip section-less boilerplate; record token-length distributions per tokenizer (BART/T5/PEGASUS/LED/LongT5) and % truncated at each max length.
- **Tests:** leakage test; determinism (same seed → same ids); schema; stats script.
- **Accept:** data files + stats for every dataset used; leakage check passes; sizes match M1-010.
- **Depends:** M1-006, M1-010, M3-101.

## M3-103 — Non-fine-tuned and extractive baselines
- **Create:** `evaluation/baselines.py`, `scripts/run_baselines.py`.
- **Runs:** Lead-k / first-N-tokens, random-k sentences (seed), and the **pretrained (not fine-tuned) checkpoints** of each model with identical generation params (reference for "what fine-tuning buys").
- **Accept:** metrics for all baselines on the val/test sets via M3-111; outputs cached.
- **Depends:** M3-102, M3-111 (metrics code can be built first).

## M3-104 — Equal-budget fine-tuning protocol (PRE-REGISTERED)
- **Obj:** Define "equal budgets" before any training; freeze in `docs/M3_PROTOCOL.md` and `config/m3/protocol.yaml`.
- **Proposed protocol [REC — needs guide OK, Q-06b]:**
  - **Same data:** identical train subset and order seed; same val/test.
  - **Same optimisation budget:** identical number of optimizer updates (e.g., 2,000 steps; value fixed by M1-010/compute), identical effective batch size (e.g., 16), same LR schedule type (linear warm-up 5% then linear decay), same weight decay, same precision, same seed list (3 seeds if compute allows, else 1 and say so).
  - **Same input/output lengths:** source max 1024 tokens, target max 256 for all of T5/BART/PEGASUS (T5 uses relative positions; note it was pre-trained at 512 and report the effect); LED/LongT5 use their long window (e.g., 4096) but **same step/batch/data budget**.
  - **Same PEFT recipe where applicable:** LoRA (`peft`) with identical rank r, alpha, dropout; target modules mapped per architecture (BART: q_proj,k_proj,v_proj,out_proj, fc1,fc2; T5: q,k,v,o,wi,wo; PEGASUS: q_proj,k_proj,v_proj,out_proj,fc1,fc2 ⚠ verify module names by inspecting each model). LR tuned **per model on val only** within the same small grid and the same number of trials (equal tuning budget) — or fixed identical LR if compute is tight (state which).
  - **Optional secondary arm:** full fine-tuning of base-size models if GPU memory allows (BART-base, T5-base); PEGASUS-large full FT likely infeasible on a T4 → document, don't skip silently.
  - **Report alongside:** wall-clock training time, GPU type, peak memory, total and trainable parameters, tokens processed, inference latency.
  - **Checkpoints:** `facebook/bart-base` (or `-large` if resources), `t5-base` (or `google/flan-t5-base` — pick one, record why), `google/pegasus-large` (or `google/pegasus-arxiv` as a scientific pretrained variant; pick one and apply the same rule to others) — ⚠ verify names/sizes on the Hub.
- **Steps:** write protocol doc with tables; implement as config validation (`protocol.yaml` hash stored in every run's `env.json`; training refuses to start if config deviates unless `--allow-deviation`).
- **Accept:** protocol file frozen (commit tag `protocol-v1`) before M3-105…107 start; human approval line (team/guide) present or marked PENDING.
- **Depends:** M0-001 (what BAGELS did), M1-010, M3-101.

## M3-105 / M3-106 / M3-107 — Fine-tune BART / T5 / PEGASUS
- **Create:** `config/m3/{bart,t5,pegasus}.yaml` inheriting protocol; `scripts/run_finetune.sh`.
- **Run matrix:** each model × each dataset in {arXiv/PubMed subset, SciTLDR, Multi-XScience} (if compute short, order by priority: arXiv/PubMed subset → SciTLDR → Multi-XScience, and mark unrun cells "not run (compute)").
- **T5 note:** prefix `summarize: `; **PEGASUS note:** tokenizer `PegasusTokenizer`, use `max_length` ≤ model positions; **BART note:** `forced_bos_token_id` default; set decoding identical across models: beam 4, `no_repeat_ngram_size=3`, `length_penalty=1.0` (or the per-dataset tuned value on val, same rule for all), `max_new_tokens` per dataset.
- **Outputs per run:** adapter/checkpoint, `train_log.csv`, `metrics_val.json`, generated test predictions `preds_test.jsonl`, `run_summary.json` {model, params total/trainable, train_time_s, steps, effective_batch, gpu, peak_mem, seed, protocol_hash}.
- **Errors:** NaN loss → lower LR once and log; OOM ladder per M3-101; preemption → resume.
- **Tests:** CPU smoke versions (tiny models) for each adapter; config-protocol conformity test.
- **Accept:** for each completed cell: reproducible run summary + predictions; if unrun, `PENDING-GPU-RUN` with exact command.
- **Depends:** M3-102, M3-104.

## M3-108 — Section-wise summarise-then-combine (3.2)
- **Obj:** Use M2 parsed sections to summarise each section then combine.
- **Create:** `summarization/sectionwise.py`, `summarization/chunking.py`.
- **Algorithm (ALGORITHM_SELECTION §6, official variant):** for each `Section` with `heading_norm` in {introduction, method, experiments, results, discussion, conclusion, limitations} (configurable; skip references/related_work optionally): split into ≤ (max_len − margin) token chunks at paragraph boundaries → summarise each with the model → concatenate per-section summaries in document order → **combine**: (a) simple concatenation, (b) second-pass summarisation of the concatenation (hierarchical; ≤ 2 levels). Keep per-section outputs with `section_id`.
- **Evaluation:** on a held-out set of **full parsed papers** (arXiv/PubMed subset full text via M2 parser when PDFs exist, else dataset-provided sections; record which) compare **truncation vs flat chunking vs section-wise concat vs section-wise + second pass**, for each fine-tuned model; same metrics; abstract excluded from input.
- **Tests:** chunk-length invariants; order preservation; empty/no-section papers fall back to flat chunking (logged); deterministic.
- **Accept:** table of strategies × models with metrics + latency; short analysis of when section-wise helps/hurts.
- **Depends:** M2-024 (parser), M3-105…107 (at least one fine-tuned model; may start with pretrained).

## M3-109 — LED and LongT5 long-input baselines (3.3)
- **Create:** `config/m3/{led,longt5}.yaml`, adapters in `summarization/{led,longt5}.py`.
- **Checkpoints (⚠ verify):** `allenai/led-base-16384`; `google/long-t5-tglobal-base`. Source window 4096 (configurable up to model limit given memory); LED needs global attention on first token (set `global_attention_mask`); LongT5 uses prefix `summarize: `.
- **Protocol:** same data, steps, batch, LR schedule, PEFT recipe as M3-104 (equal budget); report params and time; note quadratic vs sparse attention memory evidence (peak memory at 1024/4096).
- **Accept:** same artefacts as M3-105; included in the comparison table; long-input vs short-input analysis (does >1024 tokens help on arXiv/PubMed?).
- **Depends:** M3-104, M3-102.

## M3-110 — Local LLM baseline via Ollama (3.4)
- **Create:** `summarization/ollama_llm.py` (HTTP to `http://localhost:11434/api/generate`), `config/m3/llm.yaml`, `scripts/run_llm_baseline.py`, prompt files `prompts/summarize_v1.txt` (fixed, versioned).
- **Steps:** choose a model that fits a 16 GB RAM CPU laptop (e.g., a 3B–8B instruct model, Q4 quantised; decide with the team — Q-07; record exact tag and digest via `ollama show`); `temperature=0`, fixed `num_ctx`, fixed `seed`; zero-shot with a prompt that matches the target style per dataset; same truncation/section-wise strategies as M3-108; evaluate on a **subsample (e.g., N=100 test items, same ids for all systems for the head-to-head subset)** because CPU generation is slow; record tokens/s. Optional: LoRA fine-tune of a small LLM on Colab (PEFT) — OPTIONAL.
- **Errors:** Ollama not running → `LLMUnavailable` with setup instructions; timeouts and retries; context overflow → chunk.
- **Tests:** mocked HTTP tests; prompt-versioning test; determinism check on 3 items.
- **Accept:** LLM results table on the shared subset; limitations noted (subsample, quantisation, prompt sensitivity).
- **Depends:** M3-102, M3-108 (for sectionwise).

## M3-111 — Evaluation harness (ROUGE, BERTScore, time, params)
- **Create:** `evaluation/summ_metrics.py`, `evaluation/compare.py`, `scripts/make_comparison_table.py`.
- **Metrics:** ROUGE-1/2/L F1 (`rouge-score` or HF `evaluate`; stemming on; state which), BERTScore F1 (`bert-score`; default `roberta-large` or `microsoft/deberta-xlarge-mnli` — pick one, record, use for all; on CPU use smaller `distilbert` variant only if documented), summary length (tokens), compression ratio; **training time, total/trainable parameters, peak GPU memory, inference latency (s/summary, CPU and GPU if available)**.
- **Statistics:** per-document scores saved; bootstrap 95% CI (1000 resamples, seed 42); paired bootstrap between each model and the best; report seeds mean ± std if >1 seed.
- **Tests:** known-string metric tests; bootstrap reproducibility; table generator snapshot test with synthetic runs.
- **Accept:** one command regenerates `results/M3-111/comparison_table.{csv,md}` from run summaries and prediction files.
- **Depends:** M3-101.

## M3-112 — Recent-paper (contamination-controlled) evaluation
- **Obj:** Test generalisation on papers published after the pre-training cut-offs (M1 1.4).
- **Inputs:** `m1/data/recent_test_set.csv` (from M1-009), PDFs parsed with M2 router (GROBID, PyMuPDF fallback, and papermage if used).
- **Steps:** parse → source = body (abstract removed) → run best fine-tuned model(s) + LED/LongT5 + LLM with the section-wise strategy → metrics vs abstract; compare with in-distribution test; list models' pre-training cut-off dates used to justify "recent" (from model cards; ⚠verify).
- **Accept:** table with n papers, parse success per parser, metrics; discussion of contamination limits (cannot prove zero leakage for the local LLM).
- **Depends:** M1-009, M2-024, M3-105…110.

## M3-113 — Comparison table, analysis and model selection (Review II deliverable)
- **Create:** `docs/M3_COMPARISON_REPORT.md`, `results/M3-113/*`.
- **Content:** the master table (rows: model×strategy; columns: ROUGE-1/2/L, BERTScore, params total/trainable, train time, latency, peak mem); per-dataset tables; section-wise vs flat; short vs long input; LLM baseline; error analysis of ≥ 30 outputs (hallucination, omission, redundancy, truncation — taxonomy from ref [3] paper); statistical comparison; **choice of "best model" for M4** with trade-off statement; threats to validity (small subsets, abstracts as references, ROUGE limits, subsampled LLM, single seed); comparison with BAGELS' baselines and ref [1] where datasets are comparable (**only compare like with like; state differences**).
- **Rules:** every number links to a results file; unrun cells show "not run".
- **Accept:** report + table regenerate from scripts; Review II math (cross-entropy, O(n²) vs sparse; params/time) cross-referenced to `m0/MATH_NOTES.md`.
- **Depends:** M3-103…112.

## M3-114 — Integrate trained models into the application codebase
- **Create:** `summarization/base.py` (`Summarizer` protocol from INTEGRATION_STRATEGY), `summarization/hf_seq2seq.py` (loads base + LoRA adapter, or merged weights), registry `summarization/registry.py` keyed by `config/summarizers.yaml`; `scripts/summarize_paper.py` CLI: `python -m ... summarize_paper path.pdf --model best --strategy sectionwise` → `ParsedPaper` → section summaries + final summary JSON/Markdown with section links; API endpoint `POST /papers/{id}/summarize` (thin FastAPI wrapper; optional).
- **Steps:** model artefacts loaded from `models/` (gitignored) or HF Hub id; CPU inference test; clear error if artefact missing (instructions to download).
- **Tests:** integration test with tiny model + fixture PDF: PDF → parse → summary; schema validation (`Summary`, `per_section`).
- **Accept:** one command takes a PDF to a section-wise summary using the selected fine-tuned model on CPU (latency recorded) — this is the "working application" deliverable through M3.
- **Depends:** M3-108, M3-113 (model choice; may start with a pretrained model), M2-024.

## M3-115 — M3 reproducibility package
- **Create:** `docs/M3_REPRODUCE.md`, `scripts/run_m3_all.sh` (stages: data → baselines → finetune(s) → sectionwise → long → llm → recent → table), `requirements-train.txt` (pinned), model/dataset version table, hashes of data files, Colab links/instructions.
- **Accept:** a fresh machine can reproduce the table's **non-GPU stages** from cached predictions; GPU stages documented with exact commands and expected artefacts; nondeterminism noted.
- **Depends:** M3-113.

## Parallel lanes inside M3
- Lane 1: M3-101 → M3-111 (can be tested with tiny models) → M3-103.
- Lane 2: M3-102 (needs M1-010) → M3-104 → M3-105∥106∥107∥109 (GPU).
- Lane 3 (needs M2): M3-108, M3-112.
- Lane 4: M3-110 (CPU/Ollama; independent of GPU).
- Join: M3-113 → M3-114 → M3-115.


---
# ADDENDUM (2026-12-18) — future-module readiness (see `docs/FUTURE_MODULE_ALIGNMENT.md`)
- **M3-105/106/107/109:** every run **keeps** adapter + tokenizer + generation config under `models/{family}/{dataset}/` (gitignored; tracked by `config/summarizers.yaml` entries and hashes). A SciTLDR-tuned and a Multi-XScience-tuned adapter must exist for the winning family (M4.3, M7.3) — or be listed `PENDING-EXTERNAL`.
- **All tasks:** save predictions as `preds_{split}.jsonl` and per-document scores (so M8 adds metrics without regeneration). Every run writes a `RunSummary` (contracts §1c).
- **M3-108:** use `parsing/chunking.py` from M2-047; keep `per_section` summaries with `section_id` (M4 template filling).
- **M3-110:** implement a generic `llm/client.py::LLMClient` (Ollama) separate from summarisation; prompts as versioned files; summarisation just uses it (M5/M6 reuse).
- **M3-111:** metric **registry** (`register_metric(name, fn)`; default ROUGE, BERTScore) + generic bootstrap/paired-test utilities; no AlignScore/SummaC now (M8).
- **M3-113/114:** write `config/summarizers.yaml` with entries `best`, `best_tldr` (+ named runs); no model id hard-coded elsewhere; selection rationale recorded.
- **Not in M3:** structured templates, limitation/gap generation, retrieval/FAISS, human study, UI.
