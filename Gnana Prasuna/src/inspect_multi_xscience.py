
from datasets import load_dataset

DATASET_ID = "allenai/multixscience_dense_max"

PUBLISHED_SPLITS = {
    "train": 30369,
    "validation": 5066,
    "test": 5093,
}


def shorten(value, limit=500):
    text = str(value)
    if len(text) > limit:
        return text[:limit] + " ... [truncated]"
    return text


print("=" * 65)
print("MULTI-XSCIENCE DATASET INSPECTION")
print("=" * 65)

print("\nDataset ID:", DATASET_ID)
print("Loading in streaming mode (no full dataset download)...")

for split_name in ["train", "validation", "test"]:

    print("\n" + "=" * 65)
    print("SPLIT:", split_name.upper())
    print("=" * 65)

    try:
        dataset = load_dataset(
            DATASET_ID,
            split=split_name,
            streaming=True
        )

        print("Published record count:",
              PUBLISHED_SPLITS[split_name])

        print("\nDATASET FEATURES:")
        print(dataset.features)

        sample = next(iter(dataset))

        print("\nSAMPLE RECORD FIELDS:")
        for field in sample.keys():
            print("-", field)

        print("\nSAMPLE RECORD CONTENT:")
        for field, value in sample.items():
            print(f"\n{field}:")
            print(shorten(value, 500))

        print("\nSTATUS: PASS")

    except Exception as error:
        print("\nSTATUS: ERROR")
        print("Split:", split_name)
        print("Error:", str(error))

print("\n" + "=" * 65)
print("MULTI-XSCIENCE INSPECTION FINISHED")
print("=" * 65)
