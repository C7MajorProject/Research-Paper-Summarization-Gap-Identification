from pathlib import Path
from datetime import date

report = """
# M1.3 FINAL DATASET SELECTION MATRIX

Project: Research Paper Summarization and Gap Identification Using Transformers

## 1. Selected Candidate Datasets

| Dataset | Component | Records / Structure | Project Module |
|---|---|---|---|
| BAGELS | ACL 2023 | 3,012 inspected JSON files | Author limitation extraction |
| BAGELS | ACL 2024 | 2,727 JSON files | Author limitation extraction |
| BAGELS | NeurIPS 2021-2022 | 7,069 JSON files across two folders | Author and reviewer limitation analysis |
| LimitGen | Synthetic | 1,000 category records | Limitation identification and classification |
| LimitGen | Human | 1,000 papers | Human-review limitation analysis |

Note: BAGELS counts are repository JSON-file counts, not
confirmed unique-paper counts. The ACL 2023 README reports
3,013 papers, while the inspected folders contain 3,012 files.

## 2. Project Module Mapping

### Module 1: Paper Text Preprocessing
Candidate: LimitGen Human paper JSONL and BAGELS full-text records.

Tasks:
- Extract paper sections.
- Clean text.
- Remove parsing artefacts.
- Preserve meaningful headings and paragraphs.

### Module 2: Limitation Extraction
Candidates:
- BAGELS ACL author limitations.
- BAGELS NeurIPS author limitations.
- LimitGen Human annotations.

Tasks:
- Identify limitation-related passages.
- Extract relevant sentences.
- Preserve evidence and source.

### Module 3: Limitation Classification
Candidates:
- LimitGen synthetic categories.
- LimitGen Human categorized annotations.

Tasks:
- Methodology.
- Experimental design.
- Result analysis.
- Literature review.
- Other relevant limitation categories.

### Module 4: Multi-Paper Comparison
Candidates:
- Clean, permission-approved papers from BAGELS and LimitGen.

Tasks:
- Compare methods and limitations.
- Identify repeated limitations.
- Detect underexplored research areas.
- Generate potential research gaps with evidence.

### Module 5: Evaluation
Candidates:
- Verified human and synthetic annotations.

Possible measures:
- Precision, Recall and F1 for classification.
- ROUGE and BERTScore for text overlap and semantic similarity.
- Human evaluation for factual correctness and evidence support.

## 3. Licensing Gate

| Dataset component | Current status |
|---|---|
| BAGELS ACL paper text | Pending |
| BAGELS NeurIPS paper text | Pending |
| BAGELS reviewer comments | Pending |
| LimitGen synthetic records | Pending confirmation |
| LimitGen Human paper text | Pending |
| LimitGen Human reviewer comments | Pending |

No component is approved for unrestricted training,
evaluation or redistribution at this stage.

## 4. Selection Decision

All five components are retained as candidate sources
for further research and permission verification.

Actual experimental selection must occur only after
the relevant licence and reuse conditions are established.

## 5. Pending Tasks

1. Complete M1.3 licensing and permission verification.
2. Identify a permission-approved experimental subset.
3. Check duplicate papers and annotation quality.
4. Prepare M1.4 recent-paper test set.
5. Establish contamination-control procedures.
6. Finalize M1.5 numeric evaluation targets.

## 6. Conclusion

BAGELS and LimitGen provide complementary candidate
resources for limitation extraction, classification,
and human-review-based analysis.

Neither dataset directly establishes cross-paper
research-gap ground truth. The proposed system must
infer potential gaps by comparing multiple papers
and presenting supporting evidence.

Report generated: """ + str(date.today()) + "\n"

output = Path("reference/M1_3_DATASET_SELECTION_MATRIX.md")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(report, encoding="utf-8")

print("=" * 65)
print("M1.3 DATASET SELECTION MATRIX GENERATED")
print("=" * 65)
print("Output:", output)
print("Size:", output.stat().st_size, "bytes")
print("Status: Candidate selection documented.")
print("Licence approval: Still pending.")