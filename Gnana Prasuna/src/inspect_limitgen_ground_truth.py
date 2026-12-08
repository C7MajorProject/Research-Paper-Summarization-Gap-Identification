
from huggingface_hub import hf_hub_download
import json

DATASET_ID = "yale-nlp/LimitGen"

def download_json(path):
    local_path = hf_hub_download(
        repo_id=DATASET_ID,
        filename=path,
        repo_type="dataset"
    )

    with open(local_path, "r", encoding="utf-8") as file:
        return json.load(file)


print("=" * 75)
print("LIMITGEN GROUND-TRUTH AND HUMAN ANNOTATION INSPECTION")
print("=" * 75)


# --------------------------------------------------
# 1. Inspect synthetic ground-truth annotations
# --------------------------------------------------

print("\n1. SYNTHETIC GROUND-TRUTH")
print("-" * 75)

data = download_json("syn/sections/ablation.json")

print("Total paper IDs:", len(data))

for paper_id, record in list(data.items())[:3]:

    print("\nPaper ID:", paper_id)
    print("Record type:", type(record).__name__)

    if isinstance(record, dict):

        print("Fields:", list(record.keys()))

        for key, value in record.items():

            print("\nField:", key)
            print("Type:", type(value).__name__)

            if isinstance(value, list):
                print("Number of items:", len(value))

                for item in value[:2]:
                    print("Sample:", str(item)[:500])

            elif isinstance(value, dict):
                print("Nested keys:", list(value.keys())[:15])
                print("Sample:", str(value)[:1000])

            else:
                print("Sample:", str(value)[:1000])


# --------------------------------------------------
# 2. Inspect human-classified limitations
# --------------------------------------------------

print("\n\n2. HUMAN-CLASSIFIED LIMITATIONS")
print("-" * 75)

human_data = download_json(
    "human/classified_limitations.json"
)

print("Total classified paper IDs:", len(human_data))

for paper_id, record in list(human_data.items())[:5]:

    print("\nPaper ID:", paper_id)
    print("Record type:", type(record).__name__)

    if isinstance(record, dict):

        print("Fields:", list(record.keys()))

        for key, value in record.items():

            print("\nField:", key)
            print("Type:", type(value).__name__)
            print("Sample:", str(value)[:1200])


print("\n" + "=" * 75)
print("LIMITGEN GROUND-TRUTH INSPECTION COMPLETED")
print("=" * 75)
