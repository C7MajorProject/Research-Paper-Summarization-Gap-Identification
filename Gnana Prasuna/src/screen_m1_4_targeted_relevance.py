
import json
import csv
import re
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = ROOT / "reference" / "m1_4_targeted_paper_candidates.json"
OUTPUT_FILE = ROOT / "reference" / "m1_4_targeted_relevance_screening.csv"

KEYWORD_GROUPS = {
    "summarization": [
        "summarization", "summarisation", "summary",
        "summaries", "abstractive", "extractive"
    ],
    "scientific_literature": [
        "scientific literature", "research paper",
        "scientific paper", "academic paper",
        "scholarly", "literature review"
    ],
    "limitations_and_gaps": [
        "limitation", "limitations", "research gap",
        "knowledge gap", "future work", "future direction",
        "open problem"
    ],
    "retrieval_and_multi_document": [
        "multi-document", "multiple documents",
        "document retrieval", "retrieval augmented",
        "rag", "evidence synthesis", "citation-aware"
    ],
    "transformers_and_language_models": [
        "transformer", "bart", "pegasus", "t5",
        "large language model", "llm", "encoder-decoder"
    ],
    "evaluation_and_benchmarking": [
        "benchmark", "evaluation", "dataset",
        "rouge", "human evaluation", "automatic evaluation"
    ]
}


def normalize_text(value):
    if not value:
        return ""
    return re.sub(r"\s+", " ", str(value).lower()).strip()


def main():
    print("=" * 70)
    print("M1.4 TARGETED PAPER RELEVANCE SCREENING")
    print("=" * 70)

    if not INPUT_FILE.exists():
        print("ERROR: Targeted candidate JSON file not found:")
        print(INPUT_FILE)
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        papers = data.get("papers", [])
    elif isinstance(data, list):
        papers = data
    else:
        print("ERROR: Unexpected JSON structure.")
        return

    results = []

    for paper in papers:
        title = paper.get("title", "")
        abstract = paper.get("abstract", "")

        combined_text = normalize_text(title + " " + abstract)

        matched_groups = []
        matched_terms = []

        for group_name, keywords in KEYWORD_GROUPS.items():
            group_matches = [
                keyword for keyword in keywords
                if keyword in combined_text
            ]

            if group_matches:
                matched_groups.append(group_name)
                matched_terms.extend(group_matches)

        score = len(matched_groups)

        if score >= 4:
            screening_level = "HIGH"
        elif score >= 2:
            screening_level = "MEDIUM"
        else:
            screening_level = "LOW"

        results.append({
            "arxiv_id": paper.get("paper_id", ""),
            "versioned_id": paper.get("versioned_id", ""),
            "title": title,
            "published": paper.get("published", ""),
            "primary_category": paper.get("primary_category", ""),
            "relevance_score": score,
            "screening_level": screening_level,
            "matched_groups": "; ".join(matched_groups),
            "matched_keywords": "; ".join(sorted(set(matched_terms))),
            "abstract": abstract,
            "manual_review_status": "PENDING"
        })

    results.sort(
        key=lambda item: (
            item["relevance_score"],
            item["published"]
        ),
        reverse=True
    )

    fieldnames = [
        "arxiv_id",
        "versioned_id",
        "title",
        "published",
        "primary_category",
        "relevance_score",
        "screening_level",
        "matched_groups",
        "matched_keywords",
        "abstract",
        "manual_review_status"
    ]

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    counts = Counter(
        item["screening_level"] for item in results
    )

    print("\nSCREENING SUMMARY")
    print("-" * 70)
    print("Total targeted papers:", len(results))
    print("HIGH relevance:", counts["HIGH"])
    print("MEDIUM relevance:", counts["MEDIUM"])
    print("LOW relevance:", counts["LOW"])

    print("\nTOP 15 CANDIDATES FOR MANUAL REVIEW")
    print("-" * 70)

    for index, paper in enumerate(results[:15], start=1):
        print(f"\n{index}. {paper['title']}")
        print("   arXiv ID:", paper["arxiv_id"])
        print("   Score:", paper["relevance_score"], "/ 6")
        print("   Level:", paper["screening_level"])
        print("   Matched groups:", paper["matched_groups"])

    print("\nOutput saved:")
    print(OUTPUT_FILE)

    print("\nIMPORTANT:")
    print("- Keyword matching is preliminary screening only.")
    print("- HIGH does not mean the paper is approved.")
    print("- Every selected paper requires manual abstract review.")
    print("- No paper has been approved or excluded by this script.")


if __name__ == "__main__":
    main()
