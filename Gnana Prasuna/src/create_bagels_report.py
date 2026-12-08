from pathlib import Path
from datetime import date

report = """
# BAGELS DATASET INSPECTION AND VALIDATION REPORT

## 1. Dataset Information

Dataset Name: BAGELS
Hugging Face ID:
IbrahimAlAzhar/limitation-generation-dataset-bagels

Purpose:
Limitation identification and limitation-related text analysis
in scientific research papers.

## 2. Repository Structure

Total repository files: 13,988
JSON files: 13,986

Folders:
- ACL_23_no_limitation
- ACL_23_with_limitation
- ACL_24_no_limitation
- ACL_24_with_limitation
- NeurIPS_with_cited
- Neurips_21_22_Limitation_OpenReview
- Neurips_21_22_no_openreview
- peerj_json_files

## 3. JSON Record Distribution

| Folder | JSON records |
|---|---:|
| ACL_23_no_limitation | 455 |
| ACL_23_with_limitation | 2,557 |
| ACL_24_no_limitation | 287 |
| ACL_24_with_limitation | 2,440 |
| NeurIPS_with_cited | 404 |
| Neurips_21_22_Limitation_OpenReview | 2,830 |
| Neurips_21_22_no_openreview | 4,239 |
| peerj_json_files | 774 |
| Total | 13,986 |

These are JSON file counts, not confirmed unique-paper counts.

## 4. Important Record Fields

Fields observed include:
- Title
- abstractText
- Limitation
- Reviewer Comment
- Reviewer Summary
- Introduction
- Related Work
- Results / Evaluation
- Conclusion
- Cited in
- Cited By

## 5. Sample Annotation Quality Validation

A pilot inspection of 30 records was conducted:
10 records from each of three priority folders.

| Measure | ACL 2023 | ACL 2024 | NeurIPS |
|---|---:|---:|---:|
| Records inspected | 10 | 10 | 10 |
| Abstract present | 10 | 10 | 10 |
| Limitation present | 4 | 7 | 9 |
| Conclusion present | 9 | 10 | 8 |
| Reviewer comments present | 0 | 0 | 10 |
| Unique non-empty limitation texts | 4 | 7 | 9 |

Overall:
- Records inspected: 30
- Abstracts present: 30
- Records with non-empty limitation fields: 20
- Conclusions present: 27
- Records with reviewer comments: 10
- Limitation presence in pilot: 66.7%

Important:
This is a 30-record pilot inspection, not a complete
quality validation of all BAGELS records.

## 6. Quality Observations

1. Some records in folders named with_limitation have empty
   limitation fields.
2. Some limitation fields contain questionnaire responses,
   generic statements, or potentially irrelevant text.
3. NeurIPS OpenReview records provide reviewer comments
   alongside limitation-related information.
4. Annotation cleaning and relevance filtering are required.
5. Duplicate checking across the dataset remains pending.

## 7. Relevance to Our Project

Project:
Research Paper Summarization and Gap Identification Using Transformers

BAGELS can support:
- Limitation extraction
- Limitation identification
- Limitation classification
- Evidence collection for research-paper comparison
- Potential research-gap analysis

BAGELS does not directly provide verified ground-truth
labels for cross-paper research gaps.

Our system will need to compare limitations across multiple
papers and infer potential research gaps with supporting evidence.

## 8. Licensing Status

The dataset licence requires further verification.
Do not assume that the dataset is approved for model training,
redistribution, or other intended uses until its terms are reviewed.

## 9. Pending Work

- Full annotation-quality validation
- Duplicate detection
- Limitation text cleaning
- Licence and reuse verification
- Selection of a permitted experimental subset

## 10. Conclusion

BAGELS is a promising candidate dataset for the limitation
identification component of our research project.

The pilot inspection confirms that limitation text is present
in many sampled records, but annotation noise and empty fields
must be handled before experimental use.

Report generated: """ + str(date.today()) + "\n"

output = Path("reference/BAGELS_INSPECTION_REPORT.md")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(report, encoding="utf-8")

print("=" * 65)
print("BAGELS INSPECTION REPORT GENERATED")
print("=" * 65)
print("Output file:", output)
print("Report size:", output.stat().st_size, "bytes")
print("Report generation completed successfully.")