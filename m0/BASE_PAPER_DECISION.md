# Base-paper recommendation note (M0-005)

**Decision status:** RECOMMENDED by implementation agent; **PENDING-HUMAN** guide/team confirmation (Q-05). This file does not record a fabricated approval.

## Recommendation
**Use BAGELS as the 2023+ base paper:** Ibrahim Al Azher, Miftahul Jannat Mokarrama, Zhishuai Guo, Sagnik Ray Choudhury, Hamed Alhoori, *BAGELS: Benchmarking the Automated Generation and Extraction of Limitations from Scholarly Text*, Findings of EMNLP 2025, DOI 10.18653/v1/2025.findings-emnlp.1050, arXiv:2505.18207v2.

## Why it fits the official brief
1. **Recency and topic:** published 2025; directly covers limitation extraction/generation, which is the gap/limitation half of the project (official 0.3 and M5).
2. **Data + code:** paper links code (`https://github.com/IbrahimAlAzhar/BAGELS_Limitation_Gen`) and dataset (`https://huggingface.co/datasets/IbrahimAlAzhar/limitation-generation-dataset-bagels`), with 6,932 NeurIPS, 5,739 ACL and 1,000 PeerJ papers plus OpenReview comments in the paper (§3.1, p. 3; card counts differ and are recorded in the sheet).
3. **Transformer baselines:** includes fine-tuned T5, BART and PEGASUS with exact settings (70/30 split, 3 epochs, lr 5e-5, weight decay 0.01, 300 warmup, batch 4/8, 512-token truncation; §6, p. 7), giving a concrete starting point for M3-104 and a comparison story for Review II.
4. **Evaluation vocabulary:** coverage (CGT, CLLM, P/R/F1) plus ROUGE/BLEU/BERTScore/Jaccard/Cosine; useful for M5 and for framing our M3 metrics.
5. **References completed:** refs [1]–[5] are verified; ref [2] was found via Crossref (not missing), and BAGELS adds a verified ACL DOI. See `m0/REFERENCES_REPORT.md`.

## Risks and mitigations
| Risk | Evidence | Mitigation / owner |
|---|---|---|
| **Dataset licence unknown** | Paper has no licence statement; HF metadata is `license: other` with no terms; GitHub LICENSE 404 (checked 2026-12-18) | Mark UNKNOWN/PENDING-EXTERNAL in licence registry; do **not** download/redistribute dataset or use as mandatory M1/M3 evaluation until a human confirms terms. M1-007 will deliver loaders/manifests when cleared. |
| **Count discrepancy** | Paper §3.1: 5,739 ACL / 6,932 NeurIPS; HF card overview: ACL 2023 3,013 + ACL 2024 2,727 = 5,740; NeurIPS 2021–2022 7,069 | Record both; if using data, pin a dataset revision and recompute counts; never silently reconcile. |
| **LLM-derived ground truth** | BAGELS extracts limitations and uses GPT-4o-mini as extractor/aligner; human checks on samples (Tables 1–2, pp. 4) | Treat as silver/LLM-assisted data; for our evaluation use human-adjudicated subsets or explicitly label source; do not call it human gold. |
| **Reproducibility/compute** | RAG reranking and LLM calls; paper uses proprietary models whose versions can change | M3 replicates only the fine-tuned baseline recipe on our protocol with open checkpoints and fixed seeds; LLM baseline documented separately with model tags/quantisation. |
| **Non-scientific M3 mismatch** | BAGELS is limitation generation, not full-paper summarisation | Use BAGELS as base/foundations paper and cite ref [1]/ref [3]/ref [4]/ref [5] for summarisation comparison; our M3 adds scientific-paper datasets, LED/LongT5 and recent-paper contamination control. |

## Fallback candidates (if guide rejects BAGELS)
1. **LimitGen** (Xu et al., arXiv:2507.02694; dataset CC BY 4.0) — strong taxonomy and licence clarity; fallback for limitation evaluation, but no T5/BART/PEGASUS fine-tuning baselines, so weaker as base paper for M3 comparison.
2. **FutureGen** (Al Azher et al., arXiv:2503.16561; HF card CC BY 4.0) — future-work generation + feedback; complements BAGELS but licence only clear on HF, no LICENSE file.
3. **Daraghmi et al. 2025 (ref [1])** — 2025, CC BY 4.0, direct T5/BART/PEGASUS comparison; suitable for model comparison but news/dialogue only, no scientific/gap component, so weaker topical fit.
4. **A scientific summarisation paper (e.g., SciTLDR/Multi-XScience)** — 2020, not 2023+, so fails the 2023+ base-paper requirement unless paired with a 2023+ technical report.

## Human decision block
- Guide/team decision (approve BAGELS / choose fallback): ______________________
- Name: ______________________
- Date: ______________________
- Conditions/comments: __________________________________________________
