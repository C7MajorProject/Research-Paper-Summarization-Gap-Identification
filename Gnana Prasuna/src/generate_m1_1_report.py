import csv
from pathlib import Path
from collections import Counter
from datetime import date

project = Path(".")

csv_file = project / "reference" / "batch_license_results.csv"
output_file = project / "reference" / "M1_1_DATASET_AND_LICENSING_REPORT.md"

if not csv_file.exists():
    print("ERROR: Licence registry not found.")
    raise SystemExit(1)

with open(csv_file, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)

dataset_counts = Counter(
    row.get("dataset", "").strip()
    for row in rows
)

status_counts = Counter(
    row.get("status", "").strip()
    for row in rows
)

lines = []

def add(text=""):
    lines.append(text)

add("# M1.1 - DATASET AND LICENSING AUDIT REPORT")
add()
add(f"**Report date:** {date.today().isoformat()}")
add()
add("## 1. Project information")
add()
add("**Project:** Research Paper Summarization and Gap Identification Using Transformers")
add()
add("**Planned models:** T5, PEGASUS and BART")
add()
add("## 2. Dataset sources")
add()
add("### arXiv")
add()
add("- Hugging Face dataset: `armanc/scientific_papers`")
add("- Configuration: `arxiv`")
add("- Original source repository: `armancohan/long-summarization`")
add("- Original archive: `reference/arxiv-dataset.zip`")
add("- Archive integrity check: passed")
add("- Original fields: article_id, article_text, abstract_text, labels, section_names, sections")
add()
add("### PubMed")
add()
add("- Hugging Face dataset: `armanc/scientific_papers`")
add("- Configuration: `pubmed`")
add("- Original archive: `reference/pubmed-dataset.zip`")
add("- Original archive size: approximately 880 MB")
add("- Original fields: article_id, article_text, abstract_text, labels, section_names, sections")
add()
add("## 3. Published dataset split counts")
add()
add("| Dataset | Train | Validation | Test | Total |")
add("|---|---:|---:|---:|---:|")
add("| arXiv | 203,037 | 6,436 | 6,440 | 215,913 |")
add("| PubMed | 119,924 | 6,633 | 6,658 | 133,215 |")
add("| **Total** | **322,961** | **13,069** | **13,098** | **349,128** |")
add()
add("Note: These are published split counts, not a count of individually licence-verified records.")
add()
add("## 4. Dataset verification")
add()
add("- Six Hugging Face splits sampled and schema-checked successfully.")
add("- Three records sampled per split.")
add("- Original article identifiers recovered from original archives.")
add("- Original arXiv and PubMed archives inspected.")
add("- No identifier field exposed in the converted Hugging Face records.")
add()
add("## 5. Pilot licence audit")
add()
add(f"- Total pilot records: {len(rows)}")
add(f"- arXiv records: {dataset_counts.get('arXiv', 0)}")
add(f"- PubMed records: {dataset_counts.get('PubMed', 0)}")
add()
add("| Status | Records |")
add("|---|---:|")

for status, count in sorted(status_counts.items()):
    add(f"| {status} | {count} |")

add()
add("### Article-wise results")
add()
add("| Article ID | Dataset | Licence classification | Status |")
add("|---|---|---|---|")

for row in rows:
    add(
        f"| {row.get('article_id', '')} "
        f"| {row.get('dataset', '')} "
        f"| {row.get('license_classification', 'Not classified')} "
        f"| {row.get('status', '')} |"
    )

add()
add("## 6. Licensing limitations")
add()
add("- The Hugging Face dataset card reports an unknown licence.")
add("- The repository code licence does not automatically license the research-paper contents.")
add("- arXiv articles may have different article-specific licences.")
add("- PubMed Central articles have article-specific copyright and reuse conditions.")
add("- Open access does not automatically mean unrestricted redistribution.")
add("- Model training and text mining permissions require separate assessment.")
add("- The pilot audit covers only ten articles, not the entire dataset.")
add()
add("## 7. Current experimental-subset decision")
add()
add("- Three arXiv records: excluded from the proposed subset pending clarification of reuse permissions.")
add("- Two arXiv records: pending review.")
add("- Five PubMed records: pending project-use compatibility review.")
add("- No article has been finally approved for the experimental subset by this pilot audit.")
add()
add("## 8. Next activities")
add()
add("1. Complete article-specific licence and permission checks.")
add("2. Decide which records can be used for the intended research activities.")
add("3. Build a separate permission-verified experimental subset.")
add("4. Inspect Multi-XScience, BAGELS and LimitGen.")
add("5. Prepare the recent-paper test set and contamination-control procedure.")
add("6. Establish numeric evaluation targets for T5, PEGASUS and BART.")
add()
add("## 9. Conclusion")
add()
add(
    "The initial M1.1 dataset inspection and ten-record pilot licensing "
    "audit have been completed. Dataset structures, original identifiers, "
    "archive integrity and article-specific licence evidence have been "
    "investigated. Final experimental-subset selection remains subject "
    "to permission and compatibility review."
)

output_file.parent.mkdir(parents=True, exist_ok=True)
output_file.write_text("\n".join(lines), encoding="utf-8")

print("\nM1.1 CONSOLIDATED REPORT GENERATED")
print("=" * 55)
print("Total pilot records:", len(rows))
print("arXiv:", dataset_counts.get("arXiv", 0))
print("PubMed:", dataset_counts.get("PubMed", 0))
print("Report:", output_file)
print("Final permission decisions: pending")
print("Report generation completed.")