"""Generate small synthetic PDFs for tests (PDFs are gitignored, never committed).

Usage: python tests/fixtures/make_test_pdfs.py <out_dir>
Creates:
  synthetic_paper.pdf  - 2 pages, fake title/authors/abstract/sections/references
  two_column.pdf       - 2-column style layout for reading-order tests
  no_text.pdf          - blank page (no text layer -> NO_TEXT_LAYER)
"""
from __future__ import annotations

import sys
from pathlib import Path

import fitz

TITLE = "A Synthetic Study of Gaps in Research Summarization"
AUTHORS = "Ada Lovelace, Alan Turing"
ABSTRACT = (
    "We present a synthetic paper used only for software tests. It has an abstract, two body "
    "sections and a short reference list. In this paper we propose a simple baseline and note one "
    "limitation: results are only evaluated on one small corpus. In the future we plan to extend "
    "the study to more domains and larger datasets."
)
INTRO = (
    "1 Introduction\n\nRecent work studies abstractive summarization of scientific papers [1]. "
    "However, existing systems are evaluated on a single dataset and lack statistical testing. "
    "In this paper we introduce a synthetic benchmark for unit tests. Our main contributions are "
    "a toy dataset and a reproducible evaluation script [2]."
)
METHOD = (
    "2 Method\n\nWe train a small encoder-decoder model with a cross entropy loss. A limitation "
    "of our approach is the small dataset size and the missing human evaluation. We use gradient "
    "descent with a fixed learning rate. Results show that the method is fast on a laptop."
)
RESULT = (
    "3 Results\n\nTable 1 reports the scores on the toy corpus. The proposed method improves "
    "ROUGE-L by a small margin. Performance drops on the second domain, which suggests a dataset "
    "gap. We did not run an ablation study."
)
REFERENCES = (
    "References\n\n[1] A. Author. A Study of Transformers. 2017.\n"
    "[2] B. Writer. Denoising Sequence Models. 2019.\n"
)


def _write_text_pdf(path: Path, pages: list[list[tuple[float, float, float, str]]]) -> None:
    doc = fitz.open()
    for blocks in pages:
        page = doc.new_page(width=595, height=842)
        for x, y, size, text in blocks:
            page.insert_textbox(fitz.Rect(x, y, 560, 800), text, fontsize=size, fontname="helv")
    doc.save(path)
    doc.close()


def make_synthetic(out: Path) -> None:
    p = out / "synthetic_paper.pdf"
    page1 = [
        (50, 50, 18, TITLE),
        (50, 90, 10, AUTHORS),
        (50, 120, 11, "Abstract\n" + ABSTRACT),
        (50, 260, 13, INTRO),
    ]
    page2 = [
        (50, 50, 13, METHOD),
        (50, 200, 13, RESULT),
        (50, 350, 11, REFERENCES),
    ]
    _write_text_pdf(p, [page1, page2])


def make_two_column(out: Path) -> None:
    p = out / "two_column.pdf"
    left = [(40, 60, 12, "1 Introduction\n\nLeft column first paragraph with alpha text.")]
    right = [(320, 60, 12, "Left column second paragraph with beta text.")]
    _write_text_pdf(p, [left + right])


def make_blank(out: Path) -> None:
    doc = fitz.open()
    doc.new_page(width=595, height=842)
    doc.save(out / "no_text.pdf")
    doc.close()


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "pdfs"
    out.mkdir(parents=True, exist_ok=True)
    make_synthetic(out)
    make_two_column(out)
    make_blank(out)
    print(f"wrote synthetic test PDFs to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
