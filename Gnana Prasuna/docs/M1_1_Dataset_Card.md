# M1.1 – arXiv and PubMed Long-Summarization Dataset Card

## 1. Project Information

- **Project Title:** Research Paper Summarization and Gap Identification Using Transformers
- **Module:** M1.1 – Long-Summarization Dataset Protocol
- **Dataset Name:** Scientific Papers
- **Dataset Source:** Hugging Face Datasets
- **Hugging Face Dataset ID:** `armanc/scientific_papers`
- **Original Dataset Repository:** `armancohan/long-summarization`
- **Configurations:** arXiv and PubMed
- **Task:** Long-document scientific research-paper summarization

## 2. Dataset Purpose

The arXiv and PubMed datasets are selected to support long scientific research-paper summarization.

The full research article is used as the input, and its abstract is used as the reference summary for comparing generated summaries.

The arXiv configuration contains scientific research papers, including research in computer science, mathematics and related areas.

The PubMed configuration contains biomedical research papers.

Using both configurations will help us investigate summarization across different scientific domains.

## 3. Dataset Features and Columns

Both configurations contain the following three fields:

| Feature | Description | Project Usage |
|---|---|---|
| `article` | Full research article text | Input to the summarization models |
| `abstract` | Research paper abstract | Reference summary for evaluation |
| `section_names` | Research paper section titles | Understanding paper structure |

### Explanation of Important Fields

**Article:**
Contains the main research paper content. It will be processed and supplied to the Transformer summarization models.

**Abstract:**
Provides a concise description of the research problem, methodology and findings. It will serve as a reference summary.

**Section Names:**
Contains section titles such as Introduction, Methods, Results, Discussion and Conclusion. These can help us understand the structure of the research paper.

## 4. Dataset Configurations

### A. arXiv Configuration

- **Domain:** Scientific research, including computer science, mathematics and related fields.
- **Purpose:** Long scientific research-paper summarization.
- **Input:** Full research article.
- **Reference:** Research article abstract.

**Verification Results:**

| Split | Verification Status |
|---|---|
| Train | Successfully inspected |
| Validation | Successfully inspected |
| Test | Successfully inspected after retry |

### B. PubMed Configuration

- **Domain:** Biomedical and scientific research.
- **Purpose:** Long-document summarization and cross-domain evaluation.
- **Input:** Full biomedical research article.
- **Reference:** Research article abstract.

**Verification Results:**

| Split | Verification Status |
|---|---|
| Train | Successfully inspected |
| Validation | Successfully inspected |
| Test | Successfully inspected |

## 5. Published Dataset Split Sizes

The following are the published split counts for the two configurations.

| Dataset | Train | Validation | Test | Total |
|---|---:|---:|---:|---:|
| arXiv | 203,037 | 6,436 | 6,440 | 215,913 |
| PubMed | 119,924 | 6,633 | 6,658 | 133,215 |
| **Combined** | **322,961** | **13,069** | **13,098** | **349,128** |

**Important:** These are published dataset counts. Our current streaming verification retrieved only one sample from each configuration and split. We have not downloaded or processed all these records.

## 6. Dataset Split Strategy

The dataset provides three standard splits.

| Split | Purpose in Our Project |
|---|---|
| Train | Used for model training and learning summarization patterns |
| Validation | Used for model tuning and selecting appropriate configurations |
| Test | Used for final evaluation of summarization performance |

We will preserve the original split separation to prevent data leakage.

The final experimental sample sizes will be decided after dataset protocol finalization and resource assessment.

## 7. Dataset Inspection Methodology

**Development Environment:**

- Operating System: Windows 11
- Programming Language: Python
- Dataset Library: Hugging Face Datasets
- Library Version: 3.6.0
- Loading Method: Streaming
- Development Tool: Visual Studio Code
- Virtual Environment: `.venv`

**Verification Scripts:**

1. `src/inspect_arxiv.py`
2. `src/inspect_pubmed.py`
3. `src/inspect_scitldr.py`
4. `src/verify_long_dataset.py`
5. `src/retry_arxiv_test.py`

**Verification Procedure:**

1. Connected the Python project to Hugging Face Datasets.
2. Loaded the arXiv configuration.
3. Loaded the PubMed configuration.
4. Inspected sample records from both configurations.
5. Checked the train, validation and test splits.
6. Verified the availability of article, abstract and section_names fields.
7. Retried the arXiv test split after an initial file-reading error using a separate cache directory.

**Final Verification Result:**

All six configuration and split combinations successfully returned sample records.

| Dataset | Train | Validation | Test |
|---|---|---|---|
| arXiv | Success | Success | Success |
| PubMed | Success | Success | Success |

## 8. Planned Dataset Preprocessing

After finalizing the dataset protocol, we plan to perform the following preprocessing operations:

1. **Text Extraction:** Retrieve the article and abstract fields.
2. **Text Cleaning:** Remove unwanted characters, formatting issues and unnecessary text.
3. **Section Identification:** Identify important sections such as Introduction, Methodology, Results and Conclusion where available.
4. **Text Normalization:** Apply appropriate text normalization without removing meaningful scientific information.
5. **Long-Document Chunking:** Divide long research articles into manageable chunks according to model input limits.
6. **Tokenization:** Prepare the processed text using the appropriate tokenizer for each Transformer model.
7. **Dataset Preparation:** Prepare training, validation and testing inputs while preserving the original split separation.

## 9. Planned Model Implementation

The processed datasets will be used to implement and compare the following Transformer models:

| Model | Planned Usage |
|---|---|
| T5 | Abstractive scientific-paper summarization |
| PEGASUS | Abstractive scientific-paper summarization |
| BART | Abstractive scientific-paper summarization |

The models will be evaluated using:

- ROUGE-1
- ROUGE-2
- ROUGE-L
- BLEU

The evaluation will compare generated summaries with reference abstracts.

## 10. Limitations and Considerations

1. Research papers can contain very long text, which creates input-length limitations.
2. Article structures may differ across scientific domains.
3. Abstracts may not contain every important detail from the full article.
4. Long documents may require chunking or hierarchical summarization.
5. Scientific terminology and complex sentences can affect summary quality.
6. Dataset licensing and usage conditions must be verified before redistribution.
7. Streaming inspection does not mean that the complete dataset has been downloaded or preprocessed.
8. Summary evaluation using ROUGE and BLEU alone may not fully measure factual correctness and scientific usefulness.

## 11. Relevance to Research Gap Identification

The arXiv and PubMed datasets primarily support the long-document summarization component of our project.

The generated summaries will help identify important research information, including:

- Research problems
- Methodologies
- Main contributions
- Results and findings
- Limitations
- Future research directions

Potential research gaps will be investigated through limitation extraction, future-work analysis and comparison of multiple research papers.

The existence of a potential research gap will be supported by evidence from the relevant papers rather than inferred from a summary alone.

## 12. Current Completion Status

| Activity | Status |
|---|---|
| Python environment setup | Completed |
| Hugging Face Datasets installation | Completed |
| arXiv sample inspection | Completed |
| PubMed sample inspection | Completed |
| Train split verification | Completed |
| Validation split verification | Completed |
| Test split verification | Completed |
| Dataset split-count documentation | Prepared from published counts |
| M1.1 dataset card | Updated draft |
| Final sample-size selection | Pending |
| Dataset preprocessing | Pending |
| Tokenization and chunking | Pending |
| Model training | Pending |
| Model evaluation | Pending |

## 13. Next Steps

1. Finalize the M1.1 dataset protocol.
2. Decide experimental sample sizes for arXiv and PubMed.
3. Define the preprocessing and chunking strategy.
4. Prepare the processed dataset for Transformer models.
5. Proceed with the remaining M1 modules:
   - M1.2 – SciTLDR and Multi-XScience
   - M1.3 – BAGELS and LimitGen
   - M1.4 – Recent-paper test set and contamination control
   - M1.5 – Numeric targets

## 14. Conclusion

The initial inspection and sample verification of the arXiv and PubMed configurations of the Scientific Papers dataset have been successfully completed.

All six train, validation and test sample checks were successful. The verified dataset fields provide the necessary article text, reference abstracts and section information for the planned long-document summarization experiments.

The next phase will focus on finalizing the dataset protocol, selecting appropriate experimental sample sizes and preparing the data for T5, PEGASUS and BART-based summarization.

**Module Status: M1.1 – Initial Dataset Inspection and Verification Completed; Protocol Finalization in Progress.**
## Dataset Verification Report

**Dataset ID:** armanc/scientific_papers

**Verification date:** 06 November 2026

**Verification method:** Python Hugging Face Datasets library with streaming enabled.

### Verification results

| Configuration | Split | Sample records checked | Result |
|---|---|---:|---|
| arXiv | Train | 3 | PASS |
| arXiv | Validation | 3 | PASS |
| arXiv | Test | 3 | PASS |
| PubMed | Train | 3 | PASS |
| PubMed | Validation | 3 | PASS |
| PubMed | Test | 3 | PASS |

**Total sample records checked:** 18

### Required field verification

The following fields were successfully accessed in all six splits:

- article
- abstract
- section_names

All inspected records contained non-empty values for these fields.

### Technical result

- All six splits passed sample-access checks.
- No blocking dataset-access errors occurred.
- An unauthenticated Hugging Face warning appeared, but public dataset access succeeded.
- The verification used streaming and did not download the complete dataset.

### Remaining checks

- Confirm dataset and source-paper licensing terms.
- Finalize experimental sample sizes.
- Prepare a reproducible sample-selection manifest.

**Status:** Initial dataset accessibility and schema verification completed successfully.