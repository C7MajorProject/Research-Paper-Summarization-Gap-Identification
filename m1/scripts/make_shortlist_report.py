"""Generate the M1-004 shortlist approval report from CSV evidence."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = REPO_ROOT / "m1" / "data" / "shortlist_final.csv"
SUMMARY_PATH = REPO_ROOT / "results" / "M1-004" / "summary.json"
REPORT_PATH = REPO_ROOT / "m1" / "reports" / "M1_SHORTLIST_APPROVAL.md"


def esc(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def main() -> int:
    with CSV_PATH.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    lic = Counter("UNKNOWN" if r["licence_status"] not in {"OK", "RESTRICTED", "UNKNOWN"} else r["licence_status"] for r in rows)
    dec = Counter(r["final_decision"] for r in rows)
    empty_cells = [(i, k) for i, r in enumerate(rows) for k, v in r.items() if v is None or not str(v).strip()]
    assert not empty_cells, f"Empty cells in shortlist_final.csv: {empty_cells[:5]}"

    lines: list[str] = [
        "# M1-004 — Shortlist full-text inspection and approval record",
        "",
        "**Status:** full-text inspection TESTED; approval **PENDING-HUMAN** (no human signature recorded).",
        "**Inputs:** `m1/data/shortlist_licence_check.csv` (M1-003; 30/30 rows checked, 0 UNKNOWN: 19 OK / 11 RESTRICTED), `Gnana Prasuna/reference/m1_4_manual_review_shortlist.csv` (prior manual screening labels, read-only).",
        "**Outputs:** `m1/data/shortlist_final.csv` (30 rows, 26 columns, no empty cells); `results/M1-004/fulltext_checks.json`, `inspect_console.txt`, `summary.json`.",
        "",
        "## Criteria (applied per paper)",
        "",
        "1. **On-topic:** prior manual screening decision is INCLUDE or MAYBE (EXCLUDE = N).",
        "2. **English:** heuristic check on extracted text (common English stopwords >= 20 in first 8000 chars; latin letter ratio >= 0.6).",
        "3. **Parseable PDF / text layer:** arXiv PDF downloaded locally to ignored `data/shortlist_pdfs/` (3 s rate limit; never committed), `%PDF` verified, PyMuPDF text extraction has **> 3000 characters**.",
        "4. **Limitations/future-work text:** at least one detected line-heading for limitations or a future-work phrase in the extracted text.",
        "5. **Licence OK:** M1-003 status `OK` (CC BY/CC BY-SA/CC0); `RESTRICTED` papers are not approved (they may be parsed locally for inspection, but redistribution/clear reuse is not established).",
        "6. **Final decision `Y`** only if all criteria pass **and** the prior manual screening decision is `INCLUDE`. `MAYBE` and `EXCLUDE` are `N` pending further human review; no row is human-approved yet.",
        "",
        "## Results",
        "",
        f"- Shortlisted papers inspected: **{len(rows)}/30**; all 30 PDFs had a text layer > 3000 chars; all 30 passed the English heuristic.",
        f"- Licence status: **OK {lic.get('OK', 0)}**, **RESTRICTED {lic.get('RESTRICTED', 0)}**, **UNKNOWN {lic.get('UNKNOWN', 0)}**.",
        f"- Final decision prefill: **Y {dec.get('Y', 0)}**, **N {dec.get('N', 0)}**.",
        "- `approved_by` and `approval_date` are `PENDING-HUMAN` for all 30 rows; **no approval is claimed**.",
        "- Restricted-licence PDFs (11) were downloaded only into the local ignored cache for text-layer inspection; no PDF files are committed to git.",
        "",
        "## Per-paper decisions",
        "",
        "| arXiv ID | Prior manual | Licence | Status | Pages | Chars | English | Lim. section | Future text | Final | Reason |",
        "|---|---|---|---|---:|---:|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            "| {arxiv_id} | {manual_review_decision} | {licence_found} | {licence_status} | {n_pages} | "
            "{text_chars} | {english} | {has_limitations_section} | {has_future_work_text} | **{final_decision}** | {reason} |".format(
                **{k: esc(v) for k, v in r.items()}, reason=esc(r["decision_reason"])
            )
        )
    lines += [
        "",
        "## Provisionally passing papers (still require human approval)",
        "",
        "| arXiv ID | Title | Licence | Evidence |",
        "|---|---|---|---|",
    ]
    for r in rows:
        if r["final_decision"] == "Y":
            lines.append(
                f"| {r['arxiv_id']} | {esc(r['title'])} | {esc(r['licence_found'])} | {esc(r['licence_evidence_url'])} |"
            )
    lines += [
        "",
        "## Approval sign-off — PENDING-HUMAN",
        "",
        "No guide/team approval has been recorded. A human must review the table above, add the sign-off below, and replace the `PENDING-HUMAN` cells in `m1/data/shortlist_final.csv` for approved rows before any corpus use.",
        "",
        "- Approver name: ______________________",
        "- Role / guide: ______________________",
        "- Approval date (YYYY-MM-DD): __________",
        "- Approved arXiv IDs / exceptions: ______________________________________________",
        "- Decision: **PENDING-HUMAN**",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {REPORT_PATH} ({len(lines)} lines); summary approved_count={summary.get('approved_count')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
