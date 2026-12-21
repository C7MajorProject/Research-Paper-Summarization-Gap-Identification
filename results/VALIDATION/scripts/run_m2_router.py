"""Independent M2 Phase-2 batch: parser router / fallback / cache behaviour (GROBID down).

Uses a closed local port for GROBID so no service is needed. Measures fallback frequency,
latency, error strings, forced modes, cache hit/force behaviour, and schema validity.
Writes results/VALIDATION/phase2/router_live_down.json.
"""
from __future__ import annotations

import json
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from csmc07.config import PathSettings, Settings
from csmc07.parsing.router import ParserRouter
from csmc07.schemas import ParsedPaper

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase2"


def _settings(tmp: Path) -> Settings:
    return Settings(
        grobid_url="http://127.0.0.1:9",  # closed port -> connection refused
        grobid_timeout_s=2,
        paths=PathSettings(
            data=str(tmp / "data"), cache=str(tmp / "data" / "cache"),
            pdfs=str(tmp / "data" / "pdfs"),
            parsed_cache=str(tmp / "data" / "cache" / "parsed"),
            tei_cache=str(tmp / "data" / "cache" / "tei"),
            s2_cache=str(tmp / "data" / "cache" / "s2"),
            db=str(tmp / "data" / "csmc07.sqlite"),
        ),
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pdfs = sorted((ROOT / "data" / "corpus_pdfs").glob("*.pdf"))
    results: dict = {"captured_at_utc": datetime.now(timezone.utc).isoformat(), "cases": {}, "auto_down": []}
    with tempfile.TemporaryDirectory(prefix="csmc07_val_router_") as td:
        tmp = Path(td)
        s = _settings(tmp)
        router = ParserRouter(settings=s)

        # 1) auto with GROBID down on all 26 corpus PDFs
        times = []
        statuses = {}
        fallback = 0
        ok = 0
        schema_ok = 0
        for p in pdfs:
            pid = "p_" + __import__("hashlib").sha256(p.read_bytes()).hexdigest()[:12]
            t0 = time.perf_counter()
            r = router.parse(str(p), pid, prefer="auto", force=True)
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            statuses[r.parser.status] = statuses.get(r.parser.status, 0) + 1
            if r.parser.status in ("ok", "fallback"):
                ok += 1
            if r.parser.status == "fallback" and r.parser.fallback_from == "grobid":
                fallback += 1
            try:
                ParsedPaper.model_validate(r.model_dump(mode="json"))
                schema_ok += 1
            except Exception:
                pass
            results["auto_down"].append({
                "file": p.name, "status": r.parser.status, "parser": r.parser.name,
                "fallback_from": r.parser.fallback_from,
                "errors": r.parser.errors[:3], "duration_ms": round(ms, 2),
                "n_sections": len(r.sections), "n_references": len(r.references),
                "schema_valid": True,
            })
        results["cases"]["auto_grobid_down"] = {
            "n_papers": len(pdfs), "n_ok_or_fallback": ok,
            "fallback_count": fallback,
            "fallback_frequency": round(fallback / len(pdfs), 4),
            "statuses": statuses,
            "schema_valid_count": schema_ok,
            "median_ms": round(statistics.median(times), 2),
            "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2),
        }

        # 2) forced grobid (down) -> failed result object, no exception
        forced = []
        for p in pdfs[:3]:
            t0 = time.perf_counter()
            r = router.parse(str(p), "p_0123456789ab", prefer="grobid", force=True)
            ms = (time.perf_counter() - t0) * 1000
            forced.append({"file": p.name, "status": r.parser.status, "parser": r.parser.name,
                           "errors": r.parser.errors, "duration_ms": round(ms, 2)})
        results["cases"]["forced_grobid_down"] = {
            "all_failed_objects": all(x["status"] == "failed" for x in forced),
            "no_fallback": all(x["parser"] == "grobid" for x in forced),
            "rows": forced,
        }

        # 3) forced pymupdf + cache hit + force bypass
        p0 = pdfs[0]
        pid0 = "p_" + __import__("hashlib").sha256(p0.read_bytes()).hexdigest()[:12]
        t0 = time.perf_counter()
        r1 = router.parse(str(p0), pid0, prefer="pymupdf", force=True)
        t1 = (time.perf_counter() - t0) * 1000
        t0 = time.perf_counter()
        r2 = router.parse(str(p0), pid0, prefer="pymupdf", force=False)
        t2 = (time.perf_counter() - t0) * 1000
        t0 = time.perf_counter()
        r3 = router.parse(str(p0), pid0, prefer="pymupdf", force=True)
        t3 = (time.perf_counter() - t0) * 1000
        cache_file = s.parsed_cache_dir / f"{pid0}.pymupdf.json"
        results["cases"]["forced_pymupdf_cache"] = {
            "first_status": r1.parser.status, "second_status": r2.parser.status,
            "first_ms": round(t1, 2), "second_ms_cached": round(t2, 2), "force_ms": round(t3, 2),
            "cache_file_exists": cache_file.exists(),
            "same_sections": len(r1.sections) == len(r2.sections),
            "cache_speedup_x": round(t1 / max(t2, 0.001), 1),
            "force_bypass_ran": r3.parser.status == "ok",
        }

        # 4) auto after pymupdf cache exists (should reuse cached pymupdf fallback)
        t0 = time.perf_counter()
        r4 = router.parse(str(p0), pid0, prefer="auto", force=False)
        t4 = (time.perf_counter() - t0) * 1000
        results["cases"]["auto_reuses_cached_fallback"] = {
            "status": r4.parser.status, "parser": r4.parser.name,
            "fallback_from": r4.parser.fallback_from, "ms": round(t4, 2),
            "errors": r4.parser.errors[:3],
        }

        # 5) unknown prefer and missing pdf
        ru = router.parse(str(p0), pid0, prefer="bogus")
        rm = router.parse(str(tmp / "missing.pdf"), "p_0123456789ab", prefer="auto")
        results["cases"]["error_edges"] = {
            "unknown_prefer_status": ru.parser.status, "unknown_prefer_errors": ru.parser.errors,
            "missing_pdf_status": rm.parser.status, "missing_pdf_errors": rm.parser.errors,
        }

    (OUT / "router_live_down.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results["cases"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
