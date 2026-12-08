
import csv
import json
import re
from pathlib import Path
from collections import Counter

PROJECT_DIR = Path(__file__).resolve().parent.parent
REFERENCE_DIR = PROJECT_DIR / "reference"

INPUT_FILE = REFERENCE_DIR / "m1_4_recent_paper_candidates.json"
OUTPUT_FILE = REFERENCE_DIR / "m1_4_relevance_screening.csv"

# Five preliminary research relevance dimensions
KEYWORD_GROUPS = {
    "summarization": [
        "summarization",
        "summarize",
        "summarized",
        "summary",
        "abstractive",
        "extractive"
    ],

    "scientific_literature": [
        "scientific paper",
        "research paper",
        "scholarly",
        "academic paper",
        "scientific literature",
        "literature review",
        "related work"
    ],

    "limitations_and_gaps": [
        "limitation",
        "research gap",
        "gap identification",
        "future work",
        "shortcoming",
        "weakness"
    ],

    "retrieval_and_multi_document": [
        "retrieval-augmented",
        "retrieval augmented",
        "rag",
        "multi-document",
        "cross-document",
        "evidence synthesis",
        "information retrieval"
    ],

    "transformers_and_language_models": [
        "transformer",
        "large language model",
        "language model",
        "llm",
        "t5",
        "bart",
        "pegasus",
        "encoder-decoder"
    ]
}


def find_keyword_matches(text, keywords):
    """Find keyword occurrences using case-insensitive matching."""

    matches = []

    for keyword in keywords:
        pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"

        if re.search(pattern, text, flags=re.IGNORECASE):
            matches.append(keyword)

    return matches


def main():

    print("=" * 70)
    print("M1.4 RESEARCH PAPER RELEVANCE SCREENING")
    print("=" * 70)

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        papers = json.load(file)

    results = []

    for paper in papers:

        title = paper.get("title", "")
        abstract = paper.get("abstract", "")

        combined_text = title + " " + abstract

        group_matches = {}

        for group, keywords in KEYWORD_GROUPS.items():

            matches = find_keyword_matches(
                combined_text,
                keywords
            )

            group_matches[group] = matches

        matched_groups = [
            group
            for group, matches in group_matches.items()
            if matches
        ]

        score = len(matched_groups)

        if score >= 3:
            screening_level = "HIGH"
        elif score == 2:
            screening_level = "MEDIUM"
        else:
            screening_level = "LOW"

        results.append({
            "paper_id": paper.get("paper_id", ""),
            "title": title,
            "published": paper.get("published", ""),
            "primary_category": paper.get("primary_category", ""),
            "categories": "; ".join(
                paper.get("categories", [])
            ),
            "relevance_score": score,
            "screening_level": screening_level,
            "matched_groups": "; ".join(matched_groups),
            "matched_keywords": "; ".join(
                keyword
                for matches in group_matches.values()
                for keyword in matches
            ),
            "abstract": abstract,
            "paper_url": paper.get("paper_url", ""),
            "manual_decision": "pending_review",
            "reviewer_notes": ""
        })

    # Sort by preliminary score, then publication date
    results.sort(
        key=lambda item: (
            item["relevance_score"],
            item["published"]
        ),
        reverse=True
    )

    fieldnames = list(results[0].keys()) if results else []

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    levels = Counter(
        item["screening_level"]
        for item in results
    )

    print("\nTOTAL PAPERS SCREENED:", len(results))

    print("\nPRELIMINARY RELEVANCE DISTRIBUTION")

    for level in ["HIGH", "MEDIUM", "LOW"]:
        print(f"{level}: {levels.get(level, 0)}")

    print("\nTOP 10 PRELIMINARY CANDIDATES")

    for index, paper in enumerate(results[:10], start=1):

        print(f"\n{index}. {paper['title']}")
        print("   ID:", paper["paper_id"])
        print("   Score:", paper["relevance_score"], "/ 5")
        print("   Level:", paper["screening_level"])
        print("   Groups:", paper["matched_groups"])

    print("\nOUTPUT FILE:")
    print(OUTPUT_FILE)

    print("\nIMPORTANT:")
    print("This is keyword-based preliminary screening.")
    print("No papers have been approved or excluded.")
    print("Manual relevance review is still required.")

    print("\nM1.4 RELEVANCE SCREENING COMPLETED")


if __name__ == "__main__":
    main()
