# PAPER_TO_FEATURE_MAPPING.md

| Source (paper/tool) | Concept | Feature / file | Task | Required? | How to verify implemented |
|---|---|---|---|---|---|
| Transformer | Max-length constraints from O(n²) attention | `summarization/chunking.py` | BL-001 | REC (supports REQ) | Unit test: no chunk exceeds `tokenizer.model_max_length`-margin |
| BART | Denoising seq2seq summariser | `summarization/bart.py` | BL-002 | **REQ** | ROUGE run saved in `results/BL-006` |
| PEGASUS | GSG-pretrained summariser (`pegasus-arxiv`) | `summarization/pegasus.py` | BL-004 | **REQ** | same |
| T5 | Text-to-text, `summarize:` prefix | `summarization/t5.py` | BL-003 | **REQ** | same |
| SciBERT | Domain embeddings | `analysis/embeddings.py` (config) | BL-012 | REC | Ablation table |
| SBERT/MiniLM | Sentence similarity to anchors | `analysis/gap_engine.py` | M2-060, BL-010 | existing | Characterisation test; labelled eval |
| GROBID | Scholarly structure & references | `parsing/grobid.py`, `tei.py` | M2-022/023 | REC (handover decision) | Parser comparison report |
| Semantic Scholar API | Related-paper retrieval | `retrieval/semantic_scholar.py` | M2-040 | REC (handover decision) | Fixture tests + live smoke run |
| ROUGE / BERTScore | Summary metrics | `evaluation/summ_metrics.py` | BL-006 | REC | Metrics unit tests vs known values |
| Handover §13 paper | Error taxonomy, LLM-judge idea | `evaluation/error_taxonomy.md` | BL-008 | REC | Error analysis sheet |
| BAGELS / LimitGen (M1) | Limitation/gap supervision | eval set | M1-007, BL-011 | REC | Licence-checked loader |
| arXiv/PubMed/SciTLDR/Multi-XScience (M1) | Summarisation evaluation data | `evaluation/datasets.py` | BL-005 | REC (per M1 selection) | Dataset hash + split sizes logged |
| Agglomerative clustering (scikit-learn) | Cross-paper gap grouping | `comparison/synthesis.py` | BL-022 | REC | Human evaluation BL-023 |
