
from huggingface_hub import HfApi, hf_hub_download
import json
import os

DATASET_ID = "IbrahimAlAzhar/limitation-generation-dataset-bagels"

print("=" * 70)
print("BAGELS JSON RECORD INSPECTION")
print("=" * 70)

api = HfApi()

try:
    files = api.list_repo_files(
        repo_id=DATASET_ID,
        repo_type="dataset"
    )

    # Collect JSON files by folder
    folder_files = {}

    for path in files:
        if path.lower().endswith(".json") and "/" in path:
            folder = path.split("/", 1)[0]
            folder_files.setdefault(folder, []).append(path)

    print("\nFOLDER-WISE JSON COUNTS")
    print("-" * 50)

    for folder in sorted(folder_files):
        print(f"{folder}: {len(folder_files[folder])}")

    print("\nTOTAL JSON FILES:", sum(
        len(items) for items in folder_files.values()
    ))

    # Inspect one example from every folder
    for folder in sorted(folder_files):

        sample_path = sorted(folder_files[folder])[0]

        print("\n" + "=" * 70)
        print("FOLDER:", folder)
        print("SAMPLE FILE:", sample_path)
        print("=" * 70)

        try:
            local_path = hf_hub_download(
                repo_id=DATASET_ID,
                filename=sample_path,
                repo_type="dataset"
            )

            with open(local_path, "r", encoding="utf-8") as file:
                record = json.load(file)

            print("\nRECORD TYPE:", type(record).__name__)

            if isinstance(record, dict):

                print("\nJSON FIELDS:")

                for key, value in record.items():

                    print(f"\nField: {key}")
                    print("Data type:", type(value).__name__)

                    if isinstance(value, str):
                        print("Text length:", len(value))
                        print("Sample:", value[:250])

                    elif isinstance(value, list):
                        print("Number of items:", len(value))
                        print("Sample:", str(value[:1])[:250])

                    elif isinstance(value, dict):
                        print("Nested fields:", list(value.keys())[:20])
                        print("Sample:", str(value)[:250])

                    else:
                        print("Value:", str(value)[:250])

            else:
                print("Sample:", str(record)[:500])

            print("\nSTATUS: PASS")

        except Exception as error:
            print("\nSTATUS: ERROR")
            print("Error:", str(error))

    print("\n" + "=" * 70)
    print("BAGELS JSON RECORD INSPECTION COMPLETED")
    print("=" * 70)

except Exception as error:
    print("\nREPOSITORY INSPECTION FAILED")
    print("Error:", str(error))
