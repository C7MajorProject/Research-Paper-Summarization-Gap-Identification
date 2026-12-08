import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

ARTICLES = [
    "nlin/0608019",
    "hep-ph/0605279"
]

BASE_URL = "https://oaipmh.arxiv.org/oai"


def get_tag(element):
    return element.tag.split("}")[-1]


def inspect_article(article_id):

    safe_id = article_id.replace("/", "_")

    params = {
        "verb": "GetRecord",
        "identifier": f"oai:arXiv.org:{article_id}",
        "metadataPrefix": "arXivRaw"
    }

    url = BASE_URL + "?" + urllib.parse.urlencode(params)

    print("\n" + "=" * 55)
    print("ARTICLE:", article_id)
    print("=" * 55)

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ResearchPaperProject/1.0"}
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        xml_data = response.read()

    output = Path(
        f"reference/arxivraw_{safe_id}.xml"
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(xml_data)

    print("XML saved:", output)

    root = ET.fromstring(xml_data)

    for element in root.iter():

        tag = get_tag(element)
        value = (element.text or "").strip()

        if value and tag in [
            "id",
            "created",
            "updated",
            "title",
            "license",
            "version"
        ]:
            print(f"{tag}: {value}")

    errors = [
        (element.text or "").strip()
        for element in root.iter()
        if get_tag(element) == "error"
    ]

    if errors:
        print("OAI ERROR:", errors)


def main():

    for article_id in ARTICLES:

        try:
            inspect_article(article_id)

        except Exception as error:
            print("ERROR:", error)


if __name__ == "__main__":
    main()