import csv
from pathlib import Path

file_path = Path("reference/batch_license_results.csv")

updates = {
    "PMC3872579": {
        "license": "CC BY-NC-SA 3.0",
        "url": "https://creativecommons.org/licenses/by-nc-sa/3.0/",
        "evidence": (
            "Official PMC article copyright statement explicitly "
            "identifies CC BY-NC-SA 3.0 Unported."
        ),
    },
    "PMC5330001": {
        "license": "CC BY-NC-SA 3.0",
        "url": "https://creativecommons.org/licenses/by-nc-sa/3.0/",
        "evidence": (
            "Official PMC article copyright statement explicitly "
            "identifies Creative Commons Attribution-NonCommercial-"
            "ShareAlike 3.0."
        ),
    },
    "PMC4386667": {
        "license": "CC BY 3.0",
        "url": "https://creativecommons.org/licenses/by/3.0/",
        "evidence": (
            "Official PMC article copyright statement explicitly "
            "identifies Creative Commons Attribution 3.0."
        ),
    },
    "PMC4307954": {
        "license": "CC BY-NC-ND 3.0",
        "url": "https://creativecommons.org/licenses/by-nc-nd/3.0/",
        "evidence": (
            "Official PMC article copyright statement provides "
            "the CC BY-NC-ND 3.0 licence URL."
        ),
    },
}

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)
    columns = reader.fieldnames

for column in ["license_source_url", "license_evidence"]:
    if column not in columns:
        columns.append(column)

updated = 0

for row in rows:
    article_id = row.get("article_id", "").strip()

    if article_id not in updates:
        continue

    details = updates[article_id]

    row["license_classification"] = details["license"]
    row["license_source_url"] = (
        f"https://pmc.ncbi.nlm.nih.gov/articles/{article_id}/"
    )
    row["license_evidence"] = details["evidence"]
    row["reuse_conditions"] = (
        "See the article-specific licence URL for attribution, "
        "commercial-use, adaptation and redistribution conditions."
    )

    row["status"] = "pending_review"
    row["final_permission_decision"] = "not_determined"

    updated += 1

with open(file_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print("\nPUBMED ARTICLE EVIDENCE UPDATED")
print("=" * 55)
print("Records updated:", updated)
print("Official article URLs recorded.")
print("Licence evidence recorded.")
print("All records remain pending_review.")
print("File:", file_path)