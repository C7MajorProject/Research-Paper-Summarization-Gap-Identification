"""Independent M2 Phase-2 batch: parser router with live GROBID up (auto / cache / fallback).

Prerequisite: GROBID alive at http://localhost:8070. If not, writes a BLOCKED record
and exits 2. Uses a temporary cache directory so product data/cache is untouched.

Measures on the same 26 M1 corpus PDFs (+4 reference PDFs):
  * prefer='auto', force=True : parser chosen, status, fallback frequency, latency
  * prefer='auto', force=False: cache hit latency vs first pass
  * statuses, errors, schema validity, cache files written

Writes results/VALIDATION/phase2/router_live_up.json.
"""
from __future__ import annotations

import hashlib
import json
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from csmc07.config import PathSettings, Settings
from csmc07.parsing.grobid import GrobidClient
from csmc07.parsing.router import ParserRouter
from csmc07.schemas import ParsedPaper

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


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="csmc07_val_router_up_") as td:
        tmp = Path(td)
        s = _settings(tmp)
        if not GrobidClient(settings=s).is_alive():
            blocked = {"captured_at_utc": datetime.now(timezone.utc).isoformat(),
                       "service": "grobid", "alive": False, "status": "BLOCKED",
                       "note": "GROBID not reachable; live router test not executed."}
            (OUT / "router_live_up.json").write_text(json.dumps(blocked, indent=2), encoding="utf-8")
            print(json.dumps(blocked, indent=2))
            return 2
        router = ParserRouter(settings=s)
        pdfs = [("reference", p) for p in sorted((ROOT / "Pavan").glob("*.pdf"))]
        pdfs += [("corpus", p) for p in sorted((ROOT / "data" / "corpus_pdfs").glob("*.pdf"))]
        rows = []
        times = []
        statuses: dict[str, int] = {}
        parsers: dict[str, int] = {}
        fallback = 0
        ok_count = 0
        for group, p in pdfs:
            pid = "p_" + hashlib.sha256(p.read_bytes()).hexdigest()[:12]
            t0 = time.perf_counter()
            r = router.parse(str(p), pid, prefer="auto", force=True)
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            statuses[r.parser.status] = statuses.get(r.parser.status, 0) + 1
            parsers[r.parser.name] = parsers.get(r.parser.name, 0) + 1
            if r.parser.status == "fallback":
                fallback += 1
            if r.parser.status in ("ok", "fallback"):
                ok_count += 1
            schema_ok = True
            try:
                ParsedPaper.model_validate(r.model_dump(mode="json"))
            except Exception:
                schema_ok = False
            rows.append({
                "group": group, "file": p.name, "status": r.parser.status,
                "parser": r.parser.name, "fallback_from": r.parser.fallback_from,
                "errors": r.parser.errors[:3], "duration_ms": round(ms, 2),
                "n_sections": len(r.sections), "n_references": len(r.references),
                "schema_valid": schema_ok,
            })
            print(f"{r.parser.status:8s} {r.parser.name:7s} {p.name}: {ms:.0f}ms sec={len(r.sections)} refs={len(r.references)}", flush=True)

        # second pass with force=False -> cache hit timings
        cache_times = []
        cache_status = {}
        for group, p in pdfs[:5]:
            pid = "p_" + hashlib.sha256(p.read_bytes()).hexdigest()[:12]
            t0 = time.perf_counter()
            r = router.parse(str(p), pid, prefer="auto", force=False)
            ms = (time.perf_counter() - t0) * 1000
            cache_times.append(ms)
            cache_status[r.parser.status] = cache_status.get(r.parser.status, 0) + 1
        cache_files = list(s.parsed_cache_dir.glob("*.json"))

        out = {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "service": "grobid", "alive": True,
            "summary": {
                "n_pdfs": len(pdfs), "n_ok_or_fallback": ok_count,
                "fallback_count": fallback,
                "fallback_frequency": round(fallback / len(pdfs), 4) if pdfs else 0.0,
                "statuses": statuses, "parsers": parsers,
                "schema_valid_all": all(r["schema_valid"] for r in rows),
                "median_ms": round(statistics.median(times), 2),
                "p95_ms": round(sorted(times)[max(0, int(0.95 * len(times)) - 1)], 2),
                "max_ms": round(max(times), 2),
                "total_time_s": round(sum(times) / 1000, 2),
            },
            "cache_second_pass": {
                "n": len(cache_times),
                "median_ms": round(statistics.median(cache_times), 2) if cache_times else None,
                "statuses": cache_status,
                "cache_files_written": len(cache_files),
            },
            "rows": rows,
        }
        (OUT / "router_live_up.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
        print("SUMMARY:", json.dumps(out["summary"], indent=2), flush=True)
        print("CACHE:", json.dumps(out["cache_second_pass"], indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
