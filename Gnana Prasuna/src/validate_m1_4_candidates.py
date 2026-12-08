
import json
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

PROJECT_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_DIR / "reference" / "m1_4_recent_paper_candidates.json"

TARGET_CATEGORIES = {"cs.CL", "cs.AI", "cs.LG", "cs.IR"}

START_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)
END_DATE = datetime(2026, 10, 31, 23, 59, 59, tzinfo=timezone.utc)

with INPUT_FILE.open("r", encoding="utf-8") as file:
    papers = json.load(file)

primary_counts = Counter()
category_counts = Counter()

matching_category_count = 0
outside_date_count = 0
missing_date_count = 0
valid_date_count = 0

for paper in papers:

    primary = paper.get("primary_category", "")
    primary_counts[primary or "MISSING"] += 1

    categories = set(paper.get("categories", []))

    for category in categories:
        category_counts[category] += 1

    if categories.intersection(TARGET_CATEGORIES):
        matching_category_count += 1

    published = paper.get("published", "")

    if not published:
        missing_date_count += 1
        continue

    try:
        published_date = datetime.fromisoformat(
            published.replace("Z", "+00:00")
        )

        if START_DATE <= published_date <= END_DATE:
            valid_date_count += 1
        else:
            outside_date_count += 1

    except ValueError:
        missing_date_count += 1

print("=" * 65)
print("M1.4 CANDIDATE VALIDATION REPORT")
print("=" * 65)

print("\nTOTAL RECORDS:", len(papers))

print("\n1. PRIMARY CATEGORY DISTRIBUTION")
for category, count in primary_counts.most_common():
    print(f"{category}: {count}")

print("\n2. ALL CATEGORY TAG DISTRIBUTION")
for category, count in category_counts.most_common():
    print(f"{category}: {count}")

print("\n3. TARGET CATEGORY CHECK")
print("Target categories:", ", ".join(sorted(TARGET_CATEGORIES)))
print("Papers with at least one target category:", matching_category_count)
print("Papers without any target category:", len(papers) - matching_category_count)

print("\n4. PUBLICATION DATE CHECK")
print("Within selected date range:", valid_date_count)
print("Outside selected date range:", outside_date_count)
print("Missing or invalid dates:", missing_date_count)

print("\n5. FIRST FIVE RECORDS")

for index, paper in enumerate(papers[:5], start=1):
    print(f"\n{index}. {paper.get('title', '')}")
    print("   ID:", paper.get("paper_id", ""))
    print("   Published:", paper.get("published", ""))
    print("   Primary category:", paper.get("primary_category", ""))
    print("   All categories:", ", ".join(paper.get("categories", [])))

print("\n" + "=" * 65)
print("VALIDATION INSPECTION COMPLETED")
print("No candidate records have been modified.")
print("=" * 65)
