
import json
import os
import urllib.request
import zipfile
from pathlib import Path

URL = (
    "https://s3.amazonaws.com/datasets.huggingface.co/"
    "scientific_papers/1.1.1/pubmed-dataset.zip"
)

ZIP_PATH = Path("reference/pubmed-dataset.zip")

EXPECTED_SIZE = 880225504


def download_archive():
    ZIP_PATH.parent.mkdir(parents=True, exist_ok=True)

    if ZIP_PATH.exists():
        existing_size = ZIP_PATH.stat().st_size

        if existing_size == EXPECTED_SIZE:
            print("PubMed archive already downloaded.")
            return

        print("Incomplete archive detected. Downloading again.")
        ZIP_PATH.unlink()

    print("Downloading PubMed archive...")
    print("Expected size: approximately 880 MB")

    def show_progress(block_num, block_size, total_size):
        downloaded = block_num * block_size

        if total_size > 0:
            percent = min(downloaded * 100 / total_size, 100)
            print(
                f"\rDownloaded: {percent:.1f}%",
                end="",
                flush=True
            )

    try:
        urllib.request.urlretrieve(
            URL,
            ZIP_PATH,
            reporthook=show_progress
        )

        print("\nDownload completed.")

    except Exception:
        if ZIP_PATH.exists():
            ZIP_PATH.unlink()

        raise


def inspect_first_record():
    print("\nInspecting original PubMed records...")

    with zipfile.ZipFile(ZIP_PATH, "r") as archive:

        members = archive.namelist()

        print("\nFiles inside ZIP:")
        for name in members:
            print("-", name)

        train_files = [
            name for name in members
            if name.endswith("train.txt")
        ]

        if not train_files:
            print("\nCould not find train.txt.")
            return

        train_file = train_files[0]

        print("\nReading:", train_file)

        with archive.open(train_file) as file:

            for raw_line in file:
                if raw_line.strip():
                    record = json.loads(
                        raw_line.decode("utf-8")
                    )
                    break
            else:
                print("No records found.")
                return

        print("\nORIGINAL RECORD FIELDS:")
        for key in record.keys():
            print("-", key)

        print("\nORIGINAL ARTICLE ID:")
        print(record.get("article_id"))

        print("\nARTICLE ID TYPE:")
        print(type(record.get("article_id")).__name__)

        print("\nARTICLE TEXT PARAGRAPHS:")
        print(len(record.get("article_text", [])))

        print("\nABSTRACT TEXT PARAGRAPHS:")
        print(len(record.get("abstract_text", [])))

        print("\nSECTION NAMES:")
        print(record.get("section_names"))


def main():
    print("PUBMED ORIGINAL RECORD INSPECTION")

    download_archive()

    actual_size = ZIP_PATH.stat().st_size
    print("\nArchive size:", actual_size, "bytes")

    if actual_size != EXPECTED_SIZE:
        print("WARNING: Archive size differs from expected size.")
        return

    inspect_first_record()

    print("\nINSPECTION COMPLETED.")


if __name__ == "__main__":
    main()
