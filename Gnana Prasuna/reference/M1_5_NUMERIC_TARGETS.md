# M1.5 Numeric Targets & Evaluation Protocol

| Module | Dataset / Split | Primary Metric(s) | Baseline / Target Reference |
| :--- | :--- | :--- | :--- |
| **M3 · Model Comparison** | arXiv / PubMed subset (e.g., 5K train, 500 test) | ROUGE-1/2/L, BERTScore, training time, param count | Compare T5, BART, PEGASUS, LED, LongT5, local LLM (equal budgets) |
| **M4 · Structured Summary** | SciTLDR (60/20/20) + GROBID sections | Per-field ROUGE, AlignScore, SummaC | One-line TLDR + mapped problem/method/data/results |
| **M5 · Limitation Extraction & Gen** | BAGELS (NeurIPS/ACL) | LLM-judged PointWise coverage F1 | Base paper target: **0.55 F1 (ACL)**, **0.67 F1 (NeurIPS)** |
| **M5 · Limitation Detection** | LimitGen-Syn (2,000 examples) | Limitation-detection accuracy | Reference: GPT-4o ~**46%** vs Human ~**82%** |
| **M6 · Gap Map** | Future work + Semantic Scholar citations | Topic coherence, coverage of later citing papers | Clusters unaddressed by later citing papers |
| **M7 · Multi-Paper Comparison** | Multi-XScience (30,369 train) | Cell-level accuracy, ROUGE | Compared against PaperQA2 |
| **M8 · Human Study** | 30 recent papers (contamination-controlled) | Cohen's kappa, bootstrap 95% CIs, paired tests | 3 independent raters |