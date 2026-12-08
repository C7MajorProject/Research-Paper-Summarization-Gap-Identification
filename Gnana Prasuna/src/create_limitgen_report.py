import os

OUTPUT_DIR = "reference"
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "LIMITGEN_INSPECTION_REPORT.md"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

report = r"""
# LIMITGEN DATASET INSPECTION REPORT

## 1. Dataset Information

- Dataset Name: LimitGen
- Hugging Face Dataset ID: yale-nlp/LimitGen
- Hugging Face URL: https://huggingface.co/datasets/yale-nlp/LimitGen
- Project: Research Paper Summarization and Gap Identification Using Transformers
- Purpose: Research limitation identification and classification.

## 2. Repository Structure Inspection

Total repository files: 2,014

| File Type | Count |
|---|---:|
| JSON | 1,012 |
| JSONL | 1,000 |
| Python | 1 |
| Markdown | 1 |
| Total | 2,014 |

Main folders:

| Folder | Files |
|---|---:|
| syn | 1,011 |
| human | 1,001 |
| Root files | 2 |

## 3. Synthetic Dataset Inspection

Synthetic category files inspected: 11

| Category | Records | Non-empty ground truth |
|---|---:|---:|
| Ablation | 62 | 62 |
| Analysis | 125 | 125 |
| Baseline | 63 | 63 |
| Citation | 84 | 84 |
| Data | 125 | 125 |
| Dataset | 62 | 62 |
| Description | 83 | 83 |
| Inappropriate | 125 | 125 |
| Metric | 125 | 125 |
| Replace | 63 | 63 |
| Review | 83 | 83 |
| **Total** | **1,000** | **1,000** |

Unique paper IDs across synthetic categories: 442.

Important: Category records are not equivalent to unique papers. A paper can occur in multiple categories.

### Synthetic record structure

Each inspected record contains:

- element
- ground_truth

The element describes a research component or objective.
The ground_truth field describes a missing or insufficient research aspect.

Example:

Element:
Determine the optimal document ID injection strategy and its impact on knowledge attribution and overall model performance.

Ground truth:
The paper does not include an ablation study to determine the optimal document ID injection strategy or its impact on knowledge attribution and overall model performance.

## 4. Human-Classified Limitation Dataset

Total classified papers: 1,000.

Category-wise annotation counts:

| Limitation Category | Papers with annotations | Comments |
|---|---:|---:|
| Experimental design | 857 | 2,134 |
| Literature review | 629 | 1,034 |
| Methodology | 756 | 1,430 |
| Result analysis | 708 | 1,448 |
| **Total comments** | - | **6,046** |

Additional results:

- Papers with at least one non-empty limitation: 997.
- Papers without non-empty limitations: 3.
- Total non-empty limitation comments: 6,046.

Category paper counts overlap. Therefore, they must not be added to calculate unique papers.

### Human annotation structure

Each classified paper record contains:

- title
- limitations
- abstract

The limitations field contains category-wise reviewer comments.

## 5. Human Paper File Structure

Total human paper JSONL files: 1,000.

Each JSONL record contains:

- page
- text
- type

Observed text types include:

- Paragraph
- Header
- Title
- Section
- List
- Equation
- Caption
- Table
- Bibliography

## 6. Paper-to-Annotation Mapping Verification

Mapping verification results:

| Verification | Count |
|---|---:|
| Human paper JSONL files | 1,000 |
| Classified paper IDs | 1,000 |
| Matching IDs | 1,000 |
| Annotation IDs without matching files | 0 |
| Paper files without matching annotations | 0 |

Result: All 1,000 paper files matched their corresponding annotation IDs.

## 7. Detailed Single-Paper Inspection

Sample Paper ID: 04RGjODVj3

Title:
From Rest to Action: Adaptive Weight Generation for Motor Imagery Classification from Resting-State EEG Using Hypernetworks

| Property | Result |
|---|---:|
| JSONL records | 116 |
| Pages | 10 |
| Total text characters | 35,612 |
| Paragraphs | 51 |
| Headers | 10 |
| Titles | 1 |
| Sections | 22 |
| Lists | 2 |
| Equations | 2 |
| Captions | 8 |
| Tables | 9 |
| Bibliography records | 11 |

Human annotations for this sample:

| Category | Comments |
|---|---:|
| Methodology | 2 |
| Experimental design | 3 |
| Result analysis | 2 |
| Literature review | 1 |
| **Total** | **8** |

Examples of observed limitations:

1. The proposed combination of HyperNetworks and EEGNet may lack substantial innovation.
2. More comprehensive evaluation on additional datasets is suggested.
3. Performance improvements are not consistent across multiple datasets.
4. Comparisons with existing state-of-the-art methods addressing subject variability are missing.

## 8. Relevance to Our Project

LimitGen can support the limitation identification and classification module.

Potential uses:

1. Extract limitation-related information from scientific papers.
2. Classify limitations into methodology, experimental design, result analysis and literature review.
3. Compare model-generated limitations with human annotations.
4. Evaluate limitation extraction and classification performance.
5. Use limitations from multiple papers as evidence for potential research-gap identification.

Important distinction:

LimitGen provides limitation annotations. It does not directly provide ground-truth labels for research gaps discovered through cross-paper comparison. Our project must evaluate that module separately.

## 9. Preprocessing Considerations

The inspected paper contains page-layout artefacts and multiple document element types.

Potential preprocessing tasks:

- Remove page numbers and repeated headers.
- Preserve meaningful section headings.
- Process paragraph text.
- Handle tables, equations and captions carefully.
- Exclude or separately process bibliography content.
- Avoid removing meaningful scientific information.

## 10. Licensing and Reuse Status

The dataset's licence and the permitted uses of its paper text and annotations have not yet been independently verified in this inspection.

Therefore:

- Do not assume permission for model training.
- Do not assume permission for redistribution.
- Verify the dataset card and original paper/data terms.
- Record any restrictions before selecting records for experiments.

Status: PENDING LICENCE REVIEW.

## 11. Inspection Summary

| Inspection | Result |
|---|---|
| Repository structure | Completed |
| Synthetic categories | Completed |
| Synthetic ground truth | 1,000 non-empty records |
| Human annotations | 1,000 papers |
| Human limitation comments | 6,046 |
| Paper-to-annotation mapping | 1,000/1,000 matched |
| Detailed paper inspection | Completed |
| Licence verification | Pending |

## 12. Conclusion

LimitGen is a useful candidate dataset for the limitation identification and classification component of the Research Paper Summarization and Gap Identification Using Transformers project.

It provides synthetic ground-truth annotations, human-classified reviewer limitations, and corresponding structured paper text.

The inspection confirms that all 1,000 human paper files match the 1,000 classified annotation IDs.

However, licence verification and suitability for the intended training and evaluation uses must be completed before the dataset is approved for experimentation.
"""

with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
    file.write(report.strip() + "\n")

print("=" * 75)
print("LIMITGEN INSPECTION REPORT GENERATED")
print("=" * 75)
print("Output file:", OUTPUT_FILE)
print("Report size:", os.path.getsize(OUTPUT_FILE), "bytes")
print("Report generation completed successfully.")