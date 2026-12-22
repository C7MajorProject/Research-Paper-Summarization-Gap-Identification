"""M1-004 full-text inspection of the M1.4 shortlist and approval record prefill.

Downloads arXiv PDFs for local parsing into ``data/shortlist_pdfs/`` (ignored,
never committed) with a 3 s rate limit, checks the text layer with PyMuPDF, and
searches for limitations/future-work text.  Writes ``m1/data/shortlist_final.csv``
and raw check evidence under ``results/M1-004/fulltext_checks.json``.

Approval columns are always prefilled ``PENDING-HUMAN``; this script never
fabricates a human approval.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

try:  # PyMuPDF >= 1.24 exposes both names; prefer the non-deprecated one
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SHORTLIST = REPO_ROOT / "Gnana Prasuna" / "reference" / "m1_4_manual_review_shortlist.csv"
DEFAULT_LICENCES = REPO_ROOT / "m1" / "data" / "shortlist_licence_check.csv"
DEFAULT_PDF_DIR = REPO_ROOT / "data" / "shortlist_pdfs"
DEFAULT_OUT = REPO_ROOT / "m1" / "data" / "shortlist_final.csv"
DEFAULT_RAW = REPO_ROOT / "results" / "M1-004" / "fulltext_checks.json"
USER_AGENT = "csmc07-fulltext-inspect/1.0 (mailto:csm-c07@example.edu)"

LIM_HEADING_RE = re.compile(
    r"(?im)^\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:limitations?|study limitations|"
    r"limitations? of (?:this|the) study|limitations? and future work)\s*:?\s*$"
)
LIM_HEADING_LOOSE_RE = re.compile(
    r"(?im)^\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:limitations?|limitations? and future work)\b[^\n]{0,80}$"
)
FUTURE_HEADING_RE = re.compile(
    r"(?im)^\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:future work|future research|future directions?|"
    r"conclusions? and future work)\s*:?\s*$"
)
FUTURE_TEXT_RE = re.compile(
    r"(?i)\b(?:future work|future research|further research|future studies|future directions?)\b"
)
STOPWORDS = (" the ", " of ", " and ", " in ", " to ", " for ", " is ", " that ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download_pdf(arxiv_id: str, pdf_dir: Path, sleep_s: float, timeout: int = 60) -> tuple[Path | None, str | None, bool]:
    """Download PDF (cached under ignored data dir); return (path, error, downloaded)."""
    pdf_dir.mkdir(parents=True, exist_ok=True)
    path = pdf_dir / f"{arxiv_id}.pdf"
    if path.exists():
        data = path.read_bytes()
        if data[:4] == b"%PDF":
            return (path, None, False)
        path.unlink()
    url = f"https://arxiv.org/pdf/{arxiv_id}"
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if data[:4] != b"%PDF":
                raise ValueError("response does not start with %PDF")
            path.write_bytes(data)
            if sleep_s > 0:
                time.sleep(sleep_s)
            return (path, None, True)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < 2:
                time.sleep(5 * (attempt + 1))
    return (None, last_err, False)


def extract_text(pdf_path: Path) -> tuple[str, int]:
    doc = fitz.open(pdf_path)
    try:
        pages = doc.page_count
        text = "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()
    return (text, pages)


def search_content(text: str) -> dict:
    lim_match = LIM_HEADING_RE.search(text) or LIM_HEADING_LOOSE_RE.search(text)
    fut_heading = FUTURE_HEADING_RE.search(text)
    fut_matches = FUTURE_TEXT_RE.findall(text)
    # a limitation mention in body is tracked separately for evidence/debugging
    lim_any = bool(re.search(r"(?i)\blimitation(?:s)?\b", text))
    return {
        "has_limitations_section": bool(lim_match),
        "limitations_heading": (lim_match.group(0).strip()[:120] if lim_match else ""),
        "has_limitations_mention": lim_any,
        "has_future_work_heading": bool(fut_heading),
        "future_work_heading": (fut_heading.group(0).strip()[:120] if fut_heading else ""),
        "has_future_work_text": bool(fut_matches),
        "future_work_mentions": len(fut_matches),
    }


def looks_english(text: str) -> bool:
    sample = f" {text[:8000].lower()} "
    hits = sum(sample.count(word) for word in STOPWORDS)
    latin = sum(ch.isascii() and ch.isalpha() for ch in sample)
    letters = sum(ch.isalpha() for ch in sample) or 1
    return hits >= 20 and (latin / letters) >= 0.6


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shortlist", default=str(DEFAULT_SHORTLIST))
    ap.add_argument("--licences", default=str(DEFAULT_LICENCES))
    ap.add_argument("--pdf-dir", default=str(DEFAULT_PDF_DIR))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--raw-out", default=str(DEFAULT_RAW))
    ap.add_argument("--sleep", type=float, default=3.0)
    args = ap.parse_args()

    with Path(args.shortlist).open(encoding="utf-8-sig", newline="") as fh:
        shortlist = list(csv.DictReader(fh))
    with Path(args.licences).open(encoding="utf-8", newline="") as fh:
        licences = {r["arxiv_id"]: r for r in csv.DictReader(fh)}

    raw_records: list[dict] = []
    out_rows: list[dict] = []
    checklist_fields = [
        "arxiv_id",
        "doi",
        "versioned_id",
        "title",
        "published",
        "primary_category",
        "relevance_score",
        "matched_groups",
        "manual_review_decision",
        "reviewer_notes",
        "licence_found",
        "licence_status",
        "licence_evidence_url",
        "pdf_url",
        "pdf_sha256",
        "n_pages",
        "text_chars",
        "english",
        "on_topic",
        "text_layer_ok",
        "has_limitations_section",
        "has_future_work_text",
        "final_decision",
        "decision_reason",
        "approved_by",
        "approval_date",
    ]

    for idx, row in enumerate(shortlist):
        arxiv_id = row["arxiv_id"].strip()
        lic = licences.get(arxiv_id, {})
        licence_status = lic.get("status", "UNKNOWN")
        pdf_path, pdf_err, downloaded = download_pdf(arxiv_id, Path(args.pdf_dir), args.sleep)
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
        if pdf_path is None:
            pdf_sha = ""
            n_pages = 0
            text_chars = 0
            text = ""
            content = {
                "has_limitations_section": False,
                "limitations_heading": "",
                "has_limitations_mention": False,
                "has_future_work_heading": False,
                "future_work_heading": "",
                "has_future_work_text": False,
                "future_work_mentions": 0,
            }
            english = False
            print(f"[{idx + 1}/{len(shortlist)}] {arxiv_id}: DOWNLOAD FAILED {pdf_err}")
        else:
            pdf_bytes = pdf_path.read_bytes()
            pdf_sha = sha256_bytes(pdf_bytes)
            text, n_pages = extract_text(pdf_path)
            text_chars = len(text.strip())
            content = search_content(text)
            english = looks_english(text)
            print(
                f"[{idx + 1}/{len(shortlist)}] {arxiv_id}: pages={n_pages} chars={text_chars} "
                f"en={english} lim={content['has_limitations_section']} fut={content['has_future_work_text']} "
                f"{'(downloaded)' if downloaded else '(cached)'}"
            )

        manual = (row.get("manual_review_decision") or "").strip().upper()
        on_topic = manual in {"INCLUDE", "MAYBE"}
        text_layer_ok = text_chars > 3000
        has_content = bool(content["has_limitations_section"] or content["has_future_work_text"])

        reasons: list[str] = []
        if manual == "EXCLUDE":
            reasons.append("prior manual screening decision EXCLUDE (off-topic)")
        elif manual == "MAYBE":
            reasons.append("prior manual screening decision MAYBE (not approved without human review)")
        elif manual != "INCLUDE":
            reasons.append(f"prior manual decision missing/unrecognised ({manual or 'blank'})")
        if not on_topic:
            reasons.append("not on-topic")
        if not english:
            reasons.append("English heuristic failed")
        if licence_status != "OK":
            reasons.append(f"licence status {licence_status} (not OK for redistribution/clear reuse)")
        if not text_layer_ok:
            reasons.append(f"text layer too short ({text_chars} chars <= 3000)")
        if not has_content:
            reasons.append("no limitations heading/future-work text detected")

        final_decision = "Y" if not reasons else "N"
        decision_reason = (
            "all criteria met (INCLUDE, on-topic, English, licence OK, text layer >3000 chars, limitations/future-work text); human approval pending"
            if final_decision == "Y"
            else "; ".join(reasons)
        )

        out_rows.append(
            {
                "arxiv_id": arxiv_id,
                "doi": (row.get("doi") or lic.get("doi") or "N/A").strip(),
                "versioned_id": (row.get("versioned_id") or "").strip(),
                "title": (row.get("title") or "").strip(),
                "published": (row.get("published") or "").strip(),
                "primary_category": (row.get("primary_category") or "").strip(),
                "relevance_score": (row.get("relevance_score") or "").strip(),
                "matched_groups": (row.get("matched_groups") or "").strip(),
                "manual_review_decision": manual,
                "reviewer_notes": (row.get("reviewer_notes") or "").strip(),
                "licence_found": (lic.get("licence_found") or "").strip(),
                "licence_status": licence_status,
                "licence_evidence_url": (lic.get("evidence_url") or "").strip(),
                "pdf_url": pdf_url,
                "pdf_sha256": pdf_sha,
                "n_pages": str(n_pages),
                "text_chars": str(text_chars),
                "english": "Y" if english else "N",
                "on_topic": "Y" if on_topic else "N",
                "text_layer_ok": "Y" if text_layer_ok else "N",
                "has_limitations_section": "Y" if content["has_limitations_section"] else "N",
                "has_future_work_text": "Y" if content["has_future_work_text"] else "N",
                "final_decision": final_decision,
                "decision_reason": decision_reason,
                "approved_by": "PENDING-HUMAN",
                "approval_date": "PENDING-HUMAN",
            }
        )
        raw_records.append(
            {
                "arxiv_id": arxiv_id,
                "pdf_sha256": pdf_sha,
                "n_pages": n_pages,
                "text_chars": text_chars,
                "downloaded": downloaded,
                "download_error": pdf_err,
                "english_heuristic": english,
                "content": content,
                "final_decision": final_decision,
                "decision_reason": decision_reason,
            }
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=checklist_fields)
        writer.writeheader()
        writer.writerows(out_rows)

    raw_path = Path(args.raw_out)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(
        json.dumps(
            {
                "task": "M1-004",
                "generated_utc": datetime.now(timezone.utc).isoformat(),
                "row_count": len(out_rows),
                "approved_count": sum(1 for r in out_rows if r["final_decision"] == "Y"),
                "records": raw_records,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        "wrote",
        out_path,
        "rows",
        len(out_rows),
        "Y",
        sum(1 for r in out_rows if r["final_decision"] == "Y"),
        "N",
        sum(1 for r in out_rows if r["final_decision"] == "N"),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
