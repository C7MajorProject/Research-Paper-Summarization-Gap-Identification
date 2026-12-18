"""Verify the exact quotes used in m0/GAP_DEFINITION.md against local extracted text.

The source text files are expected in the local (uncommitted) folder
C:/Users/devir/AppData/Local/Temp/opencode/m0_pdfs.
Run: python m0/scripts/check_gap_quotes.py
"""
from pathlib import Path
import re
import sys

BASE = Path("C:/Users/devir/AppData/Local/Temp/opencode/m0_pdfs")
QUOTES = [
    ("limitgen", 4, "The data collection method is unreliable, potentially introducing bias"),
    ("limitgen", 4, "Rely on limited datasets, which may hinder the generalizability and robustness"),
    ("bagels", 1, "authors often underreport limitations in their papers"),
    ("limitgen", 3, "LLM-generated reviews often suffer from generic and paper-unspecific content"),
    ("limitgen", 10, "our work does not include non-textual inputs such as figures"),
]

def main() -> int:
    ok = True
    for name, page, quote in QUOTES:
        path = BASE / f"{name}.txt"
        raw = path.read_text(encoding="utf-8")
        flat = " ".join(raw.split())
        pages = raw.split("===PAGE BREAK===")
        page_text = " ".join(pages[page - 1].split()) if page <= len(pages) else ""
        in_file = quote in flat
        in_page = quote in page_text
        words = len(quote.split())
        good = in_file and in_page and words <= 15
        ok = ok and good
        print(f"[{'OK' if good else 'FAIL'}] {name} p.{page} words={words} in_file={in_file} in_page={in_page} :: {quote}")
    print(f"quotes_checked={len(QUOTES)} all_ok={ok}")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
