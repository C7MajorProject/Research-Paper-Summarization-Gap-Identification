from huggingface_hub import HfApi, hf_hub_download
from pathlib import Path
import json

DATASETS = {
    "BAGELS": "IbrahimAlAzhar/limitation-generation-dataset-bagels",
    "LimitGen": "yale-nlp/LimitGen"
}

OUTPUT = Path("reference/dataset_license_evidence")
OUTPUT.mkdir(parents=True, exist_ok=True)

api = HfApi()

print("=" * 70)
print("M1.3 OFFICIAL DATASET LICENCE EVIDENCE COLLECTION")
print("=" * 70)

for name, dataset_id in DATASETS.items():

    print("\n" + "=" * 70)
    print("DATASET:", name)
    print("ID:", dataset_id)
    print("=" * 70)

    try:
        info = api.dataset_info(dataset_id)

        card_data = info.card_data

        if card_data:
            metadata = (
                card_data.to_dict()
                if hasattr(card_data, "to_dict")
                else str(card_data)
            )
        else:
            metadata = {}

        metadata_file = OUTPUT / f"{name}_metadata.json"

        with open(metadata_file, "w", encoding="utf-8") as file:
            json.dump(metadata, file, indent=4, ensure_ascii=False, default=str)

        print("Dataset metadata saved:", metadata_file)

        print("Licence metadata:")
        if isinstance(metadata, dict):
            print(metadata.get("license", "No explicit licence field found"))
        else:
            print(metadata)

        repo_files = api.list_repo_files(
            repo_id=dataset_id,
            repo_type="dataset"
        )

        licence_files = [
            file for file in repo_files
            if any(word in Path(file).name.lower()
                   for word in ["license", "licence", "copying", "notice"])
        ]

        print("Possible licence files:", licence_files)

        readme_path = hf_hub_download(
            repo_id=dataset_id,
            filename="README.md",
            repo_type="dataset"
        )

        readme_text = Path(readme_path).read_text(encoding="utf-8")

        readme_file = OUTPUT / f"{name}_README.md"
        readme_file.write_text(readme_text, encoding="utf-8")

        print("Dataset card saved:", readme_file)

        print("\nRelevant licence-related lines:")

        for line_number, line in enumerate(readme_text.splitlines(), 1):
            lower = line.lower()

            if any(word in lower for word in [
                "license", "licence", "copyright",
                "permission", "terms of use",
                "redistribution", "commercial use"
            ]):
                print(f"{line_number}: {line[:300]}")

    except Exception as error:
        print("ERROR:", type(error).__name__, str(error))

print("\n" + "=" * 70)
print("LICENCE EVIDENCE COLLECTION FINISHED")
print("Evidence folder:", OUTPUT)
print("Do not treat metadata as legal permission.")
print("=" * 70)