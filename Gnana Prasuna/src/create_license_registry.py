import csv
from pathlib import Path

output_file = Path("reference/licence_registry.csv")
output_file.parent.mkdir(parents=True, exist_ok=True)

columns = [
    "article_id",
    "dataset",
    "paper_title",
    "licence_name",
    "licence_url",
    "verification_date",
    "intended_use",
    "status",
    "notes"
]

records = [
    {
        "article_id": "PMC3872579",
        "dataset": "PubMed",
        "paper_title": "First inspected PubMed sample",
        "licence_name": "CC BY-NC-SA 3.0",
        "licence_url": "https://creativecommons.org/licenses/by-nc-sa/3.0/",
        "verification_date": "2026-11-07",
        "intended_use": "Non-commercial research experiments",
        "status": "verified_allowed",
        "notes": "Attribution required. ShareAlike applies. Non-commercial use only. Confirm institutional compliance."
    },
    {
        "article_id": "1405.3379",
        "dataset": "arXiv",
        "paper_title": "Learning rates for the risk of kernel based quantile regression estimators in additive models",
        "licence_name": "arXiv non-exclusive distribution licence 1.0",
        "licence_url": "http://arxiv.org/licenses/nonexclusive-distrib/1.0/",
        "verification_date": "2026-11-07",
        "intended_use": "Non-commercial research experiments",
        "status": "excluded_unclear",
        "notes": "Licence grants distribution rights to arXiv, not general downstream reuse rights. Do not include full text in the experimental subset without permission."
    }
]

with open(output_file, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(records)

print("LICENCE REGISTRY CREATED")
print("File:", output_file)
print("Records:", len(records))
print("PubMed sample: recorded with licence conditions")
print("arXiv sample: excluded pending reuse permission")