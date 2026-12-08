import csv
from pathlib import Path

file_path = Path("reference/batch_license_results.csv")

updates = {
    "nlin0608019": {
        "licence": "https://arxiv.org/licenses/assumed-1991-2003/license.html",
        "notes": (
            "Official abstract page links to assumed 1991-2003 licence. "
            "Paper submitted in 2006, so applicability is unclear. "
            "Manual confirmation required."
        )
    },
    "hep-ph0605279": {
        "licence": "https://arxiv.org/licenses/assumed-1991-2003/license.html",
        "notes": (
            "Official abstract page links to assumed 1991-2003 licence. "
            "Paper submitted in 2006, so applicability is unclear. "
            "Manual confirmation required."
        )
    }
}

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)
    columns = reader.fieldnames

for row in rows:
    article_id = row["article_id"]

    if article_id in updates:
        row["licence_or_rights"] = updates[article_id]["licence"]
        row["status"] = "pending_review"
        row["notes"] = updates[article_id]["notes"]

with open(file_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print("LEGACY ARXIV REVIEW UPDATED")
print("Records updated: 2")
print("Both articles remain pending_review.")
print("File:", file_path)