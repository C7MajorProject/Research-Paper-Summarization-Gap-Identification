
import csv
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "reference"

SHORTLIST_FILE = REFERENCE / "m1_4_manual_review_shortlist.csv"
OUTPUT_FILE = REFERENCE / "M1_4_MANUAL_SCREENING_REPORT.md"


def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def clean(value):
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def main():
    papers = read_csv(SHORTLIST_FILE)

    if len(papers) != 30:
        raise ValueError(
            f"Expected 30 manually reviewed papers, found {len(papers)}."
        )

    decisions = Counter(
        paper["manual_review_decision"].strip().upper()
        for paper in papers
    )
    licences = Counter(
        paper["license_status"].strip().upper()
        for paper in papers
    )
    final_status = Counter(
        paper["final_selection_status"].strip().upper()
        for paper in papers
    )

    if decisions != Counter({"INCLUDE": 8, "MAYBE": 15, "EXCLUDE": 7}):
        raise ValueError(
            f"Unexpected screening counts: {dict(decisions)}"
        )

    if licences != Counter({"PENDING": 30}):
        raise ValueError(
            f"Unexpected licence status counts: {dict(licences)}"
        )

    if final_status != Counter({"NOT_APPROVED": 30}):
        raise ValueError(
            f"Unexpected final selection status counts: {dict(final_status)}"
        )

    lines = []

    lines.append("# M1.4 — Recent Research Paper Collection and Manual Screening Report")
    lines.append("")
    lines.append(f"Report generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("")
    lines.append("## 1. Objective")
    lines.append("")
    lines.append(
        "M1.4 investigates recent research papers that may support the development "
        "and evaluation of the Research Paper Summarization and Gap Identification "
        "Using Transformers project. The collection focuses on scientific literature "
        "summarization, research-paper understanding, evidence retrieval, literature "
        "review generation, limitations, and research-gap identification."
    )
    lines.append("")
    lines.append("## 2. Collection scope")
    lines.append("")
    lines.append("- Source: arXiv metadata.")
    lines.append("- Publication window: 2026-01-01 through 2026-10-31 UTC.")
    lines.append("- Target category tags: cs.CL, cs.AI, cs.LG, cs.IR.")
    lines.append("- Broad collection: newest-first metadata search, maximum 200 records.")
    lines.append("- Targeted collection: 22 topic-specific search expressions, maximum 200 records.")
    lines.append("- Collection stage: metadata and abstracts only; PDFs have not been downloaded.")
    lines.append("")
    lines.append("## 3. Collection results")
    lines.append("")
    lines.append("| Collection | Records |")
    lines.append("|---|---:|")
    lines.append("| Broad arXiv collection | 200 |")
    lines.append("| Targeted arXiv collection | 200 |")
    lines.append("| Unique targeted records | 200 |")
    lines.append("| Overlap between broad and targeted collections | 0 |")
    lines.append("")
    lines.append(
        "The targeted collection contained 200 unique records. All were within "
        "the selected date window and had at least one target category tag. "
        "The primary category was not always one of the target categories."
    )
    lines.append("")
    lines.append(
        "The zero overlap refers only to the two collected arXiv metadata pools. "
        "It does not establish that the papers are absent from earlier datasets, "
        "the previous 28-paper project collection, or Transformer model pretraining."
    )
    lines.append("")
    lines.append("## 4. Targeted relevance screening")
    lines.append("")
    lines.append("A preliminary keyword-based screening was applied using six groups:")
    lines.append("")
    lines.append(
        "1. Summarization\n"
        "2. Scientific literature\n"
        "3. Limitations and research gaps\n"
        "4. Retrieval and multi-document processing\n"
        "5. Transformers and language models\n"
        "6. Evaluation and benchmarking"
    )
    lines.append("")
    lines.append("| Preliminary relevance level | Records |")
    lines.append("|---|---:|")
    lines.append("| HIGH | 60 |")
    lines.append("| MEDIUM | 123 |")
    lines.append("| LOW | 17 |")
    lines.append("| **Total** | **200** |")
    lines.append("")
    lines.append(
        "These relevance levels are keyword-screening results, not final paper "
        "acceptance decisions. Abstract-level manual review is required."
    )
    lines.append("")
    lines.append("## 5. Manual abstract review")
    lines.append("")
    lines.append(
        "The first 30 HIGH-relevance candidates were selected for manual abstract "
        "review. Each abstract was assessed for its relevance to scientific paper "
        "summarization, scientific document understanding, evidence-grounded "
        "synthesis, limitations, and research-gap identification."
    )
    lines.append("")
    lines.append("| Manual decision | Papers |")
    lines.append("|---|---:|")
    lines.append(f"| INCLUDE | {decisions['INCLUDE']} |")
    lines.append(f"| MAYBE | {decisions['MAYBE']} |")
    lines.append(f"| EXCLUDE | {decisions['EXCLUDE']} |")
    lines.append(f"| **Total reviewed** | **{len(papers)}** |")
    lines.append("")
    lines.append("### 5.1 Paper-level decisions")
    lines.append("")
    lines.append("| No. | arXiv ID | Title | Decision | Reviewer notes |")
    lines.append("|---:|---|---|---|---|")

    for index, paper in enumerate(papers, start=1):
        lines.append(
            f"| {index} "
            f"| {clean(paper.get('arxiv_id'))} "
            f"| {clean(paper.get('title'))} "
            f"| {clean(paper.get('manual_review_decision'))} "
            f"| {clean(paper.get('reviewer_notes'))} |"
        )

    lines.append("")
    lines.append("## 6. Licence and final-selection status")
    lines.append("")
    lines.append("| Status field | Status | Papers |")
    lines.append("|---|---|---:|")

    for status, count in sorted(licences.items()):
        lines.append(f"| Licence verification | {status} | {count} |")

    for status, count in sorted(final_status.items()):
        lines.append(f"| Final selection | {status} | {count} |")

    lines.append("")
    lines.append(
        "No paper in the 30-paper shortlist has yet received final approval. "
        "All licence statuses remain PENDING, and all final selection statuses "
        "remain NOT_APPROVED. Abstract relevance does not establish permission "
        "to download, process, train on, or redistribute the full text."
    )
    lines.append("")
    lines.append("## 7. Current limitations")
    lines.append("")
    lines.append(
        "- The manual decisions are based on abstracts, not full-text inspection.\n"
        "- The INCLUDE, MAYBE, and EXCLUDE labels are preliminary screening decisions.\n"
        "- No full-text PDF download or full-text quality assessment has been completed.\n"
        "- Article-specific licence and reuse permissions have not been verified.\n"
        "- The shortlist is limited to the first 30 HIGH-relevance candidates; "
        "the remaining HIGH candidates have not yet received manual review.\n"
        "- The two arXiv collection pools having zero overlap does not prove "
        "independence from existing datasets or model pretraining.\n"
        "- Recent publication dates reduce some benchmark-overlap risks but do "
        "not prove that a pretrained model has never encountered a paper."
    )
    lines.append("")
    lines.append("## 8. Next steps")
    lines.append("")
    lines.append(
        "1. Review the remaining HIGH-relevance candidates if additional papers are needed.\n"
        "2. Inspect the full text of suitable INCLUDE and MAYBE papers.\n"
        "3. Verify each paper's official article-specific licence and permitted reuse.\n"
        "4. Record separate permissions for downloading, text extraction, "
        "preprocessing, model training, and redistribution where applicable.\n"
        "5. Compare selected paper IDs and available identifiers against the "
        "previous 28-paper collection and all training/validation datasets.\n"
        "6. Document the training-data and cutoff uncertainty of each pretrained model.\n"
        "7. Approve only papers that pass relevance, full-text quality, and licence checks."
    )
    lines.append("")
    lines.append("## 9. Conclusion")
    lines.append("")
    lines.append(
        "M1.4 has completed the broad and targeted metadata collection, preliminary "
        "keyword relevance screening, and manual abstract review of 30 candidates. "
        "The reviewed shortlist contains 8 INCLUDE, 15 MAYBE, and 7 EXCLUDE decisions. "
        "This is a screening milestone, not a finalized or contamination-free test set. "
        "Full-text inspection, licence verification, and dataset/model contamination "
        "checks remain necessary before final selection."
    )
    lines.append("")

    OUTPUT_FILE.write_text("\n".join(lines), encoding="utf-8")

    print("=" * 75)
    print("M1.4 MANUAL SCREENING REPORT CREATED")
    print("=" * 75)
    print("Total reviewed:", len(papers))
    print("INCLUDE:", decisions["INCLUDE"])
    print("MAYBE:", decisions["MAYBE"])
    print("EXCLUDE:", decisions["EXCLUDE"])
    print("Licence status:", dict(licences))
    print("Final selection status:", dict(final_status))
    print("Report:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
