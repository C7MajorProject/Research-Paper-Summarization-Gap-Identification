from huggingface_hub import hf_hub_download
import json
from collections import Counter

DATASET_ID = "yale-nlp/LimitGen"
PAPER_ID = "04RGjODVj3"

print("=" * 75)
print("LIMITGEN SINGLE HUMAN PAPER DETAILED INSPECTION")
print("=" * 75)

# --------------------------------------------------
# 1. Download the selected paper
# --------------------------------------------------

paper_path = hf_hub_download(
    repo_id=DATASET_ID,
    filename=f"human/paper/{PAPER_ID}.jsonl",
    repo_type="dataset"
)

records = []

with open(paper_path, "r", encoding="utf-8") as file:
    for line in file:
        if line.strip():
            records.append(json.loads(line))

print("\n1. PAPER FILE DETAILS")
print("-" * 75)

print("Paper ID:", PAPER_ID)
print("Total JSONL records:", len(records))

# --------------------------------------------------
# 2. Count pages and record types
# --------------------------------------------------

page_counts = Counter()
type_counts = Counter()
total_text_characters = 0

for record in records:

    page_counts[record.get("page")] += 1
    type_counts[record.get("type")] += 1

    text = record.get("text", "")

    if isinstance(text, str):
        total_text_characters += len(text)

print("\n2. RECORD STATISTICS")
print("-" * 75)

print("Pages found:", len(page_counts))
print("Page numbers:", sorted(page_counts.keys()))
print("Total text characters:", total_text_characters)

print("\nRecord types:")
for record_type, count in type_counts.items():
    print(record_type, ":", count)

# --------------------------------------------------
# 3. Inspect first 10 records
# --------------------------------------------------

print("\n3. FIRST 10 RECORDS")
print("-" * 75)

for index, record in enumerate(records[:10], start=1):

    print("\nRecord:", index)
    print("Page:", record.get("page"))
    print("Type:", record.get("type"))
    print("Text:", str(record.get("text", ""))[:700])

# --------------------------------------------------
# 4. Find records containing alphabetic text
# --------------------------------------------------

print("\n4. SAMPLE RECORDS CONTAINING ALPHABETIC TEXT")
print("-" * 75)

shown = 0

for index, record in enumerate(records):

    text = record.get("text", "")

    if isinstance(text, str) and any(char.isalpha() for char in text):

        print("\nRecord:", index + 1)
        print("Page:", record.get("page"))
        print("Type:", record.get("type"))
        print("Text:", text[:1000])

        shown += 1

        if shown == 5:
            break

if shown == 0:
    print("No alphabetic text found in this file.")

# --------------------------------------------------
# 5. Compare with human limitation annotations
# --------------------------------------------------

print("\n5. CORRESPONDING HUMAN LIMITATION ANNOTATIONS")
print("-" * 75)

annotation_path = hf_hub_download(
    repo_id=DATASET_ID,
    filename="human/classified_limitations.json",
    repo_type="dataset"
)

with open(annotation_path, "r", encoding="utf-8") as file:
    annotations = json.load(file)

paper_annotation = annotations.get(PAPER_ID)

if paper_annotation:

    print("Title:", paper_annotation.get("title"))

    limitations = paper_annotation.get("limitations", {})

    for category, comments in limitations.items():

        print("\nCategory:", category)
        print("Number of comments:", len(comments))

        for comment in comments[:2]:
            print("Comment:", str(comment)[:700])

else:
    print("No annotation found for this paper ID.")

print("\n" + "=" * 75)
print("SINGLE PAPER INSPECTION COMPLETED")
print("=" * 75)