
from datasets import load_dataset
from itertools import islice
import hashlib

DATASET_ID = "armanc/scientific_papers"

CONFIGURATIONS = ["arxiv", "pubmed"]

SPLITS = ["train", "validation", "test"]

REQUIRED_FIELDS = ["article", "abstract", "section_names"]

EXPECTED_COUNTS = {
    "arxiv": {
        "train": 203037,
        "validation": 6436,
        "test": 6440
    },
    "pubmed": {
        "train": 119924,
        "validation": 6633,
        "test": 6658
    }
}


def verify_split(config, split):
    print("\n" + "=" * 60)
    print(f"Checking: {config.upper()} - {split.upper()}")
    print("=" * 60)

    try:
        dataset = load_dataset(
            DATASET_ID,
            config,
            split=split,
            streaming=True,
            trust_remote_code=True
        )

        # Read only three records to verify accessibility.
        samples = list(islice(iter(dataset), 3))

        if len(samples) == 0:
            print("FAILED: No records found.")
            return False

        for index, paper in enumerate(samples, start=1):
            print(f"\nRecord {index}")

            missing_fields = [
                field for field in REQUIRED_FIELDS
                if field not in paper
            ]

            if missing_fields:
                print("FAILED: Missing fields:", missing_fields)
                return False

            for field in REQUIRED_FIELDS:
                value = paper[field]

                if not isinstance(value, str):
                    print(f"FAILED: {field} is not a string.")
                    return False

                if not value.strip():
                    print(f"WARNING: {field} is empty.")

                print(f"{field}: {len(value)} characters")

        print("\nEXPECTED PUBLISHED COUNT:",
              EXPECTED_COUNTS[config][split])

        print("RESULT: SAMPLE ACCESS AND SCHEMA VERIFIED")

        return True

    except Exception as error:
        print("\nRESULT: VERIFICATION FAILED")
        print("Error type:", type(error).__name__)
        print("Error:", error)
        return False


def main():
    print("SCIENTIFIC PAPERS DATASET VERIFICATION")
    print("Dataset:", DATASET_ID)

    results = {}

    for config in CONFIGURATIONS:
        for split in SPLITS:
            key = f"{config}_{split}"
            results[key] = verify_split(config, split)

    print("\n\n" + "#" * 60)
    print("FINAL VERIFICATION REPORT")
    print("#" * 60)

    for name, status in results.items():
        print(f"{name}: {'PASS' if status else 'FAIL'}")

    passed = sum(results.values())
    total = len(results)

    print(f"\nVerified splits: {passed}/{total}")

    if passed == total:
        print("\nALL SIX SPLITS PASSED SAMPLE ACCESS CHECKS.")
    else:
        print("\nSOME SPLITS FAILED. Check the errors above.")


if __name__ == "__main__":
    main()
