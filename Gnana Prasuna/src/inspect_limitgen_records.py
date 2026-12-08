
from huggingface_hub import HfApi, hf_hub_download
from collections import Counter
import json
import os

DATASET_ID = "yale-nlp/LimitGen"

api = HfApi()

print("=" * 75)
print("LIMITGEN ACTUAL RECORD AND CATEGORY INSPECTION")
print("=" * 75)

files = api.list_repo_files(
    repo_id=DATASET_ID,
    repo_type="dataset"
)

# --------------------------------------------------
# 1. Inspect synthetic categories
# --------------------------------------------------

print("\n1. SYNTHETIC DATASET CATEGORIES")
print("-" * 75)

syn_files = [
    path for path in files
    if path.startswith("syn/")
    and path.lower().endswith(".json")
]

category_counts = Counter()

for path in syn_files:
    parts = path.split("/")

    if len(parts) >= 4 and parts[1] == "annotated":
        category = parts[2]
    elif len(parts) >= 3:
        category = parts[1]
    else:
        category = "OTHER"

    category_counts[category] += 1

for category, count in sorted(category_counts.items()):
    print(f"{category}: {count}")

print("\nTotal synthetic JSON files:", len(syn_files))

# --------------------------------------------------
# 2. Inspect one synthetic record per category
# --------------------------------------------------

print("\n\n2. SYNTHETIC RECORD EXAMPLES")
print("-" * 75)

sample_paths = {}

for path in sorted(syn_files):
    parts = path.split("/")

    if len(parts) >= 4 and parts[1] == "annotated":
        category = parts[2]
    elif len(parts) >= 3:
        category = parts[1]
    else:
        category = "OTHER"

    if category not in sample_paths:
        sample_paths[category] = path

for category, path in sorted(sample_paths.items()):

    print("\nCATEGORY:", category)
    print("FILE:", path)

    try:
        local_path = hf_hub_download(
            repo_id=DATASET_ID,
            filename=path,
            repo_type="dataset"
        )

        with open(local_path, "r", encoding="utf-8") as f:
            record = json.load(f)

        if isinstance(record, dict):
            print("Record type: dictionary")
            print("Fields:", list(record.keys()))

            for key, value in record.items():
                if isinstance(value, str):
                    print(f"{key}: {value[:300]}")
                elif isinstance(value, list):
                    print(f"{key}: list with {len(value)} items")
                elif isinstance(value, dict):
                    print(f"{key}: dictionary with keys {list(value.keys())[:10]}")
                else:
                    print(f"{key}: {value}")

        elif isinstance(record, list):
            print("Record type: list")
            print("Number of items:", len(record))
            if record:
                print("First item:", str(record[0])[:500])

        else:
            print("Record type:", type(record).__name__)

    except Exception as error:
        print("ERROR:", error)

# --------------------------------------------------
# 3. Inspect human classified limitations
# --------------------------------------------------

print("\n\n3. HUMAN CLASSIFIED LIMITATIONS FILE")
print("-" * 75)

classified_path = "human/classified_limitations.json"

if classified_path in files:

    try:
        local_path = hf_hub_download(
            repo_id=DATASET_ID,
            filename=classified_path,
            repo_type="dataset"
        )

        with open(local_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        print("Record type:", type(data).__name__)

        if isinstance(data, dict):
            print("Top-level keys:", list(data.keys()))

            for key, value in list(data.items())[:5]:
                print("\nKey:", key)
                print("Value type:", type(value).__name__)
                print("Sample:", str(value)[:500])

        elif isinstance(data, list):
            print("Number of records:", len(data))

            for item in data[:3]:
                print("\nSample:", str(item)[:700])

    except Exception as error:
        print("ERROR:", error)

else:
    print("File not found.")

# --------------------------------------------------
# 4. Inspect human JSONL paper records
# --------------------------------------------------

print("\n\n4. HUMAN PAPER JSONL EXAMPLES")
print("-" * 75)

human_files = sorted([
    path for path in files
    if path.startswith("human/paper/")
    and path.endswith(".jsonl")
])

print("Human JSONL files:", len(human_files))

for path in human_files[:3]:

    print("\nFILE:", path)

    try:
        local_path = hf_hub_download(
            repo_id=DATASET_ID,
            filename=path,
            repo_type="dataset"
        )

        with open(local_path, "r", encoding="utf-8") as f:
            for line_number, line in enumerate(f):
                if line.strip():
                    record = json.loads(line)

                    print("Record type:", type(record).__name__)

                    if isinstance(record, dict):
                        print("Fields:", list(record.keys()))

                        for key, value in record.items():
                            print(f"{key}: {str(value)[:300]}")

                    else:
                        print("Sample:", str(record)[:700])

                    break

    except Exception as error:
        print("ERROR:", error)

print("\n" + "=" * 75)
print("LIMITGEN RECORD INSPECTION COMPLETED")
print("=" * 75)
