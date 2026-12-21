"""Independent M2 Phase-2 batch: live GROBID parsing of the same 30 real PDFs.

Uses the project's ``GrobidParser`` against a running GROBID service
(http://localhost:8070, docker/docker-compose.grobid.yml). If the service is not
alive the script records the blocker and exits 2 without inventing results.

For each of the 4 reference PDFs in Pavan/ and 26 M1 corpus PDFs in data/corpus_pdfs/:
  * POST /api/processFulltextDocument via GrobidClient/GrobidParser
  * save raw TEI and parsed JSON under results/VALIDATION/phase2/grobid_outputs/
  * measure wall time, Python tracemalloc peak, RSS delta
  * validate ParsedPaper schema, page ranges, unique ids
  * compute provisional heading P/R/F1 and section-split accuracy against the
    validator-built PDF-outline reference (human_verified=false; M2-011 gold absent)

Writes results/VALIDATION/phase2/realpdf_grobid.json (+ console log).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import statistics
import sys
import tempfile
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

import fitz
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_m2_realpdfs import _match_headings_in_order, _toc_headings  # noqa: E402

from csmc07.config import PathSettings, Settings  # noqa: E402
from csmc07.parsing.grobid import GrobidClient  # noqa: E402
from csmc07.parsing.grobid_parser import GrobidParser  # noqa: E402
from csmc07.parsing.headings import normalize_heading  # noqa: E402
from csmc07.schemas import ParsedPaper  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase2"


def _settings(tmp: Path) -> Settings:
    return Settings(
        grobid_url="http://localhost:8070",
        grobid_timeout_s=120,
        paths=PathSettings(
            data=str(tmp / "data"), cache=str(tmp / "data" / "cache"),
            pdfs=str(tmp / "data" / "pdfs"),
            parsed_cache=str(tmp / "data" / "cache" / "parsed"),
            tei_cache=str(tmp / "data" / "cache" / "tei"),
            s2_cache=str(tmp / "data" / "cache" / "s2"),
            db=str(tmp / "data" / "csmc07.sqlite"),
        ),
    )


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:120]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    out_dir = OUT / "grobid_outputs"
    tei_dir = out_dir / "tei"
    parsed_dir = out_dir / "parsed"
    for d in (tei_dir, parsed_dir):
        d.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="csmc07_val_grobid_") as td:
        tmp = Path(td)
        s = _settings(tmp)
        client = GrobidClient(settings=s)
        alive = client.is_alive()
        version = None
        if alive:
            try:
                version = client.version()
            except Exception as exc:
                version = f"version_error: {exc}"
        if not alive:
            blocked = {
                "captured_at_utc": datetime.now(timezone.utc).isoformat(),
                "service": "grobid",
                "url": "http://localhost:8070",
                "alive": False,
                "status": "BLOCKED",
                "note": "GROBID service not reachable; live parsing not executed. No live result claimed.",
            }
            (OUT / "realpdf_grobid.json").write_text(json.dumps(blocked, indent=2), encoding="utf-8")
            print(json.dumps(blocked, indent=2))
            return 2

        parser = GrobidParser(client=client)
        proc = psutil.Process()
        real_pdfs: list[tuple[str, Path]] = [("reference", p) for p in sorted((ROOT / "Pavan").glob("*.pdf"))]
        real_pdfs += [("corpus", p) for p in sorted((ROOT / "data" / "corpus_pdfs").glob("*.pdf"))]
        rows = []
        ok_any = 0
        for group, path in real_pdfs:
            pid = "p_" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]
            rss_before = proc.memory_info().rss
            tracemalloc.start()
            t0 = time.perf_counter()
            err = None
            parsed = None
            try:
                parsed = parser.parse(str(path), pid)
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
            ms = (time.perf_counter() - t0) * 1000
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            rss_after = proc.memory_info().rss

            tei_file = s.tei_cache_dir / f"{pid}.tei.xml"
            if tei_file.exists():
                shutil.copyfile(tei_file, tei_dir / f"{_safe(path.stem)}.tei.xml")

            row: dict = {
                "group": group, "file": path.name, "paper_id": pid,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "duration_ms": round(ms, 2),
                "tracemalloc_peak_kb": round(peak / 1024, 1),
                "rss_delta_kb": round((rss_after - rss_before) / 1024, 1),
                "exception": err,
                "tei_saved": (tei_dir / f"{_safe(path.stem)}.tei.xml").exists(),
                "tei_bytes": (tei_dir / f"{_safe(path.stem)}.tei.xml").stat().st_size
                if (tei_dir / f"{_safe(path.stem)}.tei.xml").exists() else 0,
            }
            if parsed is None:
                row.update({"status": "failed", "errors": [err or "unknown"]})
                rows.append(row)
                print(f"FAILED {path.name}: {err}", flush=True)
                continue

            ok_any += 1
            (parsed_dir / f"{_safe(path.stem)}.json").write_text(
                parsed.model_dump_json(indent=2), encoding="utf-8")
            schema_ok = True
            schema_err = None
            try:
                ParsedPaper.model_validate(parsed.model_dump(mode="json"))
            except Exception as exc:
                schema_ok, schema_err = False, str(exc)
            n_pages = 0
            try:
                d = fitz.open(str(path)); n_pages = d.page_count; d.close()
            except Exception:
                pass
            paragraphs = [p for sec in parsed.sections for p in sec.paragraphs]
            page_ok = all((p.page is None or (1 <= p.page <= max(1, n_pages))) for p in paragraphs)
            unique_sec = len({x.section_id for x in parsed.sections}) == len(parsed.sections)
            unique_para = len({p.para_id for p in paragraphs}) == len(paragraphs)
            markers = [m for p in paragraphs for m in p.citation_markers]
            markers_non_b = sum(1 for m in markers if not re.match(r"^b\d+$", m))
            contexts = [c for p in paragraphs for c in p.citation_contexts]
            ref_ids = {r.ref_id for r in parsed.references}
            resolved = sum(1 for c in contexts if c.ref_id in ref_ids)
            coords_paras = sum(1 for p in paragraphs if p.coords)
            leaked_refs = 0
            for r in parsed.references:
                frag = (r.raw or "")[:60].strip()
                if frag and len(frag) >= 25 and frag in parsed.full_text:
                    leaked_refs += 1

            row.update({
                "status": parsed.parser.status,
                "errors": parsed.parser.errors,
                "parser_name": parsed.parser.name,
                "parser_version": parsed.parser.version,
                "page_count": n_pages,
                "title": parsed.metadata.title,
                "has_title": bool(parsed.metadata.title),
                "n_authors": len(parsed.metadata.authors),
                "abstract_chars": len(parsed.metadata.abstract or ""),
                "n_sections": len(parsed.sections),
                "headings": [x.heading for x in parsed.sections],
                "heading_norms": [x.heading_norm for x in parsed.sections],
                "n_paragraphs": len(paragraphs),
                "n_references": len(parsed.references),
                "full_text_chars": len(parsed.full_text),
                "n_citation_markers": len(markers),
                "n_citation_markers_non_b_id": markers_non_b,
                "n_citation_contexts": len(contexts),
                "citation_context_resolution_rate": round(resolved / len(contexts), 4) if contexts else None,
                "paragraphs_with_coords": coords_paras,
                "coords_coverage": round(coords_paras / len(paragraphs), 4) if paragraphs else 0.0,
                "page_numbers_in_range": page_ok,
                "unique_section_ids": unique_sec,
                "unique_para_ids": unique_para,
                "references_leaked_into_full_text": leaked_refs,
                "schema_valid": schema_ok, "schema_error": schema_err,
                "metadata_provider": parsed.metadata.provider,
            })

            toc12 = _toc_headings(path, 2)
            toc1 = _toc_headings(path, 1)
            if toc12:
                sec_headings = [x.heading for x in parsed.sections if x.heading]
                pred = [x.heading for x in parsed.sections if x.heading and x.heading_norm != "references"]
                pred_no_abstract = [h for h, sec in zip(sec_headings, parsed.sections)
                                    if sec.heading_norm not in ("abstract", "references")]
                gold12 = [h for h in toc12 if normalize_heading(h) != "references"]
                gold1 = [h for h in toc1 if normalize_heading(h) != "references"]
                row["section_metrics_provisional"] = {
                    "gold_source": "pdf_outline_levels_1_2",
                    "levels_1_2": _match_headings_in_order(gold12, pred),
                    "levels_1_only": _match_headings_in_order(gold1, pred),
                    "levels_1_2_excl_abstract_pred": _match_headings_in_order(gold12, pred_no_abstract),
                }
            rows.append(row)
            print(f"{parsed.parser.status} {path.name}: {row['duration_ms']}ms sec={row['n_sections']} "
                  f"refs={row['n_references']} chars={row['full_text_chars']}", flush=True)

    real_ok = [r for r in rows if r.get("status") == "ok"]
    times = [r["duration_ms"] for r in rows]
    peaks = [r["tracemalloc_peak_kb"] for r in rows]
    sec_rows = [r for r in rows if "section_metrics_provisional" in r]
    accs = [r["section_metrics_provisional"]["levels_1_2"]["section_split_accuracy"] for r in sec_rows]
    precs = [r["section_metrics_provisional"]["levels_1_2"]["heading_precision"] for r in sec_rows]
    recs = [r["section_metrics_provisional"]["levels_1_2"]["heading_recall"] for r in sec_rows]
    summary = {
        "real_pdfs_total": len(rows),
        "real_pdfs_ok": len(real_ok),
        "real_pdfs_failed": len(rows) - len(real_ok),
        "extraction_success_rate": round(len(real_ok) / len(rows), 4) if rows else 0.0,
        "error_rate": round((len(rows) - len(real_ok)) / len(rows), 4) if rows else 0.0,
        "median_ms": round(statistics.median(times), 2) if times else None,
        "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2) if times else None,
        "max_ms": round(max(times), 2) if times else None,
        "total_time_s": round(sum(times) / 1000, 2),
        "median_peak_kb": round(statistics.median(peaks), 1) if peaks else None,
        "max_peak_kb": round(max(peaks), 1) if peaks else None,
        "median_paragraphs": round(statistics.median([r["n_paragraphs"] for r in real_ok]), 1) if real_ok else None,
        "median_sections": round(statistics.median([r["n_sections"] for r in real_ok]), 1) if real_ok else None,
        "median_references": round(statistics.median([r["n_references"] for r in real_ok]), 1) if real_ok else None,
        "schema_valid_all": all(r.get("schema_valid") for r in real_ok) if real_ok else False,
        "page_numbers_in_range_all": all(r.get("page_numbers_in_range") for r in real_ok) if real_ok else False,
        "unique_ids_all": all(r.get("unique_section_ids") and r.get("unique_para_ids") for r in real_ok) if real_ok else False,
        "coords_coverage_mean": round(sum(r["coords_coverage"] for r in real_ok) / len(real_ok), 4) if real_ok else None,
        "metadata_providers_seen": sorted({r["metadata_provider"] for r in real_ok}) if real_ok else [],
        "total_citation_markers": sum(r["n_citation_markers"] for r in real_ok),
        "non_b_id_citation_markers": sum(r["n_citation_markers_non_b_id"] for r in real_ok),
        "papers_with_reference_leak": sum(1 for r in real_ok if r["references_leaked_into_full_text"] > 0),
        "toc_papers_with_provisional_gold": len(sec_rows),
        "provisional_section_split_accuracy_mean": round(sum(accs) / len(accs), 4) if accs else None,
        "provisional_section_split_accuracy_min": min(accs) if accs else None,
        "provisional_section_split_accuracy_max": max(accs) if accs else None,
        "provisional_heading_precision_mean": round(sum(p for p in precs if p is not None) / len([p for p in precs if p is not None]), 4) if any(p is not None for p in precs) else None,
        "provisional_heading_recall_mean": round(sum(x for x in recs if x is not None) / len([x for x in recs if x is not None]), 4) if any(x is not None for x in recs) else None,
    }
    out = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "service": "grobid",
        "url": "http://localhost:8070",
        "alive": True,
        "grobid_version": version,
        "parser": "grobid",
        "summary": summary,
        "per_paper": rows,
    }
    (OUT / "realpdf_grobid.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print("SUMMARY:", json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
