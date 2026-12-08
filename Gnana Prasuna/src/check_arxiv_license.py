
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

ARTICLE_ID = "1405.3379"

BASE_URL = "https://oaipmh.arxiv.org/oai"

PARAMETERS = {
    "verb": "GetRecord",
    "identifier": f"oai:arXiv.org:{ARTICLE_ID}",
    "metadataPrefix": "arXiv"
}

OUTPUT_FILE = Path(
    "reference/arxiv_1405.3379_oai.xml"
)


def check_license():

    query = urllib.parse.urlencode(PARAMETERS)
    url = f"{BASE_URL}?{query}"

    print("ARXIV ARTICLE LICENCE VERIFICATION")
    print("Article ID:", ARTICLE_ID)
    print("\nConnecting to official arXiv OAI-PMH service...")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ResearchPaperProject/1.0"}
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        xml_data = response.read()

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_FILE.write_bytes(xml_data)

    print("Metadata response saved:", OUTPUT_FILE)

    root = ET.fromstring(xml_data)

    errors = [
        element.text
        for element in root.iter()
        if element.tag.split("}")[-1] == "error"
    ]

    if errors:
        print("\nOAI-PMH ERROR:")
        for error in errors:
            print(error)
        return

    metadata_elements = [
        element
        for element in root.iter()
        if element.tag.split("}")[-1] == "metadata"
    ]

    if not metadata_elements:
        print("No metadata found.")
        return

    metadata = metadata_elements[0]

    print("\nARTICLE METADATA:")

    for element in metadata.iter():

        tag = element.tag.split("}")[-1]
        value = (element.text or "").strip()

        if value and tag in [
            "id",
            "created",
            "updated",
            "title",
            "license",
            "doi",
            "journal-ref"
        ]:
            print(f"{tag}: {value}")

    licenses = [
        (element.text or "").strip()
        for element in metadata.iter()
        if element.tag.split("}")[-1] == "license"
        and (element.text or "").strip()
    ]

    print("\nLICENCE RESULT:")

    if licenses:
        for license_url in licenses:
            print("Licence URL:", license_url)
    else:
        print("No explicit licence element found.")
        print("Manual verification is required.")

    print("\nVerification lookup completed.")
    print("Check the article page and licence terms before approval.")


if __name__ == "__main__":
    try:
        check_license()
    except Exception as error:
        print("\nERROR:", error)
