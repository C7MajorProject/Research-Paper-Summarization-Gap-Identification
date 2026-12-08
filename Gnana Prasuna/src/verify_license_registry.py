import csv
from pathlib import Path

file_path = Path("reference/licence_registry.csv")

if not file_path.exists():
    print("ERROR: Licence registry not found.")
    raise SystemExit

with open(file_path, "r", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    records = list(reader)

print("LICENCE REGISTRY VERIFICATION")
print("=" * 45)

print("Total records:", len(records))

for record in records:
    print("\nArticle ID:", record["article_id"])
    print("Dataset:", record["dataset"])
    print("Licence:", record["licence_name"])
    print("Status:", record["status"])

print("\nRegistry verification completed.")