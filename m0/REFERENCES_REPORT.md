# Reference list correction report (M0-004)

Checked on **2026-12-18** against Crossref API, arXiv API, ACL Anthology pages, JMLR, PMLR and live HTTP HEAD checks (saved in `results/M0-004/verification.json`). All entries are in `m0/REFERENCES.bib`.

## Summary
- All five form references [1]–[5] now have authors, titles, venue/preprint, year and verified DOI/URL.
- **Ref [2] is FOUND, not missing.** `10.5220/0014207300004932` resolves via Crossref to *Multi-Document Text Summarization Using Ensemble of Attention-Based Transformer Models*, Padilam Sharmila, Palepu Nethikonda, Ganti Srikanth, Bandekar Nihal, Shaik Begum, *Proceedings of the 1st International Conference on Intelligent Methods and Advanced Computer Scientific Innovations*, SCITEPRESS, pp. 756–761, 2025. The earlier planning note "NOT FOUND" was incorrect (or based on an unverified search); no replacement is needed. The paper is a 2025 ensemble multi-document summarization paper and is not a limitation/gap paper, so BAGELS remains the base-paper recommendation.
- **BAGELS** now has a verified ACL Anthology DOI/URL (`10.18653/v1/2025.findings-emnlp.1050`, Findings of EMNLP 2025); its dataset licence is still UNKNOWN/PENDING-EXTERNAL.
- **Added entries:** BAGELS, LimitGen, FutureGen, T5, BART, PEGASUS, LED/Longformer, LongT5, SciTLDR (TLDR), Multi-XScience, GROBID, PaperMage, Semantic Scholar Open Data Platform.
- Every DOI/URL listed below was opened successfully (HTTP 200 for ACL/JMLR/PMLR/arXiv pages; Crossref metadata for DOIs). Where a paper has no DOI (arXiv preprint or JMLR/PMLR), a verified landing-page URL is given instead.

## Entry-by-entry verification
| Key | Authors (short) | Venue / year | DOI or URL | Evidence |
|---|---|---|---|---|
| `daraghmi2025comparative` (ref [1]) | Daraghmi, Atwe, Jaber | Future Internet 17(9):389, 2025 | 10.3390/fi17090389 | Crossref; PDF p. 1 says CC BY 4.0 |
| `sharmila2025multidocument` (ref [2]) | Sharmila, Nethikonda, Srikanth, Nihal, Begum | SCITEPRESS proceedings, 2025, pp. 756–761 | 10.5220/0014207300004932 | Crossref `GET /works/10.5220/0014207300004932` returned status ok, title/authors/pages verified |
| `rehman2025evaluating` (ref [3]) | Rehman, Ghosh, Das, Bhattacharjee, Sanyal, Chattopadhyay | arXiv:2502.19339v2, 2025 | https://arxiv.org/abs/2502.19339 | arXiv API metadata; PDF headers |
| `demeter2023summarization` (ref [4]) | Demeter, Agarwal, Ben Igeri, Sterbentz, Molino, Conroy, Nenkova | arXiv:2306.10555v1, 2023 | https://arxiv.org/abs/2306.10555 | arXiv API metadata; PDF p. 1 |
| `rehman2023analysis` (ref [5]) | Rehman, Das, Sanyal, Chattopadhyay | arXiv:2303.12796v1, 2023 | https://arxiv.org/abs/2303.12796 | arXiv API metadata; PDF p. 1 |
| `alazher2025bagels` | Al Azher, Mokarrama, Guo, Choudhury, Alhoori | Findings of EMNLP 2025 | 10.18653/v1/2025.findings-emnlp.1050 ; https://aclanthology.org/2025.findings-emnlp.1050/ | Crossref query; ACL page HTTP 200; arXiv 2505.18207 API |
| `xu2025limitgen` | Xu, Zhao, Patwardhan, Vig, Cohan | arXiv:2507.02694v1, 2025 | https://arxiv.org/abs/2507.02694 | arXiv API metadata; PDF p. 1 |
| `alazher2025futuregen` | Al Azher, Mokarrama, Guo, Choudhury, Alhoori | arXiv:2503.16561v3, 2025 | https://arxiv.org/abs/2503.16561 | arXiv API metadata; PDF p. 1 |
| `raffel2020exploring` | Raffel, Shazeer, Roberts, Lee, Narang, Matena, Zhou, Li, Liu | JMLR 21:1–67, 2020 | https://jmlr.org/papers/v21/20-074.html | JMLR page HTTP 200, title verified; arXiv 1910.10683 |
| `lewis2020bart` | Lewis, Liu, Goyal, Ghazvininejad, Mohamed, Levy, Stoyanov, Zettlemoyer | ACL 2020 | 10.18653/v1/2020.acl-main.703 ; https://aclanthology.org/2020.acl-main.703/ | Crossref query; ACL page HTTP 200 |
| `zhang2020pegasus` | Zhang, Zhao, Saleh, Liu | ICML 2020, PMLR 119 | https://proceedings.mlr.press/v119/zhang20ae.html | PMLR page HTTP 200, title verified; arXiv 1912.08777 |
| `beltagy2020longformer` | Beltagy, Peters, Cohan | arXiv:2004.05150v2, 2020 | https://arxiv.org/abs/2004.05150 | arXiv API metadata; paper §7 introduces LED |
| `guo2022longt5` | Guo, Ainslie, Uthus, Ontañón, Ni, Sung, Yang | Findings of NAACL 2022 | 10.18653/v1/2022.findings-naacl.55 ; https://aclanthology.org/2022.findings-naacl.55/ | Crossref query; ACL page HTTP 200 |
| `cachola2020tldr` | Cachola, Lo, Cohan, Weld | Findings of EMNLP 2020, pp. 4766–4777 | 10.18653/v1/2020.findings-emnlp.428 ; https://aclanthology.org/2020.findings-emnlp.428/ | Crossref; ACL page HTTP 200; arXiv 2004.15011 |
| `lu2020multixscience` | Lu, Dong, Charlin | EMNLP 2020, pp. 8068–8074 | 10.18653/v1/2020.emnlp-main.648 ; https://aclanthology.org/2020.emnlp-main.648/ | Crossref; ACL page HTTP 200; arXiv 2010.14235 |
| `lopez2009grobid` | Lopez | ECDL 2009, LNCS, pp. 473–474 | 10.1007/978-3-642-04346-8_62 | Crossref direct work record |
| `lo2023papermage` | Lo, Shen, Newman, Chang, Authur, et al. | EMNLP 2023 System Demonstrations, pp. 495–507 | 10.18653/v1/2023.emnlp-demo.45 ; https://aclanthology.org/2023.emnlp-demo.45/ | Crossref; ACL page HTTP 200 |
| `kinney2023semanticscholar` | Kinney, Anastasiades, Authur, et al. | arXiv:2301.10140v2, 2023 | https://arxiv.org/abs/2301.10140 | arXiv API metadata; page HTTP 200 |

## Notes and unresolved items
- **Ref [2] resolution:** The project plan's source-of-truth line says "(NOT FOUND — verify on SCITEPRESS or replace)". It is now verified on Crossref and therefore resolved as FOUND; no replacement candidate is required. If the team intended a different [2], they should flag it for human review.
- **BAGELS metadata:** Paper title/authors and Findings EMNLP 2025 DOI are verified. Its HF dataset card is `license: other` without terms and the GitHub repo has no LICENSE file; treat as UNKNOWN/PENDING-EXTERNAL. HF overview counts also differ from paper counts; both are recorded in `m0/paper_sheets/bagels.md`.
- **refs [3]–[5], FutureGen repo:** no licence statement was found in the paper texts (FutureGen's HF card declares CC BY 4.0; GitHub LICENSE 404). Do not redistribute PDFs until licence is confirmed.
- **Semantic Scholar paper:** the full 47-author list is saved in `results/M0-004/verification.json`; the BibTeX uses "and others" to keep it readable. The API docs are a separate online resource (`https://api.semanticscholar.org/graph/v1`) and are cited in `m2/` retrieval notes when used.
- **Tool/code references:** GROBID software version pinned in M2 is `grobid/grobid:0.8.1`; the papermage Python package is the EMNLP 2023 demo toolkit. Version/licence details checked when M2-031 is implemented.
