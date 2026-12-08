
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    ROOT / "reference" /
    "m1_4_targeted_relevance_screening.csv"
)

OUTPUT_FILE = (
    ROOT / "reference" /
    "m1_4_manual_review_shortlist.csv"
)

MAX_PAPERS = 30


def main():
    print("=" * 70)
    print("M1.4 MANUAL REVIEW SHORTLIST")
    print("=" * 70)

    if not INPUT_FILE.exists():
        print("ERROR: Screening CSV not found.")
        return

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        papers = list(csv.DictReader(file))

    # Consider HIGH-relevance papers first.
    high_papers = [
        paper for paper in papers
        if paper["screening_level"] == "HIGH"
        and paper["arxiv_id"].strip()
        and paper["title"].strip()
        and paper["abstract"].strip()
    ]

    # Preserve screening order.
    shortlist = high_papers[:MAX_PAPERS]

    if not shortlist:
        print("No eligible HIGH-relevance papers found.")
        return

    fieldnames = [
        "arxiv_id",
        "versioned_id",
        "title",
        "published",
        "primary_category",
        "relevance_score",
        "matched_groups",
        "abstract",
        "manual_review_decision",
        "reviewer_notes",
        "license_status",
        "final_selection_status"
    ]

    output_rows = []

    for paper in shortlist:
        output_rows.append({
            "arxiv_id": paper["arxiv_id"],
            "versioned_id": paper["versioned_id"],
            "title": paper["title"],
            "published": paper["published"],
            "primary_category": paper["primary_category"],
            "relevance_score": paper["relevance_score"],
            "matched_groups": paper["matched_groups"],
            "abstract": paper["abstract"],
            "manual_review_decision": "PENDING",
            "reviewer_notes": "",
            "license_status": "PENDING",
            "final_selection_status": "NOT_APPROVED"
        })

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )
        writer.writeheader()
        writer.writerows(output_rows)

    print("\nSCREENING COUNTS")
    print("-" * 70)
    print("All targeted papers:", len(papers))
    print("HIGH-relevance papers:", len(high_papers))
    print("Shortlisted for manual review:", len(shortlist))

    print("\nSHORTLIST")
    print("-" * 70)

    for index, paper in enumerate(shortlist, start=1):
        print(f"\n{index}. {paper['title']}")
        print("   arXiv ID:", paper["arxiv_id"])
        print("   Score:", paper["relevance_score"], "/ 6")

    print("\nOutput saved:")
    print(OUTPUT_FILE)

    print("\nIMPORTANT:")
    print("This is only a manual-review shortlist.")
    print("No paper is approved for the final test set.")
    print("Licence verification remains pending.")


if __name__ == "__main__":
    main()
