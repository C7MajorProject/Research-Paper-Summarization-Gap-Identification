from huggingface_hub import HfApi, hf_hub_download
import json
import os

DATASET_ID = "yale-nlp/LimitGen"

api = HfApi()

print("=" * 75)
print("LIMITGEN HUMAN PAPER AND ANNOTATION MAPPING")
print("=" * 75)

# 1. Get repository files
repo_files = api.list_repo_files(
    repo_id=DATASET_ID,
    repo_type="dataset"
)

paper_files = [
    path for path in repo_files
    if path.startswith("human/paper/") and path.endswith(".jsonl")
]

print("\nTotal human paper JSONL files:", len(paper_files))

# 2. Load human limitation annotations
annotation_path = hf_hub_download(
    repo_id=DATASET_ID,
    filename="human/classified_limitations.json",
    repo_type="dataset"
)

with open(annotation_path, "r", encoding="utf-8") as file:
    annotations = json.load(file)

annotation_ids = set(annotations.keys())

print("Total classified paper IDs:", len(annotation_ids))

# 3. Compare filenames with annotation IDs
paper_ids_from_files = {
    os.path.splitext(os.path.basename(path))[0]
    for path in paper_files
}

matching_ids = annotation_ids.intersection(paper_ids_from_files)

print("\nMAPPING RESULTS")
print("-" * 75)
print("Paper filenames matching annotation IDs:", len(matching_ids))
print("Annotation IDs without matching filenames:",
      len(annotation_ids - paper_ids_from_files))
print("Paper filenames without matching annotations:",
      len(paper_ids_from_files - annotation_ids))

# 4. Inspect three paper JSONL files
print("\nSAMPLE HUMAN PAPER FILES")
print("-" * 75)

for path in paper_files[:3]:

    print("\nFile:", path)

    local_path = hf_hub_download(
        repo_id=DATASET_ID,
        filename=path,
        repo_type="dataset"
    )

    with open(local_path, "r", encoding="utf-8") as file:
        first_line = file.readline()

    if first_line.strip():

        record = json.loads(first_line)

        print("Fields:", list(record.keys()))
        print("Page:", record.get("page"))
        print("Type:", record.get("type"))
        print("Text sample:", str(record.get("text", ""))[:500])

print("\n" + "=" * 75)
print("HUMAN PAPER MAPPING INSPECTION COMPLETED")
print("=" * 75)