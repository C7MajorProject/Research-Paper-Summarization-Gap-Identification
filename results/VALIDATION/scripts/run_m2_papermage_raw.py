"""Supplementary papermage probe: raw PDFPlumberParser only (NOT the mandatory comparison).

The mandatory M2-031 comparison requires a ``PapermageParser`` adapter and papermage's
structure/heading predictors (``CoreRecipe``). The adapter is absent from the repo and
``CoreRecipe`` cannot be imported because the ``predictors`` extra (smashed 0.1.10,
transformers==4.31.0, tokenizers==0.13.3, ...) is not installed and conflicts with the
project's transformers 4.46.3 / tokenizers 0.20.3. This script therefore only measures
raw papermage token extraction (``papermage.parsers.pdfplumber_parser.PDFPlumberParser``)
on the same 30 real PDFs, to document what runs and what does not (no sections, headings
or references are produced without the predictor stack).

Writes results/VALIDATION/phase2/papermage_raw_pdfplumber.json incrementally.
"""
from __future__ import annotations

import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil
from papermage.parsers.pdfplumber_parser import PDFPlumberParser

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase2"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pdfs = [("reference", p) for p in sorted((ROOT / "Pavan").glob("*.pdf"))]
    pdfs += [("corpus", p) for p in sorted((ROOT / "data" / "corpus_pdfs").glob("*.pdf"))]
    proc = psutil.Process()
    rows = []
    out_path = OUT / "papermage_raw_pdfplumber.json"
    parser = PDFPlumberParser()
    for group, path in pdfs:
        rss_before = proc.memory_info().rss
        t0 = time.perf_counter()
        row = {"group": group, "file": path.name, "papermage_version": "0.20.0",
               "parser_class": "papermage.parsers.pdfplumber_parser.PDFPlumberParser"}
        try:
            doc = parser.parse(input_pdf_path=path)
            ms = (time.perf_counter() - t0) * 1000
            row.update({
                "status": "ok", "duration_ms": round(ms, 2),
                "rss_delta_kb": round((proc.memory_info().rss - rss_before) / 1024, 1),
                "n_pages": len(doc.pages) if getattr(doc, "pages", None) is not None else None,
                "n_symbols": len(doc.symbols) if getattr(doc, "symbols", None) is not None else None,
                "n_tokens": len(doc.tokens) if getattr(doc, "tokens", None) is not None else None,
                "n_rows": len(doc.rows) if getattr(doc, "rows", None) is not None else None,
                "n_images": len(doc.images) if getattr(doc, "images", None) is not None else None,
                "document_field_names": sorted(k for k in getattr(doc, "__dict__", {}).keys()),
                "sections_produced": None, "headings_produced": None, "references_produced": None,
                "note": "raw token/pages extraction only; no section/heading/reference predictor active",
            })
            del doc
        except Exception as exc:
            ms = (time.perf_counter() - t0) * 1000
            row.update({"status": "failed", "duration_ms": round(ms, 2),
                        "error": f"{type(exc).__name__}: {exc}"})
        rows.append(row)
        (OUT / "papermage_raw_progress.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
        print(f"{row['status']} {path.name} {row['duration_ms']}ms", flush=True)

    ok = [r for r in rows if r["status"] == "ok"]
    times = [r["duration_ms"] for r in rows]
    summary = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "supplementary raw PDFPlumberParser probe; NOT the mandatory M2-031 CoreRecipe comparison",
        "papermage_version": "0.20.0",
        "core_recipe_import": "ModuleNotFoundError: No module named 'smashed'",
        "adapter_present": False,
        "structural_fields_available": False,
        "n_pdfs": len(rows), "n_ok": len(ok), "n_failed": len(rows) - len(ok),
        "success_rate": round(len(ok) / len(rows), 4) if rows else 0.0,
        "median_ms": round(statistics.median(times), 2) if times else None,
        "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2) if times else None,
        "max_ms": round(max(times), 2) if times else None,
        "total_time_s": round(sum(times) / 1000, 2),
    }
    (OUT / "papermage_raw_pdfplumber.json").write_text(
        json.dumps({"summary": summary, "per_paper": rows}, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
