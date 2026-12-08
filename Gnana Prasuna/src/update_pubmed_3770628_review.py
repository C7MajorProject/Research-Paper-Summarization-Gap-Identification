import csv
from pathlib import Path

file_path = Path("reference/batch_license_results.csv")

article_id = "PMC3770628"

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)
    columns = reader.fieldnames

new_columns = [
    "license_source_url",
    "license_evidence",
]

for column in new_columns:
    if column not in columns:
        columns.append(column)

updated = False

for row in rows:
    if row.get("article_id", "").strip() == article_id:

        row["license_classification"] = (
            "Dove non-commercial open-access terms "
            "(exact CC version not specified)"
        )

        row["reuse_conditions"] = (
            "Non-commercial reuse permitted with proper attribution. "
            "Confirm adaptation, text mining and model-training "
            "permissions against applicable publisher terms."
        )

        row["license_source_url"] = (
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC3770628/"
        )

        row["license_evidence"] = (
            "Article copyright statement: Open Access article which "
            "permits unrestricted noncommercial use, provided the "
            "original work is properly cited."
        )

        row["status"] = "pending_review"
        row["final_permission_decision"] = "not_determined"

        row["compatibility_notes"] = (
            "Article-specific non-commercial reuse statement located. "
            "Exact Creative Commons version and intended model-training "
            "permissions still require confirmation."
        )

        updated = True
        break

if not updated:
    print("ERROR: PMC3770628 not found.")
    raise SystemExit(1)

with open(file_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print("\nPMC3770628 LICENCE REVIEW UPDATED")
print("Article ID:", article_id)
print("Article-specific evidence recorded.")
print("Exact CC version: not confirmed.")
print("Status: pending_review")
print("File:", file_path)