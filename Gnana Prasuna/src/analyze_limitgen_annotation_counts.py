from huggingface_hub import HfApi, hf_hub_download
import json
from collections import Counter

DATASET_ID = "yale-nlp/LimitGen"

api = HfApi()

print("=" * 75)
print("LIMITGEN COMPLETE ANNOTATION COUNT ANALYSIS")
print("=" * 75)


# --------------------------------------------------
# 1. Inspect all synthetic ground-truth categories
# --------------------------------------------------

print("\n1. SYNTHETIC GROUND-TRUTH CATEGORY COUNTS")
print("-" * 75)

repo_files = api.list_repo_files(
    repo_id=DATASET_ID,
    repo_type="dataset"
)

section_files = [
    path for path in repo_files
    if path.startswith("syn/sections/") and path.endswith(".json")
]

print("Synthetic category files found:", len(section_files))

synthetic_total_records = 0
synthetic_valid_annotations = 0
synthetic_paper_ids = set()

for path in sorted(section_files):

    category = path.split("/")[-1].replace(".json", "")

    local_path = hf_hub_download(
        repo_id=DATASET_ID,
        filename=path,
        repo_type="dataset"
    )

    with open(local_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    valid_count = 0

    for paper_id, record in data.items():

        synthetic_paper_ids.add(paper_id)

        if isinstance(record, dict):
            ground_truth = record.get("ground_truth", "")

            if isinstance(ground_truth, str) and ground_truth.strip():
                valid_count += 1

    synthetic_total_records += len(data)
    synthetic_valid_annotations += valid_count

    print(
        f"{category:20} "
        f"Records: {len(data):5} | "
        f"Non-empty ground truth: {valid_count:5}"
    )

print("\nSynthetic summary:")
print("Total category records:", synthetic_total_records)
print("Unique paper IDs across categories:", len(synthetic_paper_ids))
print("Non-empty ground-truth annotations:", synthetic_valid_annotations)


# --------------------------------------------------
# 2. Inspect human-classified limitations
# --------------------------------------------------

print("\n\n2. HUMAN-CLASSIFIED LIMITATION COUNTS")
print("-" * 75)

human_path = hf_hub_download(
    repo_id=DATASET_ID,
    filename="human/classified_limitations.json",
    repo_type="dataset"
)

with open(human_path, "r", encoding="utf-8") as file:
    human_data = json.load(file)

category_paper_counts = Counter()
category_comment_counts = Counter()

papers_with_limitations = 0
papers_without_limitations = 0
total_comments = 0

for paper_id, record in human_data.items():

    limitations = record.get("limitations", {})

    paper_has_limitation = False

    if isinstance(limitations, dict):

        for category, comments in limitations.items():

            if not isinstance(comments, list):
                continue

            non_empty_comments = [
                comment for comment in comments
                if isinstance(comment, str) and comment.strip()
            ]

            if non_empty_comments:
                paper_has_limitation = True

                category_paper_counts[category] += 1
                category_comment_counts[category] += len(
                    non_empty_comments
                )

                total_comments += len(non_empty_comments)

    if paper_has_limitation:
        papers_with_limitations += 1
    else:
        papers_without_limitations += 1


print("Total human-classified papers:", len(human_data))

print("\nCategory-wise annotation counts:")
print("-" * 75)

for category in sorted(category_comment_counts):

    print(
        f"{category:25} "
        f"Papers: {category_paper_counts[category]:5} | "
        f"Comments: {category_comment_counts[category]:5}"
    )

print("\nHuman annotation summary:")
print("Papers with at least one non-empty limitation:",
      papers_with_limitations)
print("Papers without non-empty limitations:",
      papers_without_limitations)
print("Total non-empty limitation comments:", total_comments)


# --------------------------------------------------
# 3. Final summary
# --------------------------------------------------

print("\n" + "=" * 75)
print("LIMITGEN ANNOTATION COUNT ANALYSIS COMPLETED")
print("=" * 75)