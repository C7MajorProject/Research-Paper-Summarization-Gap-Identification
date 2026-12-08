import csv
from pathlib import Path
from collections import Counter

file_path = Path("reference/batch_license_results.csv")

if not file_path.exists():
    print("ERROR: Licence audit CSV not found.")
    raise SystemExit(1)

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)
    columns = reader.fieldnames

print("\nCOMPLETE DATASET LICENCE AUDIT")
print("=" * 65)

# 1. Total records
print("\nTOTAL RECORDS:", len(rows))

# 2. Dataset-wise counts
dataset_counts = Counter(
    row.get("dataset", "").strip()
    for row in rows
)

print("\nDATASET-WISE RECORDS")
for dataset, count in dataset_counts.items():
    print(f"{dataset}: {count}")

# 3. Status summary
status_counts = Counter(
    row.get("status", "").strip()
    for row in rows
)

print("\nLICENCE STATUS SUMMARY")
for status, count in status_counts.items():
    print(f"{status}: {count}")

# 4. Check duplicate article IDs
article_ids = [
    row.get("article_id", "").strip()
    for row in rows
]

duplicates = [
    article_id
    for article_id, count in Counter(article_ids).items()
    if article_id and count > 1
]

print("\nDUPLICATE ID CHECK")
if duplicates:
    print("Duplicates found:", duplicates)
else:
    print("No duplicate article IDs found.")

# 5. PubMed compatibility review
pubmed_rows = [
    row for row in rows
    if row.get("dataset", "").strip().lower() == "pubmed"
]

print("\nPUBMED COMPATIBILITY REVIEW")
print("PubMed records:", len(pubmed_rows))

for field in [
    "pdf_processing_review",
    "text_mining_review",
    "model_training_review",
    "original_text_redistribution_review",
    "modified_text_redistribution_review",
    "generated_summary_review",
]:
    completed = sum(
        1 for row in pubmed_rows
        if row.get(field, "").strip() == "requires_review"
    )
    print(f"{field}: {completed}/{len(pubmed_rows)}")

# 6. Final decision check
undetermined = sum(
    1 for row in rows
    if row.get("final_permission_decision", "").strip()
    == "not_determined"
)

print("\nFINAL DECISION CHECK")
print("Undetermined decisions:", undetermined)

print("\nCSV COLUMNS")
for column in columns:
    print("-", column)

print("\nAUDIT VERIFICATION COMPLETED.")
print("File:", file_path)