import csv
from pathlib import Path

file_path = Path("reference/batch_license_results.csv")

if not file_path.exists():
    print("ERROR: Licence results CSV not found.")
    raise SystemExit(1)

with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    rows = list(reader)

pubmed_rows = [
    row for row in rows
    if row.get("dataset", "").strip().lower() == "pubmed"
]

print("\nPUBMED ARTICLE LICENCE REVIEW")
print("=" * 70)

if not pubmed_rows:
    print("No PubMed records found. Check the dataset column.")
    raise SystemExit(0)

for number, row in enumerate(pubmed_rows, start=1):
    print(f"\nRECORD {number}")
    print("-" * 70)

    for column, value in row.items():
        print(f"{column}: {value}")

print("\n" + "=" * 70)
print(f"Total PubMed records: {len(pubmed_rows)}")
print("Inspection completed.")