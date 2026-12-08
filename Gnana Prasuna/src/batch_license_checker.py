import csv
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

INPUT_FILE = Path("reference/license_check_input.csv")
OUTPUT_FILE = Path("reference/batch_license_results.csv")

ARXIV_URL = "https://oaipmh.arxiv.org/oai"
PMC_URL = "https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/"

HEADERS = {
    "User-Agent": "ResearchPaperProject/1.0 (academic research)"
}


def local_name(tag):
    return tag.split("}")[-1]


def get_xml(url):
    request = urllib.request.Request(url, headers=HEADERS)

    with urllib.request.urlopen(request, timeout=60) as response:
        return ET.fromstring(response.read())


def get_values(root, tag_names):
    values = []

    for element in root.iter():
        if local_name(element.tag) in tag_names:
            value = (element.text or "").strip()

            if value and value not in values:
                values.append(value)

    return values
def check_arxiv(article_id):

    # Convert old arXiv IDs into category/number format.
    if "/" not in article_id:
        if article_id.startswith("hep-ph"):
            article_id = "hep-ph/" + article_id[len("hep-ph"):]

        elif article_id.startswith("nlin"):
            article_id = "nlin/" + article_id[len("nlin"):]

    params = {
        "verb": "GetRecord",
        "identifier": f"oai:arXiv.org:{article_id}",
        "metadataPrefix": "arXiv"
    }

    url = ARXIV_URL + "?" + urllib.parse.urlencode(params)

    root = get_xml(url)

    errors = get_values(root, ["error"])

    if errors:
        return "", "", "api_error", "; ".join(errors)

    licenses = get_values(root, ["license"])
    titles = get_values(root, ["title"])

    if not licenses:
        return (
            titles[0] if titles else "",
            "",
            "pending_review",
            "No explicit licence found in metadata."
        )

    license_url = licenses[0]

    if "nonexclusive-distrib/1.0" in license_url:
        status = "excluded_unclear"
        notes = (
            "Default arXiv distribution licence; "
            "downstream reuse permission not established."
        )
    else:
        status = "pending_review"
        notes = (
            "Licence retrieved; review its terms and "
            "the applicable article version."
        )

    return (
        titles[0] if titles else "",
        license_url,
        status,
        notes
    )

    license_url = licenses[0]

    if "nonexclusive-distrib/1.0" in license_url:
        status = "excluded_unclear"
        notes = "Default arXiv distribution licence; downstream reuse permission not established."
    else:
        status = "pending_review"
        notes = "Licence retrieved; review its terms and the applicable article version."

    return (
        titles[0] if titles else "",
        license_url,
        status,
        notes
    )


def check_pubmed(article_id):
    # PMC OAI-PMH identifiers use the numerical part of the PMCID.
    pmc_number = article_id.upper().replace("PMC", "")

    params = {
        "verb": "GetRecord",
        "identifier": f"oai:pubmedcentral.nih.gov:{pmc_number}",
        "metadataPrefix": "oai_dc"
    }

    url = PMC_URL + "?" + urllib.parse.urlencode(params)
    root = get_xml(url)

    errors = get_values(root, ["error"])

    if errors:
        return "", "", "api_error", "; ".join(errors)

    rights = get_values(root, ["rights"])
    titles = get_values(root, ["title"])

    if not rights:
        return (
            titles[0] if titles else "",
            "",
            "pending_review",
            "No explicit rights statement found in Dublin Core metadata. Manual article review required."
        )

    rights_text = " | ".join(rights)

    return (
        titles[0] if titles else "",
        rights_text,
        "pending_review",
        "Rights metadata retrieved; inspect the article's full licence statement and conditions."
    )


def main():
    if not INPUT_FILE.exists():
        print("ERROR: Input CSV not found:", INPUT_FILE)
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        records = list(reader)

    results = []

    print("BATCH ARTICLE LICENCE CHECKER")
    print("=" * 55)
    print("Articles to check:", len(records))

    for index, record in enumerate(records, start=1):
        article_id = record["article_id"].strip()
        dataset = record["dataset"].strip()

        print(f"\n[{index}/{len(records)}] Checking {dataset}: {article_id}")

        try:
            if dataset.lower() == "arxiv":
                title, licence, status, notes = check_arxiv(article_id)

            elif dataset.lower() == "pubmed":
                title, licence, status, notes = check_pubmed(article_id)

            else:
                title = ""
                licence = ""
                status = "pending_review"
                notes = "Unknown dataset name."

        except Exception as error:
            title = ""
            licence = ""
            status = "api_error"
            notes = str(error)

        results.append({
            "article_id": article_id,
            "dataset": dataset,
            "paper_title": title,
            "licence_or_rights": licence,
            "verification_date": "2026-11-07",
            "status": status,
            "notes": notes
        })

        print("Status:", status)
        print("Licence/rights:", licence or "Not found")

        # Sequential requests; avoid sending rapid requests to PMC.
        time.sleep(1.1)

    columns = [
        "article_id",
        "dataset",
        "paper_title",
        "licence_or_rights",
        "verification_date",
        "status",
        "notes"
    ]

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)

    print("\n" + "=" * 55)
    print("BATCH LICENCE CHECK COMPLETED")
    print("Total checked:", len(results))
    print("Results saved:", OUTPUT_FILE)

    print("\nSTATUS SUMMARY:")

    for status in sorted(set(row["status"] for row in results)):
        count = sum(row["status"] == status for row in results)
        print(f"{status}: {count}")


if __name__ == "__main__":
    main()