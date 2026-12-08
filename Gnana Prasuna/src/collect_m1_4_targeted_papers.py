
import csv
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

import requests


# ============================================================
# M1.4 TARGETED RECENT SCIENTIFIC PAPER COLLECTION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
REFERENCE_DIR = PROJECT_DIR / "reference"

START_DATE = "2026-01-01"
END_DATE = "2026-10-31"

MAX_RESULTS = 200

API_URL = "https://export.arxiv.org/api/query"

CATEGORIES = ["cs.CL", "cs.AI", "cs.LG", "cs.IR"]

ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"


# Search terms focused on this project's research area.
TOPIC_TERMS = [
    "ti:summarization",
    "abs:summarization",
    'ti:"scientific literature"',
    'abs:"scientific literature"',
    'ti:"research paper"',
    'abs:"research paper"',
    'ti:"literature review"',
    'abs:"literature review"',
    'ti:"limitation generation"',
    'abs:"limitation generation"',
    'ti:"research gap"',
    'abs:"research gap"',
    'ti:"multi-document"',
    'abs:"multi-document"',
    'ti:"long-document"',
    'abs:"long-document"',
    'ti:"scientific document"',
    'abs:"scientific document"',
    'ti:"evidence synthesis"',
    'abs:"evidence synthesis"',
    'ti:"citation-aware"',
    'abs:"citation-aware"'
]


def clean_text(text):
    if not text:
        return ""
    return " ".join(text.split())


def get_text(element, path):
    item = element.find(path)

    if item is not None and item.text:
        return clean_text(item.text)

    return ""


def collect_papers():

    print("=" * 70)
    print("M1.4 TARGETED RECENT SCIENTIFIC PAPER COLLECTION")
    print("=" * 70)

    print("Publication period:", START_DATE, "to", END_DATE)
    print("Categories:", ", ".join(CATEGORIES))
    print("Topic search expressions:", len(TOPIC_TERMS))
    print("Maximum results:", MAX_RESULTS)

    start_api = START_DATE.replace("-", "") + "0000"
    end_api = END_DATE.replace("-", "") + "2359"

    category_query = " OR ".join(
        f"cat:{category}" for category in CATEGORIES
    )

    topic_query = " OR ".join(TOPIC_TERMS)

    search_query = (
        f"submittedDate:[{start_api} TO {end_api}] "
        f"AND ({category_query}) "
        f"AND ({topic_query})"
    )

    params = {
        "search_query": search_query,
        "start": 0,
        "max_results": MAX_RESULTS,
        "sortBy": "relevance",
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
            timeout=120
        )

        response.raise_for_status()

    except requests.RequestException as error:
        print("\nERROR: Could not retrieve metadata.")
        print("Details:", error)
        return

    raw_xml_path = (
        REFERENCE_DIR / "m1_4_targeted_arxiv_metadata_raw.xml"
    )

    raw_xml_path.write_bytes(response.content)

    print("Raw XML saved:", raw_xml_path)

    try:
        root = ET.fromstring(response.content)

    except ET.ParseError as error:
        print("ERROR: Could not parse XML.")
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

        primary_element = entry.find(
            f"{ARXIV}primary_category"
        )

        primary_category = (
            primary_element.get("term", "")
            if primary_element is not None
            else ""
        )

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

        paper = {
            "paper_id": paper_id,
            "versioned_id": versioned_id,
            "title": get_text(entry, f"{ATOM}title"),
            "abstract": get_text(entry, f"{ATOM}summary"),
            "authors": authors,
            "published": get_text(entry, f"{ATOM}published"),
            "updated": get_text(entry, f"{ATOM}updated"),
            "categories": categories,
            "primary_category": primary_category,
            "doi": get_text(entry, f"{ARXIV}doi"),
            "journal_ref": get_text(entry, f"{ARXIV}journal_ref"),
            "comment": get_text(entry, f"{ARXIV}comment"),
            "paper_url": paper_url,
            "license_status": "not_verified",
            "source": "arXiv"
        }

        papers.append(paper)

    json_path = (
        REFERENCE_DIR / "m1_4_targeted_paper_candidates.json"
    )

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(
            papers,
            file,
            indent=4,
            ensure_ascii=False
        )

    csv_path = (
        REFERENCE_DIR / "m1_4_targeted_paper_candidates.csv"
    )

    fields = list(papers[0].keys()) if papers else []

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        if fields:
            writer = csv.DictWriter(
                file,
                fieldnames=fields
            )

            writer.writeheader()

            for paper in papers:
                row = paper.copy()
                row["authors"] = "; ".join(row["authors"])
                row["categories"] = "; ".join(row["categories"])
                writer.writerow(row)

    print("\n" + "=" * 70)
    print("TARGETED COLLECTION SUMMARY")
    print("=" * 70)

    print("Total matching records reported by arXiv:", total_available)
    print("Records returned:", len(entries))
    print("Unique candidate papers:", len(papers))

    print("\nFirst five targeted candidates:")

    for index, paper in enumerate(papers[:5], start=1):
        print(f"\n{index}. {paper['title']}")
        print("   ID:", paper["paper_id"])
        print("   Published:", paper["published"])
        print("   Primary category:", paper["primary_category"])
        print("   All categories:", ", ".join(paper["categories"]))

    print("\nOutput files:")
    print("1.", json_path)
    print("2.", csv_path)
    print("3.", raw_xml_path)

    print("\nLicence verification: Pending.")
    print("Duplicate checking: Pending.")
    print("Manual relevance review: Pending.")

    print("\nTARGETED METADATA COLLECTION COMPLETED")


if __name__ == "__main__":
    collect_papers()
