# ref [5] Rehman et al. 2023 — Companion sheet (M0-001)

**Citation:** Tohida Rehman, Suchandan Das, Debarshi Kumar Sanyal, Samiran Chattopadhyay. *An Analysis of Abstractive Text Summarization Using Pre-trained Models.* arXiv:2303.12796v1 (25 Feb 2023). Venue not stated in extracted text; licence not stated in extracted text → **UNKNOWN**.

1. **Problem.** Compare off-the-shelf summarisation models on heterogeneous datasets under a common test set, as search-result summarisation needs concise summaries (p. 1).
2. **Method.** Evaluate three Hugging Face checkpoints on 2,000 test examples each from CNN/DailyMail, SAMSum and BillSum using ROUGE and BLEU; apply BERT-style windowing to respect token limits (pp. 1, 3–4).
3. **Algorithms/models.** `google/pegasus-cnn-dailymail`, `T5-base`, `facebook/bart-large-cnn` (pp. 1, 4).
4. **Math.** ROUGE-1/2/L precision, recall, F1; BLEU. No new formula.
5. **Data.** CNN/DailyMail, SAMSum, BillSum; 2,000 test examples from each (pp. 1, 3). Paper notes SAMSum was published for non-commercial research purposes (p. 3); other dataset licences not stated here.
6. **Models/hyper-parameters.** No fine-tuning; pre-trained inference only. Token limits handled by truncating/windowing input (p. 4). Models share the same articles per dataset for fair comparison (p. 4).
7. **Metrics.** ROUGE F1 (and R/P in tables) and BLEU (pp. 4–5).
8. **Headline results (exact F1 and BLEU, with refs).** CNN/DailyMail (Table 1, p. 5): PEGASUS R-1 34.60, R-2 14.97, R-L 32.32, BLEU 55.09; T5-base 31.10, 12.00, 28.79, 55.70; BART 36.45, 15.92, 33.92, 55.71. SAMSum (Table 2, p. 5): PEGASUS 30.95, 13.99, 27.25, 53.81; T5-base 26.29, 9.73, 22.91, 54.11; BART 27.82, 12.52, 25.47, 58.41. BillSum (Table 3, p. 5): PEGASUS 28.39, 8.05, 25.36, 24.59; T5-base 27.88, 7.72, 24.82, 26.54; BART 33.02, 10.58, 29.78, 25.95.
9. **Stated limitations/risks.** Compares pre-trained checkpoints with different training corpora; zero-shot/inference-only so no domain adaptation; windowing can lose context; fixed 2,000 examples; errors/nonsensical summaries shown in qualitative figures (pp. 4, 6–7). Exact limitations section not extracted.
10. **What we reuse / how M1/M3 differ.** Reuse: checkpoint naming and baseline expectation that BART-large/PEGASUS/T5 are strong on news/dialogue; warning to fix input-length handling across models; reporting ROUGE + BLEU. M3 adds fine-tuning under equal budgets, scientific-domain data, LED/LongT5 long-context baselines and a local Ollama LLM; we do not rely on zero-shot cross-dataset numbers as M3 results.
