"""Batch D: run the Papermage VILA adapter on a documented identical subset.

Executed with the isolated pinned environment Python
(``papermage_pinned_env``: transformers==4.31.0, tokenizers==0.13.3,
smashed==0.1.10, vila==0.5.0) because those pins conflict with the main
environment.  Uses the same metrics and row schema as ``run_m2_realpdfs.py``
so PyMuPDF, GROBID and Papermage can be compared on the exact same PDFs.

Default subset: the 4 reference PDFs under ``Pavan/`` (86 pages).  Full 30-PDF
VILA inference on CPU is estimated at ~110 minutes; the documented subset is
the planned comparison subset.  The adapter deviates from stock CoreRecipe
(heuristic blocks substitute the dead PubLayNet model); see
``src/csmc07/parsing/papermage_parser.py``.

Writes ``results/VALIDATION/phase2/papermage_vila_results.json``.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import fitz
import psutil

ROOT = Path(__file__).resolve().parents[3]
P2 = ROOT / "results" / "VALIDATION" / "phase2"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from csmc07.parsing.headings import normalize_heading  # noqa: E402
from csmc07.parsing.papermage_parser import (  # noqa: E402
    DEFAULT_MODEL_NAME,
    PapermageParser,
)
from csmc07.schemas import ParsedPaper  # noqa: E402
from run_m2_realpdfs import (  # noqa: E402
    _match_headings_in_order,
    _toc_headings,
)


def _package_versions() -> dict:
    out = {"python": sys.version, "python_executable": sys.executable}
    for pkg in (
        "papermage",
        "vila",
        "smashed",
        "transformers",
        "tokenizers",
        "torch",
        "layoutparser",
        "effdet",
        "pdfplumber",
        "pysbd",
    ):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = None
    return out


def main() -> int:
    subset = [
        ("reference", p)
        for p in sorted((ROOT / "Pavan").glob("*.pdf"))
    ]
    parser = PapermageParser(DEFAULT_MODEL_NAME)

    try:
        predictor_load_ms = parser.load()
    except Exception as exc:
        result = {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "parser": "papermage_vila",
            "status": "BLOCKED",
            "model_name": DEFAULT_MODEL_NAME,
            "versions": _package_versions(),
            "error": f"{type(exc).__name__}: {exc}",
            "per_paper": [],
        }
        (P2 / "papermage_vila_results.json").write_text(
            json.dumps(result, indent=2, default=str), encoding="utf-8"
        )
        print(json.dumps(result, indent=2, default=str))
        return 2

    print(
        f"VILA predictor loaded in {predictor_load_ms:.2f} ms; "
        f"versions={json.dumps(_package_versions())}",
        flush=True,
    )
    proc = psutil.Process()
    rows = []
    gold_doc = {
        "gold_status": "provisional_needs_human_review",
        "human_verified": False,
        "papers": {},
    }
    total_pages = 0
    for group, path in subset:
        pid = "p_" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        rss_before = proc.memory_info().rss
        tracemalloc.start()
        t0 = time.perf_counter()
        parsed = parser.parse(str(path), pid)
        ms = (time.perf_counter() - t0) * 1000
        _cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rss_after = proc.memory_info().rss
        timings = dict(parser.last_timings)
        entity_counts = dict(parser.last_entity_counts)

        schema_ok = True
        schema_err = None
        try:
            roundtrip = ParsedPaper.model_validate(parsed.model_dump(mode="json"))
            schema_ok = roundtrip.paper_id == parsed.paper_id
        except Exception as exc:
            schema_ok, schema_err = False, str(exc)

        n_pages = 0
        try:
            d = fitz.open(str(path))
            n_pages = d.page_count
            d.close()
        except Exception:
            pass
        total_pages += n_pages

        sec_headings = [s.heading for s in parsed.sections if s.heading]
        paragraphs = [p for s in parsed.sections for p in s.paragraphs]
        page_ok = all(
            (p.page is None or (1 <= p.page <= max(1, n_pages)))
            for p in paragraphs
        )
        unique_sec = len({s.section_id for s in parsed.sections}) == len(parsed.sections)
        unique_para = len({p.para_id for p in paragraphs}) == len(paragraphs)
        markers = [m for p in paragraphs for m in p.citation_markers]
        markers_non_b = sum(1 for m in markers if not re.match(r"^b\d+$", m))
        contexts = sum(len(p.citation_contexts) for p in paragraphs)
        coords_paras = sum(1 for p in paragraphs if p.coords)
        leaked_refs = 0
        for r in parsed.references:
            frag = (r.raw or "")[:60].strip()
            if frag and len(frag) >= 25 and frag in parsed.full_text:
                leaked_refs += 1

        row = {
            "group": group,
            "file": path.name,
            "paper_id": pid,
            "status": parsed.parser.status,
            "errors": parsed.parser.errors,
            "parser_version": parsed.parser.version,
            "duration_ms": round(ms, 2),
            "parse_ms": timings.get("parse_ms"),
            "predict_ms": timings.get("predict_ms"),
            "n_blocks": timings.get("n_blocks"),
            "n_vila_entities": sum(entity_counts.values()),
            "vila_label_counts": entity_counts,
            "tracemalloc_peak_kb": round(peak / 1024, 1),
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
            "schema_valid": schema_ok,
            "schema_error": schema_err,
            "metadata_provider": parsed.metadata.provider,
        }

        toc12 = _toc_headings(path, 2)
        toc1 = _toc_headings(path, 1)
        if toc12:
            gold_doc["papers"][path.name] = {
                "group": group,
                "paper_id": pid,
                "toc_level_1": toc1,
                "toc_levels_1_2": toc12,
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
        rows.append(row)
        print(
            f"{path.name}: status={row['status']} ms={row['duration_ms']:.0f} "
            f"parse_ms={row['parse_ms']} predict_ms={row['predict_ms']} "
            f"sections={row['n_sections']} refs={row['n_references']} "
            f"authors={row['n_authors']} abstract_chars={row['abstract_chars']}",
            flush=True,
        )

    ok = [r for r in rows if r["status"] == "ok"]
    sec_rows = [r for r in rows if "section_metrics_provisional" in r]
    accs = [r["section_metrics_provisional"]["levels_1_2"]["section_split_accuracy"]
            for r in sec_rows]
    precs = [r["section_metrics_provisional"]["levels_1_2"]["heading_precision"]
             for r in sec_rows]
    recs = [r["section_metrics_provisional"]["levels_1_2"]["heading_recall"]
            for r in sec_rows]
    times = [r["duration_ms"] for r in rows]
    summary = {
        "n_pdfs": len(rows),
        "n_ok": len(ok),
        "extraction_success_rate": round(len(ok) / len(rows), 4) if rows else None,
        "schema_valid_all": all(r["schema_valid"] for r in rows) if rows else None,
        "median_ms": round(statistics.median(times), 2) if times else None,
        "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2) if times else None,
        "max_ms": round(max(times), 2) if times else None,
        "total_time_s": round(sum(times) / 1000, 2) if times else None,
        "median_sections": round(statistics.median([r["n_sections"] for r in ok]), 1) if ok else None,
        "median_references": round(statistics.median([r["n_references"] for r in ok]), 1) if ok else None,
        "total_citation_markers": sum(r["n_citation_markers"] for r in ok),
        "non_b_id_citation_markers": sum(r["n_citation_markers_non_b_id"] for r in ok),
        "papers_with_reference_leak": sum(
            1 for r in ok if r["references_leaked_into_full_text"] > 0
        ),
        "metadata_providers_seen": sorted({r["metadata_provider"] for r in ok}),
        "provisional_section_split_accuracy_mean": (
            round(sum(accs) / len(accs), 4) if accs else None
        ),
        "provisional_heading_precision_mean": (
            round(sum(precs) / len(precs), 4) if precs else None
        ),
        "provisional_heading_recall_mean": (
            round(sum(recs) / len(recs), 4) if recs else None
        ),
    }
    result = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "parser": "papermage_vila",
        "adapter": "src/csmc07/parsing/papermage_parser.py",
        "model_name": DEFAULT_MODEL_NAME,
        "versions": _package_versions(),
        "predictor_load_ms": predictor_load_ms,
        "subset": {
            "name": "reference_4_pdfs",
            "description": "All 4 reference PDFs under Pavan/ (identical files to PyMuPDF/GROBID validation)",
            "files": [p.name for _, p in subset],
            "total_pages": total_pages,
        },
        "deviations": [
            "Stock papermage.recipes.CoreRecipe is NOT used: its PubLayNet block predictor URL is dead upstream and iopath cache path fails on Windows.",
            "VILA predictor allenai/ivila-row-layoutlm-finetuned-s2vl-v2 is run in an isolated pinned env (transformers 4.31.0, tokenizers 0.13.3, smashed 0.1.10, vila 0.5.0).",
            "A deterministic heuristic row-grouping blocks layer is attached because PubLayNet block weights cannot be loaded; this is not stock CoreRecipe and not the PubLayNet model.",
            "Only the 4-PDF/86-page reference subset was run in VILA (CPU prediction ~10s/page; full 30-PDF run estimated ~110 minutes).",
        ],
        "summary": summary,
        "per_paper": rows,
    }
    (P2 / "papermage_vila_results.json").write_text(
        json.dumps(result, indent=2, default=str), encoding="utf-8"
    )
    (P2 / "provisional_heading_gold_papermage_subset.json").write_text(
        json.dumps(gold_doc, indent=2, default=str), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
