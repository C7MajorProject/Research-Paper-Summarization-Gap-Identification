
from huggingface_hub import HfApi
from collections import Counter
import os

DATASET_ID = "yale-nlp/LimitGen"

api = HfApi()

print("=" * 70)
print("LIMITGEN DATASET REPOSITORY INSPECTION")
print("=" * 70)

print("\nDataset ID:", DATASET_ID)
print("Connecting to Hugging Face...")

files = api.list_repo_files(
    repo_id=DATASET_ID,
    repo_type="dataset"
)

print("\nTotal repository files:", len(files))

# Count file extensions
extensions = Counter(
    os.path.splitext(path)[1].lower() or "[no extension]"
    for path in files
)

print("\nFILE EXTENSION SUMMARY")
print("-" * 70)

for extension, count in extensions.most_common():
    print(extension, ":", count)

# Count files in first-level folders
folder_counts = Counter()

for path in files:
    parts = path.split("/")

    if len(parts) > 1:
        folder_counts[parts[0]] += 1
    else:
        folder_counts["ROOT"] += 1

print("\nFIRST-LEVEL FOLDER SUMMARY")
print("-" * 70)

for folder, count in folder_counts.most_common():
    print(folder, ":", count)

# Show representative file paths
print("\nSAMPLE FILE PATHS")
print("-" * 70)

for folder in ["human", "syn"]:
    print("\nFolder:", folder)

    matching = [
        path for path in files
        if path.startswith(folder + "/")
    ]

    print("Files found:", len(matching))

    for path in matching[:20]:
        print(" ", path)

print("\n" + "=" * 70)
print("LIMITGEN REPOSITORY INSPECTION COMPLETED")
print("=" * 70)
