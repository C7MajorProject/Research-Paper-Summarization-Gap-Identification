import csv
from pathlib import Path

file_path = Path("reference/batch_license_results.csv")

if not file_path.exists():
    print("ERROR: Licence results file not found.")
    raise SystemExit(1)

review_notes = {
    "PMC3872579": (
        "Check non-commercial research conditions and ShareAlike "
        "requirements. Confirm text mining and model-training use."
    ),
    "PMC3770628": (
        "Confirm exact Dove Medical Press terms, including "
        "text mining, model training and adaptations."
    ),
    "PMC5330001": (
        "Check non-commercial research conditions and ShareAlike "
        "requirements. Confirm text mining and model-training use."
    ),
    "PMC4386667": (
        "Check attribution requirements and any third-party "
        "material excluded from the article licence."
    ),
    "PMC4307954": (
        "Check whether internal computational processing is allowed. "
        "Do not redistribute modified versions without permission."
    ),
}

new_columns = [
    "pdf_processing_review",
    "text_mining_review",
    "model_training_review",
    "original_text_redistribution_review",
    "modified_text_redistribution_review",
    "generated_summary_review",
    "compatibility_notes",
    "final_permission_decision",
]

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)
    columns = reader.fieldnames

for column in new_columns:
    if column not in columns:
        columns.append(column)

updated = 0

for row in rows:
    article_id = row.get("article_id", "").strip()

    if article_id not in review_notes:
        continue

    # Do not assume that the licence automatically
    # permits every project activity.
    row["pdf_processing_review"] = "requires_review"
    row["text_mining_review"] = "requires_review"
    row["model_training_review"] = "requires_review"
    row["original_text_redistribution_review"] = "requires_review"
    row["modified_text_redistribution_review"] = "requires_review"
    row["generated_summary_review"] = "requires_review"

    row["compatibility_notes"] = review_notes[article_id]
    row["final_permission_decision"] = "not_determined"

    row["status"] = "pending_review"
    updated += 1

with open(file_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print("\nPUBMED PROJECT-USE COMPATIBILITY REVIEW")
print("=" * 60)
print("Records updated:", updated)
print("Use-case reviews marked requires_review.")
print("Final permission decisions remain not_determined.")
print("File:", file_path)