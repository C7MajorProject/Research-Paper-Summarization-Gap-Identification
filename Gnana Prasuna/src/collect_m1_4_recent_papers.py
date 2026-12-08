
import csv
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

import requests


# ============================================================
# M1.4 RECENT RESEARCH PAPER METADATA COLLECTION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
REFERENCE_DIR = PROJECT_DIR / "reference"

REFERENCE_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = "2026-01-01"
END_DATE = "2026-10-31"

MAX_RESULTS = 200

API_URL = "https://export.arxiv.org/api/query"

# Research areas relevant to this project
CATEGORIES = ["cs.CL", "cs.AI", "cs.LG", "cs.IR"]

# XML namespaces
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"


def clean_text(text):
    """Remove extra whitespace from text."""
    if not text:
        return ""
    return " ".join(text.split())


def get_text(element, path):
    """Safely retrieve XML element text."""
    item = element.find(path)

    if item is not None and item.text:
        return clean_text(item.text)

    return ""


def collect_papers():

    print("=" * 70)
    print("M1.4 RECENT RESEARCH PAPER METADATA COLLECTION")
    print("=" * 70)

    print("Publication period:", START_DATE, "to", END_DATE)
    print("Categories:", ", ".join(CATEGORIES))
    print("Maximum candidate records:", MAX_RESULTS)

    # arXiv API date format: YYYYMMDDHHMM
    start_api = START_DATE.replace("-", "") + "0000"
    end_api = END_DATE.replace("-", "") + "2359"

    category_query = " OR ".join(
        f"cat:{category}" for category in CATEGORIES
    )

    search_query = (
        f"submittedDate:[{start_api} TO {end_api}] "
        f"AND ({category_query})"
    )

    params = {
        "search_query": search_query,
        "start": 0,
        "max_results": MAX_RESULTS,
        "sortBy": "submittedDate",
        "sortOrder": "descending"
    }

    headers = {
        "User-Agent": (
            "ResearchPaperProject/1.0 "
            "(academic dataset metadata collection)"
        )
    }

    print("\nConnecting to arXiv API...")

    try:
        response = requests.get(
            API_URL,
            params=params,
            headers=headers,
            timeout=90
        )

        response.raise_for_status()

    except requests.RequestException as error:
        print("\nERROR: Could not retrieve arXiv metadata.")
        print("Details:", error)
        return

    # Save original API response
    raw_xml_path = (
        REFERENCE_DIR / "m1_4_arxiv_metadata_raw.xml"
    )

    raw_xml_path.write_bytes(response.content)

    print("Raw XML saved:", raw_xml_path)

    try:
        root = ET.fromstring(response.content)

    except ET.ParseError as error:
        print("ERROR: Could not parse API XML.")
        print(error)
        return

    total_element = root.find(
        "{http://a9.com/-/spec/opensearch/1.1/}totalResults"
    )

    total_available = (
        int(total_element.text)
        if total_element is not None and total_element.text
        else 0
    )

    print(
        "\nTotal matching records reported by arXiv:",
        total_available
    )

    entries = root.findall(f"{ATOM}entry")

    papers = []
    seen_ids = set()

    for entry in entries:

        paper_url = get_text(entry, f"{ATOM}id")

        if "/abs/" not in paper_url:
            continue

        versioned_id = paper_url.split("/abs/")[-1]

        paper_id = re.sub(
            r"v\d+$",
            "",
            versioned_id
        )

        if paper_id in seen_ids:
            continue

        seen_ids.add(paper_id)

        title = get_text(entry, f"{ATOM}title")
        abstract = get_text(entry, f"{ATOM}summary")

        published = get_text(entry, f"{ATOM}published")
        updated = get_text(entry, f"{ATOM}updated")

        authors = [
            clean_text(
                author.findtext(f"{ATOM}name", default="")
            )
            for author in entry.findall(f"{ATOM}author")
        ]

        categories = [
            category.get("term", "")
            for category in entry.findall(f"{ATOM}category")
        ]

        # Extract primary category from its XML attribute
        primary_category_element = entry.find(
            f"{ARXIV}primary_category"
        )

        primary_category = (
            primary_category_element.get("term", "")
            if primary_category_element is not None
            else ""
        )

        doi = get_text(entry, f"{ARXIV}doi")
        journal_ref = get_text(entry, f"{ARXIV}journal_ref")
        comment = get_text(entry, f"{ARXIV}comment")

        # Keep the licence status unverified.
        license_status = "not_verified"

        paper = {
            "paper_id": paper_id,
            "versioned_id": versioned_id,
            "title": title,
            "abstract": abstract,
            "authors": authors,
            "published": published,
            "updated": updated,
            "categories": categories,
            "primary_category": primary_category,
            "doi": doi,
            "journal_ref": journal_ref,
            "comment": comment,
            "paper_url": paper_url,
            "license_status": license_status,
            "source": "arXiv"
        }

        papers.append(paper)

    # Save JSON
    json_path = (
        REFERENCE_DIR / "m1_4_recent_paper_candidates.json"
    )

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(
            papers,
            file,
            indent=4,
            ensure_ascii=False
        )

    # Save CSV
    csv_path = (
        REFERENCE_DIR / "m1_4_recent_paper_candidates.csv"
    )

    csv_fields = [
        "paper_id",
        "versioned_id",
        "title",
        "abstract",
        "authors",
        "published",
        "updated",
        "categories",
        "primary_category",
        "doi",
        "journal_ref",
        "comment",
        "paper_url",
        "license_status",
        "source"
    ]

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=csv_fields
        )

        writer.writeheader()

        for paper in papers:

            row = paper.copy()

            row["authors"] = "; ".join(row["authors"])
            row["categories"] = "; ".join(row["categories"])

            writer.writerow(row)

    # Summary
    print("\n" + "=" * 70)
    print("COLLECTION SUMMARY")
    print("=" * 70)

    print("Total matching records:", total_available)
    print("Records returned:", len(entries))
    print("Unique candidate papers:", len(papers))

    print("\nOutput files:")
    print("1.", json_path)
    print("2.", csv_path)
    print("3.", raw_xml_path)

    if papers:
        print("\nFirst three candidate papers:")

        for index, paper in enumerate(papers[:3], start=1):
            print(f"\n{index}. {paper['title']}")
            print("   ID:", paper["paper_id"])
            print("   Published:", paper["published"])
            print("   Category:", paper["primary_category"])

    print("\nLicence status: Not yet verified.")
    print("Duplicate checking: Not yet performed.")
    print("Final test-set approval: Pending.")

    print("\nM1.4 METADATA COLLECTION COMPLETED")


if __name__ == "__main__":
    collect_papers()
