"""Prefill article-level licence checks for the M1.4 shortlist (M1-003).

Fetches each arXiv abs page (1 request / 3 s per arXiv guidance), extracts the
licence link shown in the ``abs-license`` block, and writes
``m1/data/shortlist_licence_check.csv`` with columns:
    arxiv_id, doi, title, licence_found, evidence_url, checked_by, checked_on, status

Status mapping:
    OK         Creative Commons CC BY / CC BY-SA / CC0 (attribution/share-alike
               conditions still apply; redistribution permitted with compliance)
    RESTRICTED arXiv non-exclusive distribution default, or CC NC/ND variants
               (may be parsed locally if allowed, but PDFs must NOT be committed
               or redistributed)
    UNKNOWN    no licence block found or unrecognised licence text; a human must
               confirm before use.

Raw per-id evidence is saved separately (default results/M1-003/arxiv_abs_check.json).
This is an automated prefill: UNKNOWN rows require human confirmation.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SHORTLIST = REPO_ROOT / "Gnana Prasuna" / "reference" / "m1_4_manual_review_shortlist.csv"
DEFAULT_OUT = REPO_ROOT / "m1" / "data" / "shortlist_licence_check.csv"
DEFAULT_RAW = REPO_ROOT / "results" / "M1-003" / "arxiv_abs_check.json"
USER_AGENT = "csmc07-licence-check/1.0 (mailto:csm-c07@example.edu)"

LICENCE_BLOCK_RE = re.compile(
    r'<div class="abs-license">\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
TAG_RE = re.compile(r"<[^>]+>")

_KNOWN_LICENCES: list[tuple[str, str, str]] = [
    # (url substring, label, status)
    ("creativecommons.org/licenses/by/4.0", "CC BY 4.0", "OK"),
    ("creativecommons.org/licenses/by-sa/4.0", "CC BY-SA 4.0", "OK"),
    ("creativecommons.org/publicdomain/zero/1.0", "CC0 1.0", "OK"),
    ("creativecommons.org/licenses/by-nc-nd/4.0", "CC BY-NC-ND 4.0", "RESTRICTED"),
    ("creativecommons.org/licenses/by-nc-sa/4.0", "CC BY-NC-SA 4.0", "RESTRICTED"),
    ("creativecommons.org/licenses/by-nc/4.0", "CC BY-NC 4.0", "RESTRICTED"),
    ("creativecommons.org/licenses/by-nd/4.0", "CC BY-ND 4.0", "RESTRICTED"),
    ("arxiv.org/licenses/nonexclusive-distrib/1.0", "arXiv non-exclusive distribution 1.0", "RESTRICTED"),
    ("arxiv.org/licenses/assumed-1991-2003", "arXiv assumed licence (1991-2003)", "RESTRICTED"),
]


def classify_licence_url(url: str | None, link_text: str = "") -> tuple[str, str]:
    """Return ``(licence_found, status)`` for an arXiv abs-page licence URL."""
    if not url:
        return ("NONE_FOUND", "UNKNOWN")
    norm = url.strip().lower().replace("http://", "https://")
    for needle, label, status in _KNOWN_LICENCES:
        if needle in norm:
            return (label, status)
    text = TAG_RE.sub(" ", html.unescape(link_text)).strip() or norm
    return (f"UNRECOGNISED: {norm} ({text})", "UNKNOWN")


def parse_abs_licence(page_html: str) -> tuple[str | None, str | None]:
    """Extract ``(licence_url, link_text)`` from an arXiv abs page."""
    match = LICENCE_BLOCK_RE.search(page_html)
    if not match:
        return (None, None)
    return (html.unescape(match.group(1).strip()), match.group(2))


def fetch_abs_page(arxiv_id: str, timeout: int = 30, retries: int = 3) -> tuple[str | None, str | None]:
    """Fetch an arXiv abs page; return ``(html_text, error)``."""
    url = f"https://arxiv.org/abs/{arxiv_id}"
    last_error: str | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return (resp.read().decode("utf-8", "replace"), None)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < retries:
                time.sleep(5 * (attempt + 1))
    return (None, last_error)


def read_shortlist(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"Empty shortlist: {path}")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shortlist", default=str(DEFAULT_SHORTLIST))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--raw-out", default=str(DEFAULT_RAW))
    ap.add_argument("--sleep", type=float, default=3.0)
    ap.add_argument("--limit", type=int, default=0, help="0 = all rows")
    args = ap.parse_args()

    shortlist = read_shortlist(Path(args.shortlist))
    if args.limit > 0:
        shortlist = shortlist[: args.limit]

    checked_on = datetime.now(timezone.utc).date().isoformat()
    raw_records: list[dict] = []
    out_rows: list[dict] = []
    seen: set[str] = set()
    for idx, row in enumerate(shortlist):
        arxiv_id = (row.get("arxiv_id") or "").strip()
        if not arxiv_id or arxiv_id in seen:
            continue
        seen.add(arxiv_id)
        title = (row.get("title") or "").strip()
        doi = (row.get("doi") or "").strip()
        abs_url = f"https://arxiv.org/abs/{arxiv_id}"
        page_html, error = fetch_abs_page(arxiv_id)
        licence_url = None
        link_text = None
        if page_html is not None:
            licence_url, link_text = parse_abs_licence(page_html)
            licence_found, status = classify_licence_url(licence_url, link_text or "")
        else:
            licence_found, status = ("FETCH_ERROR", "UNKNOWN")
        record = {
            "arxiv_id": arxiv_id,
            "title": title,
            "evidence_url": abs_url,
            "licence_url": licence_url,
            "licence_found": licence_found,
            "status": status,
            "error": error,
            "fetched_utc": datetime.now(timezone.utc).isoformat(),
        }
        raw_records.append(record)
        out_rows.append(
            {
                "arxiv_id": arxiv_id,
                "doi": doi,
                "title": title,
                "licence_found": licence_found,
                "evidence_url": abs_url,
                "checked_by": "automated-prefill: m1/scripts/fetch_arxiv_licences.py",
                "checked_on": checked_on,
                "status": status,
            }
        )
        print(f"[{idx + 1}/{len(shortlist)}] {arxiv_id}: {licence_found} -> {status}")
        if idx + 1 < len(shortlist) and args.sleep > 0:
            time.sleep(args.sleep)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "arxiv_id",
                "doi",
                "title",
                "licence_found",
                "evidence_url",
                "checked_by",
                "checked_on",
                "status",
            ],
        )
        writer.writeheader()
        writer.writerows(out_rows)

    raw_path = Path(args.raw_out)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(
        json.dumps(
            {
                "task": "M1-003",
                "source_shortlist": str(Path(args.shortlist)).replace("\\", "/"),
                "generated_utc": datetime.now(timezone.utc).isoformat(),
                "row_count": len(raw_records),
                "records": raw_records,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    from collections import Counter

    print("wrote", out_path, "rows", len(out_rows), "statuses", dict(Counter(r["status"] for r in out_rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
