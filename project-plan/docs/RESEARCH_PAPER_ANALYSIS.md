# RESEARCH_PAPER_ANALYSIS.md

**Basis & caveat:** The 4 reference PDFs in `Pavan/` were NOT available to the planner. Analyses below come from the planner's background knowledge of these well-known papers and the handover's description. Task `INT-000` (step 6) requires the implementation agent to open each PDF and confirm every claim marked ⚠verify (esp. numbers/hyper-parameters) before citing in the final report.

Format per paper: (1) problem (2) method (3) algorithms/models (4) math (5) strengths/limits (6) relevance (7) what to implement (8) how (9) alternatives (10) how to evaluate. Items required by the project vs recommended are tagged **[REQ]** / **[REC]**.

---
## P1. Attention Is All You Need (Vaswani et al., 2017) — Transformer
1. **Problem:** Sequence transduction without recurrence; parallelisable training.
2. **Method:** Encoder–decoder built only from attention + feed-forward layers.
3. **Algorithms:** Multi-head self-attention, positional encodings, residual + LayerNorm, label smoothing, Adam with warm-up schedule ⚠verify.
4. **Math:** Scaled dot-product attention `softmax(QKᵀ/√d_k)V`; multi-head concat of projections; sinusoidal PE.
5. **Strengths/limits:** Parallel, strong; O(n²) memory in sequence length → long papers don't fit (motivates chunking).
6. **Relevance:** Foundation for BART/T5/PEGASUS/SBERT/SciBERT [REQ background]; explains max-input limits (512/1024 tokens) → M3 chunking.
7. **Implement:** Nothing from scratch. Use HF implementations. Explain attention in report; relevant to slides 11–13/14–20 (review prep).
8. –
9. Long-context alternatives: Longformer/LED, BigBird [OPT] (higher memory).
10. Evaluate indirectly: effect of input length (truncation vs hierarchical chunking) in BL-006.

## P2. BART (Lewis et al., 2019)
1. **Problem:** Pre-training seq2seq models for generation/comprehension.
2. **Method:** Denoising autoencoder; corrupt text (token masking, deletion, text infilling, sentence permutation, document rotation), reconstruct with seq2seq transformer.
3. **Models:** `bart-large` (≈400M), fine-tuned variants `bart-large-cnn`, `bart-large-xsum`.
4. **Math:** Cross-entropy reconstruction loss over decoder outputs; beam search at inference.
5. **Strengths/limits:** Strong abstractive summarisation (CNN/DM, XSum) ⚠verify numbers; 1024-token input; news-domain bias in `-cnn`.
6. **Relevance:** **[REQ]** one of three evaluated models; README's chosen summariser.
7. **Implement:** `summarization/bart.py` adapter using `facebook/bart-large-cnn` (+ optional `bart-large-xsum`).
8. **How:** `transformers.pipeline`/`AutoModelForSeq2SeqLM`; `max_length`, `min_length`, `num_beams=4`, `length_penalty=2.0`, `no_repeat_ngram_size=3` (document, keep identical decoding policy across models where applicable); chunk by section; hierarchical merge.
9. Alternatives: `bart-base` (139M, CPU-friendly; used in the handover's excerpt paper); LLM prompting (cost, reproducibility).
10. ROUGE/BERTScore/human on §4.1 of the testing plan; compare truncation vs chunked.

## P3. PEGASUS (Zhang et al., 2020)
1. **Problem:** Pre-training objective tailored to abstractive summarisation.
2. **Method:** Gap Sentences Generation (GSG): mask whole important sentences (selected by ROUGE vs rest of doc) and generate them.
3. **Models:** `google/pegasus-large`, `google/pegasus-arxiv`, `-pubmed`, `-cnn_dailymail` ⚠verify availability.
4. **Math:** Sentence importance via ROUGE1-F1 between sentence and remaining document (Ind-Orig/Uniq variants); seq2seq cross-entropy.
5. **Strengths/limits:** Strong with limited fine-tuning data; ~568M params → slow on CPU; arXiv checkpoint trained on long scientific articles but with 1024 input limit and heavy truncation.
6. **Relevance:** **[REQ]** evaluated model; `pegasus-arxiv` is the scientific-domain candidate.
7. **Implement:** `summarization/pegasus.py`.
8. **How:** `PegasusTokenizer`/`PegasusForConditionalGeneration`; `max_length` per checkpoint config; chunking; float32 CPU (use `torch.inference_mode`); cache outputs; subsample test set.
9. Alternatives: `pegasus-x` (long-input) [OPT].
10. Same suite; note name-origin link: "gap sentences" in PEGASUS ≠ research gaps — avoid conflating in writing.

## P4. SciBERT (Beltagy et al., 2019)
1. **Problem:** General BERT under-performs on scientific text vocabulary.
2. **Method:** BERT pre-trained on ~1.14M Semantic Scholar papers (full text) with an in-domain WordPiece vocab (scivocab).
3. **Models:** `allenai/scibert_scivocab_uncased`.
4. **Math:** Masked LM + NSP (BERT objectives).
5. **Strengths/limits:** Better on sci NLP tasks (⚠verify); raw mean-pooled token embeddings are **not** trained for sentence similarity → poor cosine similarity without sentence-level fine-tuning.
6. **Relevance:** gap_pipeline.py loads it but main path doesn't use it. **[REC]** treat as ablation.
7. **Implement:** Ablation in BL-012: (a) MiniLM (current), (b) SciBERT mean-pool, (c) a sentence-embedding model trained on scientific text (e.g., `allenai-specter`/SPECTER2 ⚠verify names) .
8. **How:** `AnalysisEmbeddings` interface w/ config model name.
9. Alternatives: SBERT-fine-tuned SciBERT (needs training data), zero-shot NLI classifier.
10. Held-out labelled set macro-F1 per embedding.

## P5. Sentence-BERT (Reimers & Gurevych, 2019) — not in repo, but the engine's basis
Siamese-BERT fine-tuning for cosine-comparable sentence embeddings; `all-MiniLM-L6-v2` is a distilled SBERT-family model. Limit: similarity scores are model-dependent, uncalibrated. Evaluate threshold via PR sweep (BL-012).

## P6. T5 (Raffel et al., 2020) — **[REQ] model; PDF not in repo**
Text-to-text framework; summarisation by prefix `summarize:`; span-corruption pre-training on C4; sizes t5-small/base/large. Use `t5-base` or `google/flan-t5-base` (handover excerpt used FLAN-T5-base 248M) — choose one, record why. Add the prefix; 512-token typical input → chunking essential. Add `research/` note to obtain the paper PDF.

## P7. GROBID (Lopez, 2009+; software) — **[REC per handover decision]**
CRF/deep-learning cascade segmenting header, body, references; outputs TEI. Strength: references, header; limit: layout failures, section labelling. Implement via REST; evaluate as in testing §3.1.

## P8. Handover §13 excerpt — LLM/PLM summarisation comparison (title unknown ⚠obtain)
Compared BART-base, FLAN-T5-base, LLaMA-3-8B, Gemma-7B (LoRA) over CNN/DM, Gigaword, News Summary, XSum, BBC; ROUGE, METEOR, BERTScore, LLM-as-judge; error types (redundancy, irrelevance, hallucination, grammar). **Use:** metric choice, error taxonomy for BL-008. **Not** the M2 definition; LLM fine-tuning out of scope (A-05).

## P9. Candidate additional references to read (implementation agent: obtain, do not assume)
- BAGELS / LimitGen dataset papers (M1 repo reports) — supervision for limitation/gap items.
- SciTLDR, Multi-XScience, arXiv/PubMed summarisation dataset papers (Cohan et al. 2018) — dataset use/licences.
- Semantic Scholar API / S2ORC docs — fields, limits, licence.
- BERTScore (Zhang et al., 2020); ROUGE (Lin, 2004).
- Long-document summarisation survey / Longformer-Encoder-Decoder [OPT].

## Summary matrix
| Paper | Req/Rec | Used in | Output of use |
|---|---|---|---|
| Transformer | Background | M3 report | explanation, input-length rationale |
| BART | REQ | BL-002 | adapter + results |
| PEGASUS | REQ | BL-004 | adapter + results |
| T5 | REQ | BL-003 | adapter + results |
| SciBERT | REC | BL-012 | embedding ablation |
| SBERT | existing | BL-010/012 | thresholds, calibration |
| GROBID | REC | M2-022/023/030 | parser + eval |


---
## Addendum 2026-12-18 — papers named in the official plan (to be studied in M0-001)
| Paper | Role | Use |
|---|---|---|
| BAGELS (Al Azher et al., EMNLP Findings 2025, arXiv 2505.18207) | Suggested **base paper**: benchmark for generation/extraction of limitations; includes fine-tuned T5/BART/PEGASUS baselines, data + code | M0 sheet; M1 1.3 splits; M3 protocol reference; M5 later |
| LimitGen (arXiv 2507.02694), FutureGen (arXiv 2503.16561) | Limitation / future-work generation | M0 0.3; M1 1.3; M5/M6 later |
| Daraghmi et al. 2025 (ref [1]) | T5/BART/PEGASUS comparison on news/dialogue (not scientific) | Model-comparison reference; contrast with our scientific-domain setup |
| arXiv 2502.19339 (ref [3]) | LLMs vs pretrained models (BART-base, FLAN-T5-base, LLaMA-3-8B, Gemma-7B w/ LoRA) | Metric choice, LoRA precedent, error taxonomy |
| arXiv 2306.10555 (ref [4]), arXiv 2303.12796 (ref [5]) | Backbone choice/robustness; analysis of pretrained abstractive models | M3 protocol, discussion |
| LED (Beltagy et al. 2020, Longformer-Encoder-Decoder), LongT5 (Guo et al. 2022) | Long-input baselines (sparse / transient-global attention) | M3-109; math note O(n²) vs O(n·w) |
| papermage (Lo et al. 2023), GROBID, Semantic Scholar API paper | Parsing + retrieval tools | M2 |
Planner note: contents of these papers were **not** read; do not rely on any claim about them until M0-001 is done.
