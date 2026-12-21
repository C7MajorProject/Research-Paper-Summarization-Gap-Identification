# Heading gold human-review pack (Batch C)

Generated: 2026-12-21T04:21:31.972995+00:00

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

- papers: 21
- mean ordered section-split accuracy: 0.9285
- mean heading precision: 0.6807
- mean heading recall: 0.9285
- mean heading F1: 0.7697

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
