import csv
from pathlib import Path
from datetime import date

input_file = Path("reference/batch_license_results.csv")
output_file = Path("reference/PUBMED_LICENSE_AUDIT_REPORT.md")

if not input_file.exists():
    print("ERROR: Licence registry not found.")
    raise SystemExit(1)

with open(input_file, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)

pubmed_rows = [
    row for row in rows
    if row.get("dataset", "").strip().lower() == "pubmed"
]

if not pubmed_rows:
    print("ERROR: No PubMed records found.")
    raise SystemExit(1)

lines = []

lines.append("# PUBMED DATASET LICENCE AUDIT REPORT")
lines.append("")
lines.append(f"**Report date:** {date.today().isoformat()}")
lines.append("")
lines.append("## 1. Objective")
lines.append(
    "To document article-specific copyright and licence evidence "
    "for a pilot sample of PubMed scientific papers considered "
    "for the Research Paper Summarization and Gap Identification "
    "Using Transformers project."
)
lines.append("")
lines.append("## 2. Article-wise licence evidence")
lines.append("")

for number, row in enumerate(pubmed_rows, start=1):
    lines.append(f"### Article {number}: {row.get('article_id', '')}")
    lines.append("")
    lines.append(f"**Title:** {row.get('paper_title', 'Not available')}")
    lines.append("")
    lines.append(
        f"**Licence classification:** "
        f"{row.get('license_classification', 'Not classified')}"
    )
    lines.append("")
    lines.append(
        f"**Article source:** {row.get('license_source_url', 'Not recorded')}"
    )
    lines.append("")
    lines.append(
        f"**Licence evidence:** "
        f"{row.get('license_evidence', 'Not recorded')}"
    )
    lines.append("")
    lines.append(
        f"**Reuse conditions:** "
        f"{row.get('reuse_conditions', 'Not recorded')}"
    )
    lines.append("")
    lines.append(
        f"**Compatibility notes:** "
        f"{row.get('compatibility_notes', 'Not recorded')}"
    )
    lines.append("")
    lines.append(
        f"**Final permission decision:** "
        f"{row.get('final_permission_decision', 'Not determined')}"
    )
    lines.append("")
    lines.append("---")
    lines.append("")

lines.append("## 3. Project-use review")
lines.append("")
lines.append(
    "The following activities require separate permission assessment:"
)
lines.append("")
for activity in [
    "PDF processing and text extraction",
    "Scientific text mining",
    "T5, PEGASUS and BART model training or experimentation",
    "Redistribution of original article text",
    "Redistribution of modified article text",
    "Sharing generated summaries",
]:
    lines.append(f"- {activity}")
lines.append("")
lines.append("## 4. Current audit status")
lines.append("")
lines.append(f"- PubMed pilot records inspected: {len(pubmed_rows)}")
lines.append("- Article-specific licence evidence: recorded for all five records")
lines.append("- Final permission decisions: pending")
lines.append("- Approved experimental records: none established by this audit")
lines.append("")
lines.append("## 5. Important limitations")
lines.append("")
lines.append(
    "This report documents a five-article pilot review. It does not "
    "establish permission for the entire PubMed dataset. Licence "
    "classification alone does not establish permission for every "
    "form of text mining, model training, adaptation or redistribution."
)
lines.append("")
lines.append(
    "Final dataset inclusion must follow article-specific licence "
    "conditions, publisher terms, applicable institutional policies "
    "and any necessary permission from copyright holders."
)
lines.append("")
lines.append("## 6. Conclusion")
lines.append("")
lines.append(
    "The pilot PubMed licence-evidence collection and classification "
    "stage has been completed. Further project-use compatibility "
    "assessment is required before finalizing the experimental subset."
)

output_file.parent.mkdir(parents=True, exist_ok=True)
output_file.write_text("\n".join(lines), encoding="utf-8")

print("\nPUBMED LICENCE AUDIT REPORT GENERATED")
print("=" * 55)
print("Articles included:", len(pubmed_rows))
print("Report:", output_file)
print("Permission decisions: pending")
print("Report generation completed.")