
from huggingface_hub import HfApi, hf_hub_download
import json
import os
import re
import hashlib

DATASET_ID = "IbrahimAlAzhar/limitation-generation-dataset-bagels"

FOLDERS = [
    "ACL_23_with_limitation",
    "ACL_24_with_limitation",
    "Neurips_21_22_Limitation_OpenReview"
]

SAMPLES_PER_FOLDER = 10

def clean_text(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()

api = HfApi()

print("=" * 70)
print("BAGELS LIMITATION ANNOTATION QUALITY VALIDATION")
print("=" * 70)

all_results = []

for folder in FOLDERS:

    print("\nFOLDER:", folder)
    print("-" * 70)

    files = api.list_repo_files(
        repo_id=DATASET_ID,
        repo_type="dataset"
    )

    json_files = sorted([
        path for path in files
        if path.startswith(folder + "/")
        and path.lower().endswith(".json")
    ])

    samples = json_files[:SAMPLES_PER_FOLDER]

    print("Available JSON files:", len(json_files))
    print("Records selected for inspection:", len(samples))

    for path in samples:

        try:
            local_path = hf_hub_download(
                repo_id=DATASET_ID,
                filename=path,
                repo_type="dataset"
            )

            with open(local_path, "r", encoding="utf-8") as f:
                record = json.load(f)

            title = clean_text(record.get("Title"))
            abstract = clean_text(record.get("abstractText"))
            limitation = clean_text(record.get("Limitation"))
            conclusion = ""

            for key, value in record.items():
                if "conclusion" in key.lower():
                    conclusion = clean_text(value)
                    break

            reviewer = clean_text(
                record.get("Reviewer Comment")
            )

            limitation_hash = (
                hashlib.sha256(limitation.encode("utf-8")).hexdigest()
                if limitation else ""
            )

            result = {
                "folder": folder,
                "file": path,
                "title_present": bool(title),
                "abstract_present": bool(abstract),
                "limitation_present": bool(limitation),
                "conclusion_present": bool(conclusion),
                "reviewer_comment_present": bool(reviewer),
                "limitation_length": len(limitation),
                "limitation_hash": limitation_hash
            }

            all_results.append(result)

            print("\nFile:", os.path.basename(path))
            print("Title:", title[:100])
            print("Abstract present:", bool(abstract))
            print("Limitation present:", bool(limitation))
            print("Limitation length:", len(limitation))
            print("Conclusion present:", bool(conclusion))
            print("Reviewer comments present:", bool(reviewer))

            if limitation:
                print("Limitation sample:", limitation[:250])

        except Exception as error:
            print("\nERROR:", path, str(error))

print("\n" + "=" * 70)
print("VALIDATION SUMMARY")
print("=" * 70)

for folder in FOLDERS:

    rows = [r for r in all_results if r["folder"] == folder]
    total = len(rows)

    if total == 0:
        continue

    print("\nFolder:", folder)
    print("Records inspected:", total)
    print("Abstract present:", sum(r["abstract_present"] for r in rows))
    print("Limitation present:", sum(r["limitation_present"] for r in rows))
    print("Conclusion present:", sum(r["conclusion_present"] for r in rows))
    print("Reviewer comments present:", sum(r["reviewer_comment_present"] for r in rows))

    hashes = [
        r["limitation_hash"]
        for r in rows
        if r["limitation_hash"]
    ]

    print("Unique non-empty limitation texts:", len(set(hashes)))

print("\nTotal records inspected:", len(all_results))
print("STATUS: VALIDATION COMPLETED")
print("=" * 70)
