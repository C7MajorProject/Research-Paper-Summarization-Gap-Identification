# M1.2 Dataset Inspection Report: SciTLDR

- **Dataset:** allenai/scitldr (`https://github.com/allenai/scitldr`)
- **Purpose in Project:** Extreme one-line summaries (TLDRs) written by authors and peer reviewers for the "quick summary" field of our structured output (Module M4).
- **Split Structure:** 60% train / 20% validation / 20% test (official split).
- **Task Setup:** Fine-tune and evaluate a lightweight seq2seq TLDR head (e.g., BART/T5/PEGASUS) on full/abstract inputs to produce 1-sentence TLDRs.
- **Target Metrics:** ROUGE-1, ROUGE-2, ROUGE-L, and BERTScore on the 20% test split.