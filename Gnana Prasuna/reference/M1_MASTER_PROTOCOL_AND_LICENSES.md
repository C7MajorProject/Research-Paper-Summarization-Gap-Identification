# M1: Master Protocol, Split Design & Licensing Register
**Project:** Research Paper Summarization and Gap Identification Using Transformers (CSM-C07)
**Deliverable:** Review I Protocol & Data Cards

---

## 1. Consolidated Dataset & License Matrix

| Sub-module | Dataset | Source / Repo | License | Official / Used Split | Purpose in Pipeline |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **M1.1** | **arXiv Long-Summarization** | `armancohan/long-summarization` (NAACL 2018) | Per-paper arXiv license (see `batch_license_results.csv` & `licence_registry.csv`) | Subset: 5,000 train / 500 test | M3 long-document summarization benchmark (full paper -> abstract) |
| **M1.1** | **PubMed Long-Summarization** | `armancohan/long-summarization` (NAACL 2018) | PMC Open Access / CC-BY variants (see `PUBMED_LICENSE_AUDIT_REPORT.md`) | Subset: 5,000 train / 500 test | M3 cross-domain scientific summarization |
| **M1.2** | **SciTLDR** | `allenai/scitldr` | Apache-2.0 / Check repo LICENSE file before redistribution | 60% train / 20% val / 20% test | M4 one-line TLDR ("quick summary") head |
| **M1.2** | **Multi-XScience** | `yaolu/Multi-XScience` (EMNLP 2020) | **MIT License** | 30,369 train (official split) | M7 multi-paper comparison / related-work generation |
| **M1.3** | **BAGELS** | `IbrahimAlAzhar/BAGELS_Limitation_Gen` (EMNLP 2025 Findings) | See `M1_3_LICENSE_REVIEW.md` & `dataset_license_evidence/BAGELS_metadata.json` | NeurIPS & ACL papers + OpenReview reviews | M5 limitation extraction & generation (zero-shot & seq2seq) |
| **M1.3** | **LimitGen** | `yale-nlp/LimitGen` (2025) | See `M1_3_LICENSE_REVIEW.md` & `dataset_license_evidence/LimitGen_metadata.json` | 2,000 examples (LIMITGEN-Syn + ICLR 2025) | M5 limitation-detection accuracy benchmark |
| **M1.4** | **Recent-Paper Test Set** | arXiv OAI metadata (`m1_4_arxiv_metadata_raw.xml`) | Per-paper arXiv license (screened in `M1_4_MANUAL_SCREENING_REPORT.md`) | Holdout test set (zero overlap verified in `m1_4_collection_overlap.csv`) | Contamination-controlled final evaluation & M8 human study |

---

## 2. Contamination Control Protocol (M1.4)
- **Overlap Check:** Cross-referenced candidate recent papers against training splits (`m1_4_collection_overlap.csv`). Any overlapping arXiv IDs are excluded.
- **Temporal Cutoff:** Only papers published **after** the pre-training/training cutoff of our evaluated baselines (T5, BART, PEGASUS, LED, LongT5, local LLM) are included in the final human-study shortlist (`m1_4_manual_review_shortlist.csv`).
- **Relevance Screening:** Manually screened against transformer/NLP/scientific summarization criteria (`m1_4_relevance_screening.csv`).

---

## 3. Compliance & Attribution Rules
1. **No Raw Full-Text Redistribution:** Only scripts, arXiv/PubMed IDs, metadata XMLs, and split manifests are committed to GitHub.
2. **Per-Paper License Filtering:** Any arXiv/PubMed paper with a restrictive non-derivative or non-commercial license is flagged in `licence_registry.csv` and excluded from fine-tuning.
3. **Attribution:** All datasets must be cited with full authors, venue, and year in the final manuscript (Module M10).