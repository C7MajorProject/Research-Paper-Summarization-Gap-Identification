"""Collect live GROBID TEI fixtures for the reference PDFs (M2-022).

Requires a running GROBID service (see docs/GROBID_SETUP.md). Saves TEI to
tests/fixtures/tei/<slug>.tei.xml and a run report to results/M2-022/live_run.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from csmc07.parsing.grobid import GrobidClient  # noqa: E402
from csmc07.parsing.tei import tei_to_parsed  # noqa: E402

SLUGS = {
    "Attention Is All You Need (Transformers).pdf": "attention",
    "BART Denoising Sequence-to-Sequence Pre-training.pdf": "bart",
    "PEGASUS Pre-training with Extracted Gap-sentences for Abstractive Summarization.pdf": "pegasus",
    "SciBERT A Pretrained Language Model for Scientific Text.pdf": "scibert",
}


def main() -> int:
    client = GrobidClient()
    if not client.is_alive():
        print("GROBID is not running; start it with: bash scripts/start_grobid.sh", file=sys.stderr)
        return 2
    version = client.version()
    out_dir = ROOT / "tests" / "fixtures" / "tei"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"grobid_version": version, "papers": {}}
    for name, slug in SLUGS.items():
        pdf = ROOT / "Pavan" / name
        if not pdf.exists():
            report["papers"][name] = {"status": "MISSING_PDF"}
            continue
        try:
            tei = client.process_fulltext(pdf)
            (out_dir / f"{slug}.tei.xml").write_text(tei, encoding="utf-8")
            parsed = tei_to_parsed(tei, "p_0123456789ab", pdf_path=str(pdf), parser_version=version)
            report["papers"][name] = {
                "status": "OK",
                "tei_chars": len(tei),
                "sections": len(parsed.sections),
                "references": len(parsed.references),
                "title": parsed.metadata.title,
            }
        except Exception as exc:
            report["papers"][name] = {"status": "ERROR", "error": str(exc)}
    ev = ROOT / "results" / "M2-022"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "live_run.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
