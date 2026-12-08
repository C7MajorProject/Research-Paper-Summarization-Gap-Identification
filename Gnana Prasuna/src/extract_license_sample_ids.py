import csv
import json
import zipfile
from pathlib import Path

DATASETS = [
    {
        "name": "arXiv",
        "zip": "reference/arxiv-dataset.zip",
        "member": "arxiv-dataset/train.txt"
    },
    {
        "name": "PubMed",
        "zip": "reference/pubmed-dataset.zip",
        "member": "pubmed-dataset/train.txt"
    }
]

SAMPLE_SIZE = 5

OUTPUT = Path("reference/license_check_input.csv")


def extract_ids(dataset):

    records = []

    zip_path = Path(dataset["zip"])

    print(f"\nReading {dataset['name']} archive...")

    if not zip_path.exists():
        print("ERROR: Archive not found:", zip_path)
        return records

    with zipfile.ZipFile(zip_path, "r") as archive:

        with archive.open(dataset["member"]) as file:

            for line in file:

                if len(records) >= SAMPLE_SIZE:
                    break

                try:
                    data = json.loads(line.decode("utf-8"))

                    article_id = data.get("article_id")

                    if article_id:
                        records.append({
                            "article_id": str(article_id),
                            "dataset": dataset["name"]
                        })

                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue

    print("Article IDs extracted:", len(records))

    return records


def main():

    all_records = []

    for dataset in DATASETS:
        all_records.extend(extract_ids(dataset))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT, "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=["article_id", "dataset"]
        )

        writer.writeheader()
        writer.writerows(all_records)

    print("\nPILOT ARTICLE ID FILE CREATED")
    print("Total IDs:", len(all_records))
    print("Saved at:", OUTPUT)


if __name__ == "__main__":
    main()