"""Independent M2 integration / absence checks + papermage blocker probe.

1. M1 -> M2 flow on the 26 M1 corpus PDFs: ingest_pdf (store under temp data/pdfs)
   then PyMuPDF parse of the *stored* file (and router prefer='pymupdf' on a subset),
   checking paper_id consistency and schema validity.
2. Verifies the absence of retrieval / storage / API / batch / chunking / papermage
   adapter / M2 evaluation harness modules expected by the M2 plan.
3. Captures the exact papermage 0.20.0 import / dependency blocker without
   downgrading project transformers/tokenizers.
4. Captures live Semantic Scholar HTTP 429 probe result and absence of API key.
5. Records that pytest live-GROBID tests are skipped unless the service is alive.

Writes results/VALIDATION/phase2/m2_integration_and_absence.json
"""
from __future__ import annotations

import hashlib
import importlib.metadata as md
import importlib.util
import json
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from csmc07.config import PathSettings, Settings
from csmc07.ingestion.validate import ingest_pdf
from csmc07.parsing.pymupdf_parser import PyMuPdfParser
from csmc07.parsing.router import ParserRouter
from csmc07.schemas import ParsedPaper

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase2"


def _settings(tmp: Path) -> Settings:
    return Settings(
        paths=PathSettings(
            data=str(tmp / "data"), cache=str(tmp / "data" / "cache"),
            pdfs=str(tmp / "data" / "pdfs"),
            parsed_cache=str(tmp / "data" / "cache" / "parsed"),
            tei_cache=str(tmp / "data" / "cache" / "tei"),
            s2_cache=str(tmp / "data" / "cache" / "s2"),
            db=str(tmp / "data" / "csmc07.sqlite"),
        ),
    )


def _pkg(name: str):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    out: dict = {"captured_at_utc": datetime.now(timezone.utc).isoformat()}

    # --- 1. M1 -> M2 ingest -> parse flow on stored PDFs -----------------
    corpus = sorted((ROOT / "data" / "corpus_pdfs").glob("*.pdf"))
    with tempfile.TemporaryDirectory(prefix="csmc07_val_m1m2_") as td:
        tmp = Path(td)
        s = _settings(tmp)
        parser = PyMuPdfParser()
        router = ParserRouter(settings=s)
        rows = []
        t_ing, t_parse = [], []
        for p in corpus:
            t0 = time.perf_counter()
            ing = ingest_pdf(str(p), settings=s)
            ing_ms = (time.perf_counter() - t0) * 1000
            t_ing.append(ing_ms)
            stored = Path(ing.path) if ing.path else None
            row = {
                "file": p.name, "ingest_ok": ing.ok, "ingest_error": ing.error,
                "paper_id": ing.paper_id, "source_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "ingest_sha256": ing.sha256, "stored_exists": bool(stored and stored.exists()),
                "ingest_ms": round(ing_ms, 2),
            }
            if ing.ok and stored and stored.exists():
                t0 = time.perf_counter()
                parsed = parser.parse(str(stored), ing.paper_id)
                pms = (time.perf_counter() - t0) * 1000
                t_parse.append(pms)
                schema_ok = True
                try:
                    ParsedPaper.model_validate(parsed.model_dump(mode="json"))
                except Exception:
                    schema_ok = False
                row.update({
                    "parse_status": parsed.parser.status, "parse_ms": round(pms, 2),
                    "parse_paper_id_matches": parsed.paper_id == ing.paper_id,
                    "n_sections": len(parsed.sections), "n_references": len(parsed.references),
                    "full_text_chars": len(parsed.full_text), "schema_valid": schema_ok,
                })
            rows.append(row)

        # router forced pymupdf over stored copies (first 3) to confirm routing path
        router_rows = []
        for row in rows[:3]:
            stored = s.pdfs_dir / f"{row['paper_id']}.pdf"
            r = router.parse(str(stored), row["paper_id"], prefer="pymupdf", force=True)
            router_rows.append({
                "file": row["file"], "status": r.parser.status, "parser": r.parser.name,
                "paper_id_matches": r.paper_id == row["paper_id"],
                "n_sections": len(r.sections), "n_references": len(r.references),
                "cache_created": (s.parsed_cache_dir / f"{row['paper_id']}.pymupdf.json").exists(),
            })

    ok_rows = [r for r in rows if r.get("parse_status") == "ok"]
    out["m1_to_m2_ingest_parse"] = {
        "n_pdfs": len(rows),
        "ingest_ok": sum(1 for r in rows if r["ingest_ok"]),
        "parse_ok": len(ok_rows),
        "parse_success_rate": round(len(ok_rows) / len(rows), 4) if rows else 0.0,
        "paper_id_consistent": all(r.get("parse_paper_id_matches") for r in ok_rows),
        "schema_valid_all": all(r.get("schema_valid") for r in ok_rows),
        "median_ingest_ms": round(statistics.median(t_ing), 2),
        "median_parse_ms": round(statistics.median(t_parse), 2) if t_parse else None,
        "router_forced_pymupdf": router_rows,
        "rows": rows,
    }

    # --- 2. expected-but-absent module/file checks -----------------------
    expected_absent = {
        "M2-031 adapter": "src/csmc07/parsing/papermage_parser.py",
        "M2-047 chunking": "src/csmc07/parsing/chunking.py",
        "M2-040-046 retrieval package": "src/csmc07/retrieval",
        "M2-050 storage package": "src/csmc07/storage",
        "M2-062 batch pipeline": "src/csmc07/pipeline.py",
        "M2-063 API package": "src/csmc07/api",
        "M2-060/061 analysis package (optional)": "src/csmc07/analysis",
        "M2-030 parser eval harness": "src/csmc07/evaluation/parser_eval.py",
        "M2-030 eval runner": "scripts/run_parser_eval.py",
        "M2-011 parser testset dir": "tests/parser_testset",
        "M2-070 e2e integration test": "tests/integration/test_m2_end_to_end.py",
        "M2-070 demo script": "scripts/demo_m2.py",
        "M2-030 parser comparison report": "docs/M2_PARSER_COMPARISON_REPORT.md",
        "M2-070 completion report": "docs/M2_COMPLETION_REPORT.md",
        "M3 train/": "train",
        "M3 evaluation/": "src/csmc07/evaluation",
        "M3 summarization/": "src/csmc07/summarization",
        "M3 llm/": "src/csmc07/llm",
        "M3 config base": "config/m3/base.yaml",
        "M3 config protocol": "config/m3/protocol.yaml",
        "M3 config bart": "config/m3/bart.yaml",
        "M3 config t5": "config/m3/t5.yaml",
        "M3 config pegasus": "config/m3/pegasus.yaml",
        "M3 config led": "config/m3/led.yaml",
        "M3 config longt5": "config/m3/longt5.yaml",
        "M3 config llm": "config/m3/llm.yaml",
        "M3 summarizers.yaml": "config/summarizers.yaml",
        "M3 notebook": "notebooks/colab_finetune.ipynb",
        "M3 Makefile": "Makefile",
        "M3 reproduce doc": "docs/M3_REPRODUCE.md",
        "M3 requirements-train": "requirements-train.txt",
        "M3 run_m3_all": "scripts/run_m3_all.sh",
    }
    out["expected_paths"] = {
        "absent": {k: v for k, v in expected_absent.items() if not (ROOT / v).exists()},
        "present": {k: v for k, v in expected_absent.items() if (ROOT / v).exists()},
    }

    # --- 3. package state + papermage blocker ----------------------------
    out["packages"] = {p: _pkg(p) for p in [
        "papermage", "semanticscholar", "bert-score", "transformers", "tokenizers",
        "torch", "smashed", "pdfplumber", "ncls",
    ]}
    pm_import = {"import_papermage": None, "import_recipes": None, "CoreRecipe": None}
    try:
        import papermage  # noqa: F401
        pm_import["import_papermage"] = "ok"
    except Exception as exc:
        pm_import["import_papermage"] = f"{type(exc).__name__}: {exc}"
    try:
        import papermage.recipes  # noqa: F401
        pm_import["import_recipes"] = "ok"
    except Exception as exc:
        pm_import["import_recipes"] = f"{type(exc).__name__}: {exc}"
    try:
        from papermage.recipes import CoreRecipe  # noqa: F401
        pm_import["CoreRecipe"] = "ok"
    except Exception as exc:
        pm_import["CoreRecipe"] = f"{type(exc).__name__}: {exc}"
    out["papermage_probe"] = pm_import
    out["papermage_version"] = _pkg("papermage")
    out["papermage_adapter_present"] = (ROOT / "src" / "csmc07" / "parsing" / "papermage_parser.py").exists()

    # --- 4. live Semantic Scholar probe ----------------------------------
    import os
    s2 = {"api_key_present": bool(os.environ.get("SEMANTIC_SCHOLAR_API_KEY")), "probes": []}
    for url in [
        "https://api.semanticscholar.org/graph/v1/paper/search?query=research%20gap%20identification&limit=1&fields=paperId,title",
        "https://api.semanticscholar.org/graph/v1/paper/DOI:10.48550/arXiv.1706.03762/references?limit=1&fields=paperId,title",
    ]:
        try:
            r = httpx.get(url, timeout=20.0)
            s2["probes"].append({"url": url, "status_code": r.status_code,
                                 "body_preview": r.text[:200]})
        except Exception as exc:
            s2["probes"].append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
    out["semantic_scholar_live_probe"] = s2

    # --- 5. git tags / frozen protocol presence --------------------------
    import subprocess
    def _run(args):
        p = subprocess.run(args, capture_output=True, text=True, cwd=ROOT)
        return p.stdout.strip()
    out["git"] = {
        "head": _run(["git", "rev-parse", "HEAD"]),
        "branch": _run(["git", "branch", "--show-current"]),
        "tags": _run(["git", "tag", "--list"]).splitlines(),
        "status_short": _run(["git", "status", "--short"]).splitlines(),
    }

    out["summary"] = {
        "m1_to_m2_pdfs": len(rows),
        "m1_to_m2_parsed_ok": len(ok_rows),
        "expected_paths_absent_count": len(out["expected_paths"]["absent"]),
        "expected_paths_present_count": len(out["expected_paths"]["present"]),
        "papermage_CoreRecipe": pm_import["CoreRecipe"],
        "s2_api_key_present": s2["api_key_present"],
        "s2_status_codes": [p.get("status_code") for p in s2["probes"]],
        "protocol_v1_tag_present": "protocol-v1" in out["git"]["tags"],
    }
    (OUT / "m2_integration_and_absence.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out["summary"], indent=2))
    print("papermage:", json.dumps(pm_import, indent=2))
    print("s2:", json.dumps(s2["probes"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
