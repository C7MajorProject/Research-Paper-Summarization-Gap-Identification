
import json
import csv
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

PROJECT_DIR = Path(__file__).resolve().parent.parent
REFERENCE_DIR = PROJECT_DIR / "reference"

BROAD_FILE = REFERENCE_DIR / "m1_4_recent_paper_candidates.json"
TARGETED_FILE = REFERENCE_DIR / "m1_4_targeted_paper_candidates.json"

OVERLAP_FILE = REFERENCE_DIR / "m1_4_collection_overlap.csv"

TARGET_CATEGORIES = {"cs.CL", "cs.AI", "cs.LG", "cs.IR"}

START_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)
END_DATE = datetime(2026, 10, 31, 23, 59, 59, tzinfo=timezone.utc)


def load_json(path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def main():

    print("=" * 70)
    print("M1.4 BROAD AND TARGETED COLLECTION COMPARISON")
    print("=" * 70)

    broad = load_json(BROAD_FILE)
    targeted = load_json(TARGETED_FILE)

    broad_ids = {
        paper.get("paper_id")
        for paper in broad
        if paper.get("paper_id")
    }

    targeted_ids = [
        paper.get("paper_id")
        for paper in targeted
        if paper.get("paper_id")
    ]

    targeted_id_set = set(targeted_ids)

    # Duplicate detection
    duplicate_ids = [
        paper_id
        for paper_id, count in Counter(targeted_ids).items()
        if count > 1
    ]

    # Overlap between broad and targeted collections
    overlap_ids = broad_ids.intersection(targeted_id_set)

    overlap_records = [
        paper for paper in targeted
        if paper.get("paper_id") in overlap_ids
    ]

    # Date and category validation
    valid_dates = 0
    invalid_dates = 0
    matching_categories = 0
    missing_categories = 0
    missing_titles = 0
    missing_abstracts = 0
    missing_ids = 0

    category_counts = Counter()

    for paper in targeted:

        if not paper.get("paper_id"):
            missing_ids += 1

        if not paper.get("title", "").strip():
            missing_titles += 1

        if not paper.get("abstract", "").strip():
            missing_abstracts += 1

        categories = set(paper.get("categories", []))

        for category in categories:
            category_counts[category] += 1

        if categories.intersection(TARGET_CATEGORIES):
            matching_categories += 1
        else:
            missing_categories += 1

        published = paper.get("published", "")

        try:
            published_date = datetime.fromisoformat(
                published.replace("Z", "+00:00")
            )

            if START_DATE <= published_date <= END_DATE:
                valid_dates += 1
            else:
                invalid_dates += 1

        except (ValueError, TypeError):
            invalid_dates += 1

    # Save overlap records without modifying either source collection
    fields = [
        "paper_id",
        "title",
        "published",
        "primary_category",
        "categories",
        "paper_url"
    ]

    with OVERLAP_FILE.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for paper in overlap_records:

            writer.writerow({
                "paper_id": paper.get("paper_id", ""),
                "title": paper.get("title", ""),
                "published": paper.get("published", ""),
                "primary_category": paper.get("primary_category", ""),
                "categories": "; ".join(
                    paper.get("categories", [])
                ),
                "paper_url": paper.get("paper_url", "")
            })

    print("\n1. COLLECTION SIZES")
    print("Broad collection:", len(broad))
    print("Targeted collection:", len(targeted))

    print("\n2. DUPLICATE CHECK WITHIN TARGETED COLLECTION")
    print("Unique targeted IDs:", len(targeted_id_set))
    print("Duplicate ID count:", len(duplicate_ids))

    for paper_id in duplicate_ids[:10]:
        print("Duplicate:", paper_id)

    print("\n3. OVERLAP BETWEEN COLLECTIONS")
    print("Common paper IDs:", len(overlap_ids))
    print("Targeted-only unique IDs:", len(targeted_id_set - broad_ids))

    print("\nFirst five overlapping papers:")

    for paper in overlap_records[:5]:
        print("-", paper.get("paper_id"), "|", paper.get("title"))

    print("\n4. TARGETED PUBLICATION DATE VALIDATION")
    print("Within selected date range:", valid_dates)
    print("Outside or invalid dates:", invalid_dates)

    print("\n5. TARGET CATEGORY VALIDATION")
    print("Papers with target categories:", matching_categories)
    print("Papers without target categories:", missing_categories)

    print("\n6. METADATA COMPLETENESS")
    print("Missing IDs:", missing_ids)
    print("Missing titles:", missing_titles)
    print("Missing abstracts:", missing_abstracts)

    print("\n7. TARGETED PRIMARY CATEGORY DISTRIBUTION")

    for category, count in Counter(
        paper.get("primary_category", "MISSING")
        for paper in targeted
    ).most_common():
        print(f"{category}: {count}")

    print("\n8. MOST COMMON CATEGORY TAGS")

    for category, count in category_counts.most_common(10):
        print(f"{category}: {count}")

    print("\nOverlap report saved:")
    print(OVERLAP_FILE)

    print("\nIMPORTANT:")
    print("No original collection has been modified.")
    print("No papers have been approved or excluded.")

    print("\nM1.4 COLLECTION COMPARISON COMPLETED")


if __name__ == "__main__":
    main()
