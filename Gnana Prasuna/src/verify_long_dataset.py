
from datasets import load_dataset

DATASET_NAME = "armanc/scientific_papers"

configs = ["arxiv", "pubmed"]
splits = ["train", "validation", "test"]

for config in configs:
    print("\n" + "=" * 60)
    print(f"DATASET CONFIGURATION: {config.upper()}")
    print("=" * 60)

    for split in splits:
        print(f"\nChecking split: {split}")

        try:
            dataset = load_dataset(
                DATASET_NAME,
                config,
                split=split,
                streaming=True,
                trust_remote_code=True
            )

            paper = next(iter(dataset))

            print("Status: SUCCESS")
            print("Available columns:", list(paper.keys()))
            print("Article characters:", len(paper["article"]))
            print("Abstract characters:", len(paper["abstract"]))
            print("Section names preview:")
            print(paper["section_names"][:300])

        except StopIteration:
            print("Status: EMPTY - No records found.")

        except Exception as error:
            print("Status: FAILED")
            print("Error:", error)
