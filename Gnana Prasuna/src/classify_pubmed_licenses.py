import csv
from pathlib import Path

file_path = Path("reference/batch_license_results.csv")

classifications = {
    "PMC3872579": {
        "license_classification": "CC BY-NC-SA 3.0",
        "reuse_conditions": (
            "Attribution required; non-commercial use; "
            "distributed adaptations must use the same licence."
        ),
    },
    "PMC3770628": {
        "license_classification": "Dove non-commercial terms; likely CC BY-NC 3.0",
        "reuse_conditions": (
            "Non-commercial reuse with attribution. "
            "Confirm the exact applicable publisher terms."
        ),
    },
    "PMC5330001": {
        "license_classification": "CC BY-NC-SA 3.0",
        "reuse_conditions": (
            "Attribution required; non-commercial use; "
            "distributed adaptations must use the same licence."
        ),
    },
    "PMC4386667": {
        "license_classification": "CC BY 3.0",
        "reuse_conditions": (
            "Attribution required; adaptations and reuse permitted "
            "subject to licence conditions."
        ),
    },
    "PMC4307954": {
        "license_classification": "CC BY-NC-ND 3.0",
        "reuse_conditions": (
            "Attribution required; non-commercial use; "
            "do not distribute modified versions under this licence."
        ),
    },
}

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)
    columns = reader.fieldnames

new_columns = [
    "license_classification",
    "reuse_conditions",
]

for column in new_columns:
    if column not in columns:
        columns.append(column)

updated = 0

for row in rows:
    article_id = row.get("article_id", "").strip()

    if article_id in classifications:
        details = classifications[article_id]

        row["license_classification"] = details[
            "license_classification"
        ]
        row["reuse_conditions"] = details["reuse_conditions"]

        # Keep approval pending until intended-use review.
        row["status"] = "pending_review"

        updated += 1

with open(file_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print("\nPUBMED LICENCE CLASSIFICATION")
print("=" * 55)
print("Records classified:", updated)
print("All five records remain pending_review.")
print("Original rights statements preserved.")
print("File:", file_path)