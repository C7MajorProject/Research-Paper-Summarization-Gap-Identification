"""Batch C: build the 21-paper heading human-review sheet and evidence pack.

The expected headings come from PDF outlines and remain PROVISIONAL
(`human_verified=false`).  No validated P/R/F1 is produced here; the reviewer
must approve/change headings first, then metrics can be recomputed from the
approved column.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

import fitz  # noqa: E402
from rapidfuzz import fuzz  # noqa: E402

from csmc07.parsing.headings import normalize_heading, strip_numbering  # noqa: E402
from csmc07.parsing.pymupdf_parser import PyMuPdfParser  # noqa: E402

P2 = ROOT / "results" / "VALIDATION" / "phase2"
GOLD_PATH = P2 / "provisional_heading_gold.json"


def clean(text: str) -> str:
    s = strip_numbering(text or "").lower()
    return "".join(ch if (ch.isalnum() or ch.isspace()) else " " for ch in s).strip()


def match_headings(gold_headings: list[str], pred_headings: list[str]):
    used: set[int] = set()
    cursor = 0
    pairs = []
    for gold in gold_headings:
        best = None
        best_score = 0.0
        for j in range(cursor, len(pred_headings)):
            if j in used:
                continue
            a, b = clean(gold), clean(pred_headings[j])
            score = fuzz.ratio(a, b) if a and b else 0.0
            if score >= 90 and score > best_score:
                best = j
                best_score = score
                if score == 100:
                    break
        if best is not None:
            used.add(best)
            cursor = best + 1
            pairs.append((gold, best, best_score, pred_headings[best]))
        else:
            pairs.append((gold, None, 0.0, None))
    return pairs, used


def main() -> None:
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    parser = PyMuPdfParser()
    pack_papers = []
    sheet_rows = []
    summary_rows = []
    accs, ps, rs, fs = [], [], [], []

    for name, entry in gold["papers"].items():
        group = entry.get("group", "corpus")
        pdf_path = (
            ROOT / "Pavan" / name
            if group == "reference"
            else ROOT / "data" / "corpus_pdfs" / name
        )
        paper_id = entry.get("paper_id") or "p_000000000000"
        evidence = {
            "pdf_path": str(pdf_path.relative_to(ROOT)).replace("\\", "/")
            if pdf_path.exists()
            else None,
            "pdf_exists": pdf_path.exists(),
            "pdf_sha256": None,
            "page_count": None,
            "outline_entries": [],
        }
        if pdf_path.exists():
            evidence["pdf_sha256"] = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
            doc = fitz.open(str(pdf_path))
            try:
                evidence["page_count"] = doc.page_count
                evidence["outline_entries"] = [
                    {"level": lvl, "title": title, "page": page}
                    for lvl, title, page, *_ in (doc.get_toc() or [])
                ]
            finally:
                doc.close()

        t0 = time.perf_counter()
        parsed = parser.parse(str(pdf_path), paper_id) if pdf_path.exists() else None
        duration_ms = int((time.perf_counter() - t0) * 1000)

        gold_headings = [
            h
            for h in entry.get("toc_levels_1_2", [])
            if normalize_heading(h) != "references"
        ]
        pred_headings = [
            s.heading
            for s in (parsed.sections if parsed else [])
            if s.heading and s.heading_norm != "references"
        ]
        pairs, used = match_headings(gold_headings, pred_headings)
        matched = sum(1 for _, idx, _, _ in pairs if idx is not None)
        n_gold = len(gold_headings)
        n_pred = len(pred_headings)
        P = matched / n_pred if n_pred else None
        R = matched / n_gold if n_gold else None
        F1 = (2 * P * R / (P + R)) if (P and R) else (0.0 if matched or n_gold else None)
        accuracy = matched / n_gold if n_gold else None
        if n_gold:
            ps.append(P or 0.0)
            rs.append(R or 0.0)
            fs.append(F1 or 0.0)
            accs.append(accuracy or 0.0)

        paper_pack = {
            "paper_key": name,
            "group": group,
            "paper_id": paper_id,
            "human_verified": False,
            "gold_status": "provisional_pdf_outline_needs_human_review",
            "pdf_evidence": evidence,
            "expected_headings_provisional": gold_headings,
            "parser_predictions": [
                {
                    "section_index": idx,
                    "section_id": s.section_id,
                    "heading": s.heading,
                    "heading_norm": s.heading_norm,
                    "page_start": s.page_start,
                }
                for idx, s in enumerate(parsed.sections if parsed else [])
                if s.heading and s.heading_norm != "references"
            ],
            "provisional_metrics": {
                "n_expected": n_gold,
                "n_predicted": n_pred,
                "n_matched": matched,
                "heading_precision": P,
                "heading_recall": R,
                "heading_f1": F1,
                "section_split_accuracy_ordered": accuracy,
                "note": "Provisional only (PDF-outline reference, human_verified=false).",
            },
            "validated_metrics": None,
            "parser_duration_ms": duration_ms,
        }
        pack_papers.append(paper_pack)

        for gold_heading, idx, score, pred_heading in pairs:
            sheet_rows.append(
                {
                    "paper_key": name,
                    "group": group,
                    "pdf_path": evidence["pdf_path"],
                    "pdf_page_count": evidence["page_count"],
                    "expected_heading": gold_heading,
                    "expected_source": "PDF outline bookmark (provisional)",
                    "parser_heading": pred_heading or "",
                    "parser_section_index": idx if idx is not None else "",
                    "match_status": "matched" if idx is not None else "missing_from_parser",
                    "fuzzy_score": round(score, 1) if idx is not None else 0.0,
                    "reviewer_decision": "",
                    "reviewer_corrected_heading": "",
                    "reviewer_notes": "",
                    "human_verified": False,
                }
            )
        for idx, heading in enumerate(pred_headings):
            if idx in used:
                continue
            sheet_rows.append(
                {
                    "paper_key": name,
                    "group": group,
                    "pdf_path": evidence["pdf_path"],
                    "pdf_page_count": evidence["page_count"],
                    "expected_heading": "",
                    "expected_source": "PDF outline bookmark (provisional)",
                    "parser_heading": heading,
                    "parser_section_index": idx,
                    "match_status": "extra_in_parser",
                    "fuzzy_score": 0.0,
                    "reviewer_decision": "",
                    "reviewer_corrected_heading": "",
                    "reviewer_notes": "",
                    "human_verified": False,
                }
            )
        summary_rows.append(
            {
                "paper_key": name,
                "group": group,
                "pdf_path": evidence["pdf_path"],
                "pdf_sha256": evidence["pdf_sha256"],
                "page_count": evidence["page_count"],
                "n_expected_provisional": n_gold,
                "n_predicted": n_pred,
                "n_matched": matched,
                "heading_precision_provisional": P,
                "heading_recall_provisional": R,
                "heading_f1_provisional": F1,
                "section_split_accuracy_provisional": accuracy,
                "human_verified": False,
                "reviewer_approved": "",
                "reviewer_name": "",
                "review_date": "",
                "reviewer_signature": "",
                "review_notes": "",
            }
        )
        print(
            f"{name[:40]:40} acc={accuracy:.3f} matched={matched}/{n_gold} pred={n_pred}"
        )

    n = len(accs)
    means = {
        "n_papers": n,
        "mean_section_split_accuracy": sum(accs) / n if n else None,
        "mean_heading_precision": sum(ps) / n if n else None,
        "mean_heading_recall": sum(rs) / n if n else None,
        "mean_heading_f1": sum(fs) / n if n else None,
        "note": "Provisional PDF-outline reference; human_verified=false. Not validated.",
    }
    pack = {
        "schema": "heading-review-pack-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "gold_status": "provisional_needs_human_review",
        "human_verified": False,
        "reference_source": gold.get("reference_source"),
        "provisional_means": means,
        "validated_means": None,
        "approval_instructions": (
            "Review each row in heading_review_sheet.csv against the PDF listed in "
            "pdf_path. Enter approve/change/remove in reviewer_decision, fill "
            "reviewer_corrected_heading when changing, then set reviewer_approved=yes "
            "in heading_review_summary.csv and sign. Only after human approval may "
            "validated metrics be computed; do not cite provisional metrics as gold."
        ),
        "papers": pack_papers,
    }
    (P2 / "heading_review_pack.json").write_text(
        json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    sheet_fields = list(sheet_rows[0].keys()) if sheet_rows else []
    with (P2 / "heading_review_sheet.csv").open(
        "w", encoding="utf-8", newline=""
    ) as fh:
        writer = csv.DictWriter(fh, fieldnames=sheet_fields)
        writer.writeheader()
        writer.writerows(sheet_rows)

    summary_fields = list(summary_rows[0].keys()) if summary_rows else []
    with (P2 / "heading_review_summary.csv").open(
        "w", encoding="utf-8", newline=""
    ) as fh:
        writer = csv.DictWriter(fh, fieldnames=summary_fields)
        writer.writeheader()
        writer.writerows(summary_rows)

    readme = f"""# Heading gold human-review pack (Batch C)

Generated: {pack['created_at_utc']}

The 21-paper heading gold in `provisional_heading_gold.json` is **provisional**
(PDF outline/bookmarks) and `human_verified=false`. This pack is for human
review; it is not a validated gold set.

## Files

- `heading_review_sheet.csv` - one row per expected provisional heading plus
  `extra_in_parser` rows for parser headings absent from the outline. Columns:
  PDF path, expected heading, parser prediction, match status, fuzzy score,
  blank reviewer fields (`reviewer_decision`, `reviewer_corrected_heading`,
  `reviewer_notes`).
- `heading_review_summary.csv` - one row per paper with provisional P/R/F1 and
  ordered section-split accuracy, plus blank approval/signature fields.
- `heading_review_pack.json` - full evidence: PDF sha256/page count/outline
  entries with page numbers, expected headings, parser predictions with
  sections/pages, provisional metrics, and `validated_metrics: null`.

## Reviewer workflow

1. Open the PDF at `pdf_path` beside `heading_review_sheet.csv`.
2. For every row, enter `approve`, `change`, or `remove` in
   `reviewer_decision`; if `change`, fill `reviewer_corrected_heading`.
3. In `heading_review_summary.csv`, set `reviewer_approved=yes`, enter name,
   date and signature when the paper is reviewed.
4. Only after approval: recompute P/R/F1 against the approved headings and store
   them separately as validated metrics. Until then all metrics stay labelled
   `provisional` and `human_verified=false`.

## Current provisional means (NOT validated)

- papers: {n}
- mean ordered section-split accuracy: {means['mean_section_split_accuracy']:.4f}
- mean heading precision: {means['mean_heading_precision']:.4f}
- mean heading recall: {means['mean_heading_recall']:.4f}
- mean heading F1: {means['mean_heading_f1']:.4f}

## Known provisional-gold caveats

- PDF outlines omit some genuine level-3/subsection headings and add
  formatting prefixes (e.g. `A Appendix`, `B Prompts`). Reviewers decide whether
  those parser headings are genuine (`change`/`approve`), not the agent.
- `2609.22248.pdf` has only the title in its PDF outline; this is a gold-source
  limitation, not automatically a parser failure.
- `2608.26145.pdf` includes a malformed author line that may appear as a
  heading; reviewer should mark it accordingly.

Do not describe these numbers as validated M2-011 gold until the signed review
sheets exist.
"""
    (P2 / "HEADING_REVIEW_README.md").write_text(readme, encoding="utf-8")
    print("MEANS", json.dumps(means))


if __name__ == "__main__":
    main()
