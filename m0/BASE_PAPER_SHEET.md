# Base-paper sheet and companion papers (M0-001)

**Status:** IMPLEMENTED (draft for guide/human review; Review I deliverable). Sources were downloaded to a local temp folder and read there; no third-party PDFs are committed to this repository. Every number below was copied from the local extracted text and carries a page/table reference; unreadable/omitted tables are explicitly marked "not extracted" in the individual sheets.

## Base-paper recommendation (pending human approval — see `m0/BASE_PAPER_DECISION.md`)
**BAGELS** — Al Azher, Mokarrama, Guo, Ray Choudhury, Alhoori, *BAGELS: Benchmarking the Automated Generation and Extraction of Limitations from Scholarly Text*, Findings of EMNLP 2025, arXiv:2505.18207v2. It is a 2025 paper, directly targets limitations, releases code + a Hugging Face dataset, and reports fine-tuned T5/BART/PEGASUS baselines with exact settings that feed M3-104. Open issues: dataset licence is `other`/unspecified (UNKNOWN → PENDING-EXTERNAL), and its reported data counts differ between the paper and the HF card (both recorded in `m0/paper_sheets/bagels.md`).

## Paper index
| ID | Short citation | Role | Sheet | Licence status found |
|---|---|---|---|---|
| bagels | Al Azher et al., Findings EMNLP 2025, arXiv:2505.18207v2 | Base paper: limitation benchmark + fine-tuned T5/BART/PEGASUS | `m0/paper_sheets/bagels.md` | UNKNOWN (HF `other`, no LICENSE, not in paper) |
| limitgen | Xu et al., arXiv:2507.02694v1 | Limitation identification benchmark + taxonomy | `m0/paper_sheets/limitgen.md` | CC BY 4.0 (paper p. 10) |
| futuregen | Al Azher et al., arXiv:2503.16561 | Future-work generation/RAG/feedback | `m0/paper_sheets/futuregen.md` | CC BY 4.0 per HF card; no repo LICENSE |
| ref1 | Daraghmi, Atwe, Jaber, Future Internet 17(9):389, 2025 | T5/BART/PEGASUS comparison reference | `m0/paper_sheets/ref1.md` | CC BY 4.0 (p. 1) |
| ref3 | Rehman et al., arXiv:2502.19339v2 | LLM vs pre-trained comparison, LoRA, error analysis | `m0/paper_sheets/ref3.md` | UNKNOWN |
| ref4 | Demeter et al., arXiv:2306.10555v1 | Backbone choice/cross-domain robustness | `m0/paper_sheets/ref4.md` | UNKNOWN |
| ref5 | Rehman et al., arXiv:2303.12796v1 | Pre-trained abstractive analysis | `m0/paper_sheets/ref5.md` | UNKNOWN |
| t5 | Raffel et al., JMLR 21:1–67, 2020 | Original T5 | `m0/paper_sheets/t5.md` | not extracted |
| bart | Lewis et al., ACL 2020 | Original BART | `m0/paper_sheets/bart.md` | not extracted |
| pegasus | Zhang et al., ICML 2020, PMLR 119 | Original PEGASUS | `m0/paper_sheets/pegasus.md` | not extracted |
| led | Beltagy, Peters, Cohan, arXiv:2004.05150v2 | Longformer + LED | `m0/paper_sheets/led.md` | not extracted |
| longt5 | Guo et al., arXiv:2112.07916v2 | LongT5 TGlobal | `m0/paper_sheets/longt5.md` | not extracted |

## Cross-paper synthesis for M1/M3
- **Task and label schema.** BAGELS uses author-mentioned limitations plus reviewer signals, and warns that LLM-extracted limitation "ground truth" is LLM-derived; LimitGen separates expert-perturbed synthetic limitations (LIMITGEN-Syn) from human-written limitations (LIMITGEN-Human) and provides an aspect taxonomy (Methodology, Experimental Design, Result Analysis, Literature Review, Clarity/Others). FutureGen targets future-work sentences and one-round LLM feedback. We reuse the limitation/future-work distinction in `m0/GAP_DEFINITION.md`; M1-007 maps labels and records the lossiness; no LLM-generated text is treated as human ground truth.
- **Backbone choice.** ref [1] evaluates PEGASUS/BART/T5 on news and dialogue; ref [3] adds FLAN-T5, BART-base and LoRA-tuned LLaMA-3-8B/Gemma-7B; ref [4] finds BART strongest and shows cross-domain degradation; ref [5] compares pre-trained PEGASUS/T5/BART on 2,000 examples per dataset. This motivates M3's equal-budget T5/BART/PEGASUS comparison on scientific papers plus LED/LongT5 long-input baselines and a local LLM.
- **Exact BAGELS baseline settings for M3-104.** 70/30 train–test split; T5 (512-token window), BART (1024), PEGASUS (1024); 3 epochs; lr 5e-5; weight decay 0.01; 300 warmup steps; batch 4 train / 8 eval; early stopping; inputs >512 tokens truncated (§6, p. 7). We will document any deviation as PROTOCOL-DEVIATION instead of silently changing it.
- **Licence cautions carried into M1-002/M1-003.** LimitGen: CC BY 4.0 (paper p. 10). ref [1]: CC BY 4.0 (p. 1). FutureGen: HF card declares CC BY 4.0, GitHub has no LICENSE file (record both). BAGELS, refs [3]–[5], and model papers: licence not established from extracted text; mark UNKNOWN/PENDING-EXTERNAL until verified.

## Method and limitations of this sheet
- All 12 requested papers were read as extracted local text (source files kept outside git). Where a table was not transcribed in full, the sheet says "not extracted" rather than filling from memory.
- Metadata verification for references is recorded in `m0/REFERENCES_REPORT.md`; model/software citations are in `m0/REFERENCES.bib`.
- Human review is still required for: base-paper confirmation (Q-05), BAGELS licence, and any claim marked PENDING-EXTERNAL.
