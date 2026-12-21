"""Independent M2 Phase-2 batch: real-PDF PyMuPDF extraction + robustness + schema validation.

Runs the implemented ``PyMuPdfParser`` on:
  * 4 reference PDFs in ``Pavan/``
  * 26 M1 corpus PDFs in ``data/corpus_pdfs/``
  * malformed / scanned / large / complex synthetic PDFs (generated in a temp dir)

Measures per-paper wall time, Python allocation peak (tracemalloc), process RSS delta,
extraction success, schema validation, and provisional heading/section metrics against
PDF-outline headings (clearly marked human_verified=false because M2-011 gold is absent).

Writes:
  results/VALIDATION/phase2/realpdf_pymupdf.json
  results/VALIDATION/phase2/provisional_heading_gold.json
"""
from __future__ import annotations

import json
import os
import statistics
import tempfile
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

import fitz
import psutil
from rapidfuzz import fuzz

from csmc07.parsing.headings import normalize_heading, strip_numbering
from csmc07.parsing.pymupdf_parser import PyMuPdfParser
from csmc07.schemas import ParsedPaper

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase2"


def _clean_heading(h: str) -> str:
    s = strip_numbering(h or "").lower()
    return "".join(ch if (ch.isalnum() or ch.isspace()) else " " for ch in s).strip()


def _fuzzy_ratio(a: str, b: str) -> float:
    ca, cb = _clean_heading(a), _clean_heading(b)
    if not ca or not cb:
        return 0.0
    return float(fuzz.ratio(ca, cb))


def _match_headings_in_order(gold: list[str], pred: list[str], threshold: float = 90.0) -> dict:
    """Greedy in-order fuzzy matching of gold headings against predicted headings."""
    used: set[int] = set()
    matched = 0
    matched_pairs = []
    cursor = 0
    for g in gold:
        best_idx, best_score = None, 0.0
        for j in range(cursor, len(pred)):
            if j in used:
                continue
            sc = _fuzzy_ratio(g, pred[j])
            if sc >= threshold and sc > best_score:
                best_idx, best_score = j, sc
                if sc == 100.0:
                    break
        if best_idx is not None:
            used.add(best_idx)
            matched += 1
            cursor = best_idx + 1
            matched_pairs.append({"gold": g, "pred": pred[best_idx], "score": round(best_score, 1)})
        else:
            # allow matching later gold at same cursor; record miss
            matched_pairs.append({"gold": g, "pred": None, "score": 0.0})
    n_gold = len(gold)
    n_pred = len(pred)
    recall = matched / n_gold if n_gold else None
    precision = matched / n_pred if n_pred else None
    f1 = (2 * precision * recall / (precision + recall)) if precision and recall else 0.0
    return {
        "gold_n": n_gold, "pred_n": n_pred, "matched": matched,
        "heading_recall": round(recall, 4) if recall is not None else None,
        "heading_precision": round(precision, 4) if precision is not None else None,
        "heading_f1": round(f1, 4),
        "section_split_accuracy": round(matched / n_gold, 4) if n_gold else None,
        "pairs": matched_pairs,
    }


def _toc_headings(pdf_path: Path, max_level: int) -> list[str]:
    try:
        d = fitz.open(str(pdf_path))
    except Exception:
        return []
    toc = d.get_toc(simple=True) or []
    d.close()
    return [t[1].strip() for t in toc if t and len(t) >= 2 and int(t[0]) <= max_level and str(t[1]).strip()]


def _build_synthetic(tmp: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}

    # malformed / corrupt
    bad = tmp / "corrupt.pdf"
    bad.write_bytes(b"%PDF-1.4\nthis is not a valid pdf body")
    paths["corrupt_pdf"] = bad

    missing = tmp / "does_not_exist.pdf"
    paths["missing_file"] = missing

    # scanned (image-only page: insert an image or blank page with no text layer)
    scanned = tmp / "scanned_blank.pdf"
    doc = fitz.open()
    doc.new_page(width=595, height=842)
    doc.save(scanned)
    doc.close()
    paths["scanned_no_text"] = scanned

    # scanned-like with a rendered image of text (no text layer)
    scan_img = tmp / "scanned_image_only.pdf"
    doc = fitz.open()
    pg = doc.new_page(width=595, height=842)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 40), False)
    pix.clear_with(200)
    pg.insert_image(fitz.Rect(50, 50, 545, 700), pixmap=pix)
    doc.save(scan_img)
    doc.close()
    paths["scanned_image_only"] = scan_img

    # large multi-page PDF (120 pages of text)
    large = tmp / "large_120pages.pdf"
    doc = fitz.open()
    body = ("Large synthetic validation document paragraph with sentences about summarization, "
            "evaluation, and limitations of methods. " * 6)
    for i in range(120):
        pg = doc.new_page(width=595, height=842)
        if i == 0:
            pg.insert_textbox(fitz.Rect(50, 50, 545, 100), "Large Synthetic Validation Paper", fontsize=18)
            pg.insert_textbox(fitz.Rect(50, 140, 545, 780), "Abstract\n" + body, fontsize=11)
        elif i % 20 == 10:
            pg.insert_textbox(fitz.Rect(50, 50, 545, 80), f"{i // 20 + 1} Section Heading", fontsize=13)
            pg.insert_textbox(fitz.Rect(50, 100, 545, 780), body + f" Page {i+1}.", fontsize=11)
        else:
            pg.insert_textbox(fitz.Rect(50, 50, 545, 780), body + f" Page {i+1}.", fontsize=11)
    doc.save(large)
    doc.close()
    paths["large_120pages"] = large

    # complex: dense table + equations-like text + two columns on page 1
    complex_pdf = tmp / "complex_layout.pdf"
    doc = fitz.open()
    pg = doc.new_page(width=595, height=842)
    pg.insert_textbox(fitz.Rect(40, 40, 555, 90), "A Complex Layout Validation Paper", fontsize=18)
    pg.insert_textbox(fitz.Rect(40, 100, 555, 150), "Abstract\nWe test multi-column text, tables, and equations.", fontsize=10)
    pg.insert_textbox(fitz.Rect(40, 170, 290, 400), "1 Introduction\n\nLeft column paragraph introducing the problem [1] and prior work [2,3].", fontsize=10)
    pg.insert_textbox(fitz.Rect(305, 170, 555, 400), "2 Method\n\nRight column method paragraph with equation alpha = beta + gamma.", fontsize=10)
    # draw a simple table
    for r in range(6):
        y = 430 + r * 22
        pg.draw_line(fitz.Point(60, y), fitz.Point(520, y))
        pg.insert_text((66, y + 15), f"Row {r}: method {r} | 0.{r}1 | 0.{9-r}2", fontsize=9)
    pg.insert_textbox(fitz.Rect(60, 580, 520, 700), "3 Results\n\nTable 1 shows results; 1 Introduction-like text inside body is not a heading.", fontsize=10)
    doc.save(complex_pdf)
    doc.close()
    paths["complex_layout"] = complex_pdf

    # repo fixtures
    fx = ROOT / "tests" / "fixtures" / "pdfs"
    for name in ("synthetic_paper.pdf", "two_column.pdf", "no_text.pdf"):
        p = fx / name
        if p.exists():
            paths[f"fixture_{p.stem}"] = p
    return paths


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    parser = PyMuPdfParser()
    proc = psutil.Process()

    real_pdfs: list[tuple[str, str, Path]] = []
    for p in sorted((ROOT / "Pavan").glob("*.pdf")):
        real_pdfs.append(("reference", p.name, p))
    for p in sorted((ROOT / "data" / "corpus_pdfs").glob("*.pdf")):
        real_pdfs.append(("corpus", p.name, p))

    rows = []
    gold_doc = {"schema": "provisional-heading-gold-v1",
                "captured_at_utc": datetime.now(timezone.utc).isoformat(),
                "reference_source": "PDF outline/bookmarks (PyMuPDF get_toc)",
                "gold_status": "provisional_needs_human_review",
                "human_verified": False,
                "note": ("M2-011 human-labelled gold set does not exist. This file is a "
                         "validator-built provisional reference derived from PDF outlines; "
                         "it is NOT human-verified and must not be cited as M2-011 gold."),
                "papers": {}}

    for group, name, path in real_pdfs:
        pid = "p_" + __import__("hashlib").sha256(path.read_bytes()).hexdigest()[:12]
        rss_before = proc.memory_info().rss
        tracemalloc.start()
        t0 = time.perf_counter()
        parsed = parser.parse(str(path), pid)
        ms = (time.perf_counter() - t0) * 1000
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rss_after = proc.memory_info().rss

        schema_ok = True
        schema_err = None
        try:
            roundtrip = ParsedPaper.model_validate(parsed.model_dump(mode="json"))
            schema_ok = roundtrip.paper_id == parsed.paper_id
        except Exception as exc:
            schema_ok, schema_err = False, str(exc)

        n_pages = 0
        try:
            d = fitz.open(str(path)); n_pages = d.page_count; d.close()
        except Exception:
            pass

        sec_headings = [s.heading for s in parsed.sections if s.heading]
        paragraphs = [p for s in parsed.sections for p in s.paragraphs]
        page_ok = all(
            (p.page is None or (1 <= p.page <= max(1, n_pages)))
            for p in paragraphs
        )
        unique_sec = len({s.section_id for s in parsed.sections}) == len(parsed.sections)
        unique_para = len({p.para_id for p in paragraphs}) == len(paragraphs)
        markers = [m for p in paragraphs for m in p.citation_markers]
        markers_non_b = sum(1 for m in markers if not __import__("re").match(r"^b\d+$", m))
        contexts = sum(len(p.citation_contexts) for p in paragraphs)
        coords_paras = sum(1 for p in paragraphs if p.coords)
        # reference leakage check: first 40 chars of any parsed reference raw inside full_text
        leaked_refs = 0
        for r in parsed.references:
            frag = (r.raw or "")[:60].strip()
            if frag and len(frag) >= 25 and frag in parsed.full_text:
                leaked_refs += 1

        row = {
            "group": group, "file": name, "paper_id": pid,
            "status": parsed.parser.status, "errors": parsed.parser.errors,
            "parser_version": parsed.parser.version,
            "duration_ms": round(ms, 2), "tracemalloc_peak_kb": round(peak / 1024, 1),
            "rss_delta_kb": round((rss_after - rss_before) / 1024, 1),
            "page_count": n_pages,
            "title": parsed.metadata.title,
            "has_title": bool(parsed.metadata.title),
            "n_authors": len(parsed.metadata.authors),
            "abstract_chars": len(parsed.metadata.abstract or ""),
            "n_sections": len(parsed.sections),
            "headings": sec_headings,
            "heading_norms": [s.heading_norm for s in parsed.sections],
            "n_paragraphs": len(paragraphs),
            "n_references": len(parsed.references),
            "full_text_chars": len(parsed.full_text),
            "n_citation_markers": len(markers),
            "n_citation_markers_non_b_id": markers_non_b,
            "n_citation_contexts": contexts,
            "paragraphs_with_coords": coords_paras,
            "coords_coverage": round(coords_paras / len(paragraphs), 4) if paragraphs else 0.0,
            "page_numbers_in_range": page_ok,
            "unique_section_ids": unique_sec,
            "unique_para_ids": unique_para,
            "references_leaked_into_full_text": leaked_refs,
            "schema_valid": schema_ok, "schema_error": schema_err,
            "metadata_provider": parsed.metadata.provider,
        }
        rows.append(row)

        # provisional heading gold + metrics for papers with an outline
        toc12 = _toc_headings(path, 2)
        toc1 = _toc_headings(path, 1)
        if toc12:
            gold_doc["papers"][name] = {
                "group": group, "paper_id": pid,
                "toc_level_1": toc1, "toc_levels_1_2": toc12,
                "toc_levels_1_2_normalized": [normalize_heading(h) for h in toc12],
                "human_verified": False,
            }
            pred = [s.heading for s in parsed.sections
                    if s.heading and s.heading_norm != "references"]
            pred_no_abstract = [h for h, s in zip(sec_headings, parsed.sections)
                                if s.heading_norm != "abstract" and s.heading_norm != "references"]
            gold12 = [h for h in toc12 if normalize_heading(h) != "references"]
            gold1 = [h for h in toc1 if normalize_heading(h) != "references"]
            row["section_metrics_provisional"] = {
                "gold_source": "pdf_outline_levels_1_2",
                "levels_1_2": _match_headings_in_order(gold12, pred),
                "levels_1_only": _match_headings_in_order(gold1, pred),
                "levels_1_2_excl_abstract_pred": _match_headings_in_order(gold12, pred_no_abstract),
            }

    # robustness synthetic PDFs
    robustness_rows = []
    with tempfile.TemporaryDirectory(prefix="csmc07_val_pdfs_") as td:
        syn = _build_synthetic(Path(td))
        for name, path in syn.items():
            rss_before = proc.memory_info().rss
            tracemalloc.start()
            t0 = time.perf_counter()
            parsed = parser.parse(str(path), "p_0123456789ab")
            ms = (time.perf_counter() - t0) * 1000
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            rss_after = proc.memory_info().rss
            ok_schema = True
            try:
                ParsedPaper.model_validate(parsed.model_dump(mode="json"))
            except Exception:
                ok_schema = False
            robustness_rows.append({
                "case": name, "status": parsed.parser.status, "errors": parsed.parser.errors,
                "duration_ms": round(ms, 2), "tracemalloc_peak_kb": round(peak / 1024, 1),
                "rss_delta_kb": round((rss_after - rss_before) / 1024, 1),
                "title": parsed.metadata.title,
                "n_sections": len(parsed.sections),
                "headings": [s.heading for s in parsed.sections if s.heading],
                "n_paragraphs": sum(len(s.paragraphs) for s in parsed.sections),
                "n_references": len(parsed.references),
                "full_text_chars": len(parsed.full_text),
                "schema_valid": ok_schema,
            })
            if name == "large_120pages":
                # max_pages option check on the same PDF
                t0 = time.perf_counter()
                p10 = PyMuPdfParser(max_pages=10).parse(str(path), "p_0123456789ab")
                ms10 = (time.perf_counter() - t0) * 1000
                robustness_rows.append({
                    "case": "large_120pages_max_pages_10", "status": p10.parser.status,
                    "errors": p10.parser.errors, "duration_ms": round(ms10, 2),
                    "n_paragraphs": sum(len(s.paragraphs) for s in p10.sections),
                    "full_text_chars": len(p10.full_text),
                    "max_page_seen": max((para.page or 0) for s in p10.sections for para in s.paragraphs),
                })
            if name == "fixture_two_column":
                robustness_rows[-1]["paragraph_texts"] = [
                    para.text[:80] for s in parsed.sections for para in s.paragraphs
                ]

    real_ok = [r for r in rows if r["status"] == "ok"]
    times = [r["duration_ms"] for r in rows]
    peaks = [r["tracemalloc_peak_kb"] for r in rows]
    sec_rows = [r for r in rows if "section_metrics_provisional" in r]
    accs = [r["section_metrics_provisional"]["levels_1_2"]["section_split_accuracy"] for r in sec_rows]
    summary = {
        "real_pdfs_total": len(rows),
        "real_pdfs_ok": len(real_ok),
        "real_pdfs_failed": len(rows) - len(real_ok),
        "extraction_success_rate": round(len(real_ok) / len(rows), 4) if rows else 0,
        "error_rate": round((len(rows) - len(real_ok)) / len(rows), 4) if rows else 0,
        "median_ms": round(statistics.median(times), 2),
        "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2),
        "max_ms": round(max(times), 2),
        "total_time_s": round(sum(times) / 1000, 2),
        "median_peak_kb": round(statistics.median(peaks), 1),
        "max_peak_kb": round(max(peaks), 1),
        "median_paragraphs": round(statistics.median([r["n_paragraphs"] for r in rows]), 1),
        "median_sections": round(statistics.median([r["n_sections"] for r in rows]), 1),
        "median_references": round(statistics.median([r["n_references"] for r in rows]), 1),
        "schema_valid_all": all(r["schema_valid"] for r in rows),
        "page_numbers_in_range_all": all(r["page_numbers_in_range"] for r in rows),
        "unique_ids_all": all(r["unique_section_ids"] and r["unique_para_ids"] for r in rows),
        "coords_coverage_mean": round(sum(r["coords_coverage"] for r in rows) / len(rows), 4),
        "metadata_providers_seen": sorted({r["metadata_provider"] for r in rows}),
        "total_citation_markers": sum(r["n_citation_markers"] for r in rows),
        "non_b_id_citation_markers": sum(r["n_citation_markers_non_b_id"] for r in rows),
        "papers_with_reference_leak": sum(1 for r in rows if r["references_leaked_into_full_text"] > 0),
        "toc_papers_with_provisional_gold": len(sec_rows),
        "provisional_section_split_accuracy_mean": round(sum(accs) / len(accs), 4) if accs else None,
        "provisional_section_split_accuracy_min": min(accs) if accs else None,
        "provisional_section_split_accuracy_max": max(accs) if accs else None,
        "robustness_cases": len(robustness_rows),
    }

    out = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "parser": "pymupdf",
        "pymupdf_version": rows[0]["parser_version"] if rows else None,
        "summary": summary,
        "per_paper": rows,
        "robustness": robustness_rows,
    }
    (OUT / "realpdf_pymupdf.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    (OUT / "provisional_heading_gold.json").write_text(json.dumps(gold_doc, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("robustness:")
    for r in robustness_rows:
        print(f"  {r['case']}: status={r['status']} errors={r['errors']} ms={r['duration_ms']} "
              f"peak_kb={r.get('tracemalloc_peak_kb')} sections={r.get('n_sections')} chars={r.get('full_text_chars')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
