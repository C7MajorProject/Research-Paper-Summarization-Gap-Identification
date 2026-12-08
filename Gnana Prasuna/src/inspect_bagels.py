
from huggingface_hub import HfApi

DATASET_ID = "IbrahimAlAzhar/limitation-generation-dataset-bagels"

print("=" * 65)
print("BAGELS DATASET REPOSITORY INSPECTION")
print("=" * 65)

print("\nDataset ID:", DATASET_ID)
print("Connecting to Hugging Face...")

try:
    api = HfApi()

    files = api.list_repo_files(
        repo_id=DATASET_ID,
        repo_type="dataset"
    )

    print("\nTOTAL REPOSITORY FILES:", len(files))

    print("\nFIRST 100 FILE PATHS:")
    for file_path in files[:100]:
        print("-", file_path)

    print("\nDATA FILE EXTENSIONS:")

    extensions = {}

    for file_path in files:
        if "." in file_path:
            extension = file_path.rsplit(".", 1)[-1].lower()
            extensions[extension] = extensions.get(extension, 0) + 1

    for extension, count in sorted(extensions.items()):
        print(f"{extension}: {count}")

    print("\nIMPORTANT DATA FOLDERS:")

    folders = set()

    for file_path in files:
        if "/" in file_path:
            folders.add(file_path.split("/")[0])

    for folder in sorted(folders):
        print("-", folder)

    print("\nSTATUS: PASS")
    print("Repository structure inspection completed.")

except Exception as error:
    print("\nSTATUS: ERROR")
    print("Error:", str(error))

print("\n" + "=" * 65)
print("BAGELS INSPECTION FINISHED")
print("=" * 65)
