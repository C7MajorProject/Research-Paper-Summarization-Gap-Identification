"""M2-043 fetch attempt on 10 corpus-manifest papers; writes fetch_stats.json."""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from csmc07.config import load_settings  # noqa: E402
from csmc07.retrieval.normalize import to_paper_record  # noqa: E402
from csmc07.retrieval.pdf_fetch import fetch_pdf  # noqa: E402

MANIFEST = ROOT / "m1" / "data" / "corpus_manifest.csv"


def main() -> None:
    out_dir = ROOT / "results" / "M2-043"
    out_dir.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("r", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("arxiv_id")][:10]

    settings = load_settings()
    attempts = []
    for row in rows:
        record = to_paper_record(
            "arxiv",
            {
                "arxiv_id": row["arxiv_id"],
                "title": row.get("title") or "",
                "year": row.get("year") or None,
                "doi": row.get("doi") if row.get("doi") not in (None, "", "N/A") else None,
            },
        )
        result = fetch_pdf(record, settings)
        attempts.append(
            {
                "corpus_id": row.get("corpus_id"),
                "arxiv_id": row.get("arxiv_id"),
                "licence_status": row.get("licence_status"),
                "licence_found": row.get("licence_found"),
                "ok": result.ok,
                "error": result.error,
                "paper_id": result.paper_id,
                "size_bytes": result.size_bytes,
                "page_count": result.page_count,
                "sha256": result.sha256,
            }
        )
        print(row.get("corpus_id"), result.ok, result.error)

    ok = sum(1 for a in attempts if a["ok"])
    stats = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "n_attempted": len(attempts),
        "n_ok": ok,
        "n_failed": len(attempts) - ok,
        "success_rate": ok / len(attempts) if attempts else 0.0,
        "attempts": attempts,
    }
    (out_dir / "fetch_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps({k: stats[k] for k in ("n_attempted", "n_ok", "n_failed", "success_rate")}))


if __name__ == "__main__":
    main()
