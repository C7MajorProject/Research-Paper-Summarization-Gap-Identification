
import json
import shutil
import time
import urllib.request
import urllib.error
import zipfile
from pathlib import Path

URL = (
    "https://s3.amazonaws.com/datasets.huggingface.co/"
    "scientific_papers/1.1.1/arxiv-dataset.zip"
)

ZIP_PATH = Path("reference/arxiv-dataset.zip")
PART_PATH = Path("reference/arxiv-dataset.zip.part")

EXPECTED_SIZE = 3624420843
CHUNK_SIZE = 4 * 1024 * 1024
MAX_ATTEMPTS = 15


def download_archive():

    ZIP_PATH.parent.mkdir(parents=True, exist_ok=True)

    if ZIP_PATH.exists():
        if ZIP_PATH.stat().st_size == EXPECTED_SIZE:
            print("Archive already downloaded.")
            return

        print("Existing archive has an unexpected size.")
        ZIP_PATH.unlink()

    for attempt in range(1, MAX_ATTEMPTS + 1):

        downloaded = (
            PART_PATH.stat().st_size if PART_PATH.exists() else 0
        )

        if downloaded > EXPECTED_SIZE:
            print("Invalid partial file. Starting again.")
            PART_PATH.unlink()
            downloaded = 0

        if downloaded == EXPECTED_SIZE:
            PART_PATH.replace(ZIP_PATH)
            print("Download completed.")
            return

        remaining = EXPECTED_SIZE - downloaded
        free_space = shutil.disk_usage(".").free

        if free_space < remaining + 500_000_000:
            raise RuntimeError("Insufficient disk space.")

        print(f"\nAttempt {attempt}/{MAX_ATTEMPTS}")
        print(f"Already downloaded: {downloaded / 1024**3:.2f} GB")

        headers = {"User-Agent": "ResearchPaperProject/1.0"}

        if downloaded:
            headers["Range"] = f"bytes={downloaded}-"

        request = urllib.request.Request(URL, headers=headers)

        try:
            with urllib.request.urlopen(
                request, timeout=180
            ) as response:

                if downloaded and response.status == 206:
                    content_range = response.headers.get(
                        "Content-Range", ""
                    )

                    if not content_range.startswith(
                        f"bytes {downloaded}-"
                    ):
                        raise RuntimeError(
                            "Server returned an unexpected byte range."
                        )

                    mode = "ab"

                else:
                    # Server did not support resuming.
                    # Restart safely rather than corrupting the file.
                    downloaded = 0
                    mode = "wb"

                with open(PART_PATH, mode) as output:

                    last_report = downloaded

                    while True:
                        chunk = response.read(CHUNK_SIZE)

                        if not chunk:
                            break

                        output.write(chunk)
                        output.flush()

                        downloaded = output.tell()

                        if downloaded - last_report >= 50 * 1024**2:
                            percent = downloaded * 100 / EXPECTED_SIZE

                            print(
                                f"\rProgress: {percent:.1f}% "
                                f"({downloaded / 1024**3:.2f} GB)",
                                end="",
                                flush=True
                            )

                            last_report = downloaded

            actual_size = PART_PATH.stat().st_size

            if actual_size == EXPECTED_SIZE:
                PART_PATH.replace(ZIP_PATH)
                print("\nDownload completed successfully.")
                return

            print("\nConnection ended before completion.")

        except urllib.error.HTTPError as error:

            if error.code == 416:
                if PART_PATH.exists() and (
                    PART_PATH.stat().st_size == EXPECTED_SIZE
                ):
                    PART_PATH.replace(ZIP_PATH)
                    print("Download completed successfully.")
                    return

            print(f"\nHTTP error: {error}")

        except Exception as error:
            print(f"\nConnection interrupted: {error}")

        print("Partial download is preserved.")

        if attempt < MAX_ATTEMPTS:
            print("Waiting 15 seconds before retrying...")
            time.sleep(15)

    raise RuntimeError(
        "Maximum retries reached. Run the script again later."
    )


def inspect_first_record():

    print("\nChecking ZIP archive integrity...")

    with zipfile.ZipFile(ZIP_PATH, "r") as archive:

        damaged = archive.testzip()

        if damaged:
            raise RuntimeError(
                f"Damaged ZIP member: {damaged}"
            )

        print("ZIP integrity check passed.")

        members = archive.namelist()

        print("\nFiles inside ZIP:")
        for name in members:
            print("-", name)

        train_files = [
            name for name in members
            if name.endswith("train.txt")
        ]

        if not train_files:
            print("Could not find train.txt.")
            return

        print("\nReading:", train_files[0])

        with archive.open(train_files[0]) as file:

            for line in file:
                if line.strip():
                    record = json.loads(line.decode("utf-8"))
                    break
            else:
                print("No records found.")
                return

        print("\nORIGINAL RECORD FIELDS:")
        for key in record:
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

    print("ARXIV ORIGINAL DATASET INSPECTION")

    download_archive()

    inspect_first_record()

    print("\nARXIV INSPECTION COMPLETED.")


if __name__ == "__main__":
    main()
