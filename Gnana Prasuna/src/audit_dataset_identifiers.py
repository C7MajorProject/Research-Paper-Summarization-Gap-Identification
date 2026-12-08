
from datasets import load_dataset

DATASET_ID = "armanc/scientific_papers"

CONFIGURATIONS = ["arxiv", "pubmed"]
SPLITS = ["train", "validation", "test"]

# Common names used for paper identifiers and licence metadata.
IDENTIFIER_FIELDS = [
    "id",
    "paper_id",
    "arxiv_id",
    "arxiv",
    "doi",
    "pmid",
    "pmc_id",
    "pmcid",
    "article_id",
    "license",
    "licence",
    "license_url",
    "licence_url",
    "copyright"
]


def audit_dataset(config, split):
    print("\n" + "=" * 60)
    print(f"DATASET: {config.upper()} | SPLIT: {split.upper()}")
    print("=" * 60)

    try:
        dataset = load_dataset(
            DATASET_ID,
            config,
            split=split,
            streaming=True
        )

        # Read only one record.
        record = next(iter(dataset))

        fields = list(record.keys())

        print("\nAvailable fields:")
        for field in fields:
            print("-", field)

        print("\nIdentifier/licence field check:")

        found = []

        for field in IDENTIFIER_FIELDS:
            if field in fields:
                found.append(field)
                print(f"FOUND: {field}")
            else:
                print(f"NOT FOUND: {field}")

        if found:
            print("\nPotential metadata fields:", found)
        else:
            print("\nNO PAPER IDENTIFIER OR LICENCE FIELDS FOUND.")

        print("\nArticle characters:", len(record.get("article", "")))
        print("Abstract characters:", len(record.get("abstract", "")))

        return fields

    except Exception as error:
        print("\nAUDIT FAILED")
        print("Error:", type(error).__name__, error)
        return None


def main():
    print("SCIENTIFIC PAPERS IDENTIFIER AND LICENCE AUDIT")
    print("Dataset:", DATASET_ID)

    for config in CONFIGURATIONS:
        for split in SPLITS:
            audit_dataset(config, split)

    print("\n" + "#" * 60)
    print("IDENTIFIER AUDIT COMPLETED")
    print("#" * 60)


if __name__ == "__main__":
    main()
