"""Write ``results/M2-042/dedup_eval.json`` from the 50-pair evaluation set."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from csmc07.retrieval.dedup_eval import evaluate_pairs  # noqa: E402


def main() -> None:
    result = evaluate_pairs()
    out_dir = ROOT / "results" / "M2-042"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "dedup_eval.json"
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {k: result[k] for k in ("n_pairs", "tp", "fp", "fn", "tn", "precision", "recall", "f1")}
        )
    )
    print(out_path)


if __name__ == "__main__":
    main()
