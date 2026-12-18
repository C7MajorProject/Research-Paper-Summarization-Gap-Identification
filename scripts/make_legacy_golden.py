"""Generate golden outputs of the preserved legacy gap engine (M2-002).

Runs legacy/gap_engine.py (verbatim copy of Pavan/gap_engine.py) on local fixture
PDFs with fixed seed and writes tests/fixtures/golden/legacy_<name>.json + env.
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIXTURES = {
    "synthetic_paper": ROOT / "tests" / "fixtures" / "pdfs" / "synthetic_paper.pdf",
    "bart_paper": ROOT / "Pavan" / "BART Denoising Sequence-to-Sequence Pre-training.pdf",
    "scibert_paper": ROOT / "Pavan" / "SciBERT A Pretrained Language Model for Scientific Text.pdf",
}


def main() -> int:
    import numpy as np
    import torch

    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)

    from legacy import gap_engine  # noqa: E402  (loads models at import by design)

    out_dir = ROOT / "tests" / "fixtures" / "golden"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, pdf in FIXTURES.items():
        if not pdf.exists():
            print(f"SKIP missing fixture {pdf}")
            continue
        t0 = time.perf_counter()
        result = gap_engine.identify_research_gaps(str(pdf))
        dt = time.perf_counter() - t0
        target = out_dir / f"legacy_{name}.json"
        target.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        written.append(name)
        print(f"{name}: {len(result['identified_gaps'])} gaps, {dt:.1f}s -> {target}")

    ev = ROOT / "results" / "M2-002"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "golden_manifest.json").write_text(
        json.dumps({"fixtures": written, "seed": 42}, indent=2), encoding="utf-8"
    )
    return 0 if written else 1


if __name__ == "__main__":
    raise SystemExit(main())
