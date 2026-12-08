import xml.etree.ElementTree as ET
from pathlib import Path

FILES = [
    "reference/arxivraw_nlin_0608019.xml",
    "reference/arxivraw_hep-ph_0605279.xml"
]


def local_name(tag):
    return tag.split("}")[-1]


def inspect_xml(file_path):

    print("\n" + "=" * 65)
    print("FILE:", file_path)
    print("=" * 65)

    path = Path(file_path)

    if not path.exists():
        print("ERROR: File not found")
        return

    root = ET.parse(path).getroot()

    print("\nROOT ELEMENT:", local_name(root.tag))

    print("\nALL XML TAGS AND VALUES:")

    for element in root.iter():

        tag = local_name(element.tag)
        value = (element.text or "").strip()

        if value:
            print(f"{tag}: {value[:300]}")

        if element.attrib:
            print(f"{tag} ATTRIBUTES:", element.attrib)

    print("\nLICENCE-RELATED INFORMATION:")

    found = False

    for element in root.iter():

        tag = local_name(element.tag).lower()

        if any(word in tag for word in [
            "license", "licence", "rights", "version", "date"
        ]):
            found = True
            print(
                local_name(element.tag),
                ":",
                (element.text or "").strip()
            )

    if not found:
        print("No licence, rights, version or date tags found.")

    print("\nXML INSPECTION COMPLETED.")


def main():

    for file_path in FILES:
        inspect_xml(file_path)


if __name__ == "__main__":
    main()