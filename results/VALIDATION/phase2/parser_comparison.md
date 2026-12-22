# M2 Parser Comparison (validator-built from actual runs)

Captured: 2026-12-21T04:33:48.247961+00:00

Gold reference: **provisional PDF outlines (levels 1-2), human_verified=false** — M2-011 human gold is absent.

| parser | n_pdfs | n_ok | success | median_ms | p95_ms | median_sections | median_refs | prov_sec_split_acc_mean | prov_prec_mean | prov_rec_mean | prov_f1_mean | abstract_missing | authors_missing | refs_with_leak | schema_valid_all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pymupdf | 30 | 30 | 1.0 | 6456.4 | 21328.83 | 23.5 | 41.0 | 0.9285 | 0.6808 | 0.9285 | 0.8081 | 0 | 0 | 0 | True |
| grobid | 30 | 30 | 1.0 | 9050.42 | 19980.07 | 20.0 | 41.0 | 0.7391 | 0.5956 | 0.7391 | 0.6686 | 0 | 0 | 1 | True |
| papermage_vila | 4 | 4 | 1.0 | 136058.87 | 173774.69 | 25.0 | 36.5 | 0.9074 | 0.6827 | 0.9074 | 0.7786 | 0 | 0 | 0 | True |
| papermage_raw_pdfplumber | 30 | 30 | 1.0 | 20384.26 | 188195.93 | 0.0 | 0.0 | None | None | None | None | 30 | 30 | 0 | False |

**Papermage mandatory M2-031 comparison: ADAPTER + DOCUMENTED SUBSET RUN.** `src/csmc07/parsing/papermage_parser.py` runs the official VILA predictor (`allenai/ivila-row-layoutlm-finetuned-s2vl-v2`) on the reference_4_pdfs (86 pages: Attention Is All You Need (Transformers).pdf, BART Denoising Sequence-to-Sequence Pre-training.pdf, PEGASUS Pre-training with Extracted Gap-sentences for Abstractive Summarization.pdf, SciBERT A Pretrained Language Model for Scientific Text.pdf). It runs in the isolated pinned environment (`transformers 4.31.0`, `tokenizers 0.13.3`, `smashed 0.1.10`, `vila 0.5.0`) because those pins conflict with the main environment. **Documented deviation:** stock `papermage.recipes.CoreRecipe` remains unusable (dead upstream PubLayNet weights URL + Windows iopath cache-path bug), so VILA is invoked directly with a deterministic heuristic row-grouping `blocks` layer instead of the PubLayNet block model. This is not stock CoreRecipe. The full 30-PDF VILA run was not performed (CPU prediction ~10-20 s/page, estimated ~110 min); the subset table below compares all three parsers on the exact same 4 PDFs.

## Same-subset comparison (4 reference PDFs, identical SHA-256 inputs)

| parser | n_pdfs | n_ok | success | median_ms | p95_ms | median_sections | median_refs | prov_sec_split_acc_mean | prov_prec_mean | prov_rec_mean | prov_f1_mean | abstract_missing | authors_missing | refs_with_leak | schema_valid_all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pymupdf | 4 | 4 | 1.0 | 2627.7 | 3498.0 | 24.5 | 35.5 | 0.98 | 0.78 | 0.98 | 0.8681 | 0 | 0 | 0 | True |
| grobid | 4 | 4 | 1.0 | 6951.13 | 7739.44 | 23.5 | 37.5 | 0.8137 | 0.4854 | 0.8137 | 0.5853 | 0 | 0 | 0 | True |
| papermage_vila | 4 | 4 | 1.0 | 136058.87 | 173774.69 | 25.0 | 36.5 | 0.9074 | 0.6827 | 0.9074 | 0.7786 | 0 | 0 | 0 | True |

| file | pymupdf sec/refs | grobid sec/refs | papermage sec/refs | pymupdf acc* | grobid acc* | papermage acc* | sha match |
|---|---|---|---|---|---|---|---|
| Attention Is All You Need (Transformers).pdf | 25/40 | 24/41 | 25/40 | 1.0 | 0.9474 | 0.8947 | True |
| BART Denoising Sequence-to-Sequence Pre-training.pdf | 24/31 | 23/34 | 25/29 | None | None | None | True |
| PEGASUS Pre-training with Extracted Gap-sentences for Abstractive Summarization.pdf | 30/50 | 78/50 | 36/45 | 0.96 | 0.68 | 0.92 | True |
| SciBERT A Pretrained Language Model for Scientific Text.pdf | 18/22 | 15/30 | 21/33 | None | None | None | True |

## Per-paper (same input PDFs by SHA-256)

| file | pymupdf sec | grobid sec | pymupdf refs | grobid refs | pymupdf acc* | grobid acc* | sha match |
|---|---|---|---|---|---|---|---|
| Attention Is All You Need (Transformers).pdf | 25 | 24 | 40 | 41 | 1.0 | 0.9474 | True |
| BART Denoising Sequence-to-Sequence Pre-training.pdf | 24 | 23 | 31 | 34 | None | None | True |
| PEGASUS Pre-training with Extracted Gap-sentences for Abstractive Summarization.pdf | 30 | 78 | 50 | 50 | 0.96 | 0.68 | True |
| SciBERT A Pretrained Language Model for Scientific Text.pdf | 18 | 15 | 22 | 30 | None | None | True |
| 2601.04377.pdf | 22 | 32 | 77 | 86 | 1.0 | 0.8235 | True |
| 2601.07939.pdf | 15 | 15 | 42 | 42 | None | None | True |
| 2602.08709.pdf | 19 | 15 | 21 | 25 | 1.0 | 0.7778 | True |
| 2603.23849.pdf | 49 | 58 | 58 | 58 | 1.0 | 0.7872 | True |
| 2604.01452.pdf | 31 | 23 | 75 | 69 | None | None | True |
| 2604.03583.pdf | 16 | 14 | 34 | 36 | 1.0 | 0.9333 | True |
| 2604.22861.pdf | 78 | 36 | 83 | 61 | 0.98 | 0.42 | True |
| 2605.05546.pdf | 28 | 22 | 36 | 37 | None | None | True |
| 2606.05436.pdf | 22 | 21 | 25 | 25 | 1.0 | 0.875 | True |
| 2606.05494.pdf | 10 | 13 | 26 | 26 | None | None | True |
| 2606.10921.pdf | 18 | 12 | 54 | 41 | None | None | True |
| 2606.18381.pdf | 26 | 26 | 28 | 37 | 1.0 | 0.8235 | True |
| 2607.15829.pdf | 23 | 20 | 52 | 54 | 1.0 | 0.8667 | True |
| 2608.07250.pdf | 60 | 59 | 75 | 78 | 1.0 | 0.6923 | True |
| 2608.10047.pdf | 76 | 71 | 237 | 266 | 1.0 | 1.0 | True |
| 2608.11973.pdf | 13 | 13 | 13 | 13 | 1.0 | 0.6667 | True |
| 2608.14055.pdf | 26 | 18 | 59 | 59 | None | None | True |
| 2608.14626.pdf | 26 | 20 | 48 | 53 | 0.9565 | 0.6522 | True |
| 2608.26145.pdf | 29 | 18 | 28 | 26 | 0.8333 | 0.6667 | True |
| 2608.26150.pdf | 13 | 9 | 19 | 19 | 1.0 | 1.0 | True |
| 2609.05505.pdf | 23 | 14 | 43 | 43 | 0.9412 | 0.5882 | True |
| 2609.17291.pdf | 23 | 16 | 64 | 65 | 0.8571 | 0.6429 | True |
| 2609.19601.pdf | 35 | 31 | 52 | 52 | 0.9697 | 0.7879 | True |
| 2609.22248.pdf | 31 | 32 | 35 | 25 | 0.0 | 0.0 | True |
| 2610.09529.pdf | 12 | 9 | 22 | 23 | None | None | True |
| 2610.38267.pdf | 11 | 10 | 31 | 31 | 1.0 | 0.8889 | True |

\* provisional section-split accuracy vs PDF-outline gold; `None` = paper has no PDF outline.