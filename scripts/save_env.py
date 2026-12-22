"""Write results/<TASK-ID>/env.json with interpreter, package versions, git commit, seed.

Usage: python scripts/save_env.py M2-001 [extra.json ...]
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = [
    "pydantic", "pydantic-settings", "PyYAML", "httpx", "sqlalchemy", "fastapi", "uvicorn",
    "pymupdf", "lxml", "rapidfuzz", "numpy", "pytest", "respx", "rouge-score", "bert-score",
    "transformers", "peft", "accelerate", "datasets", "sentencepiece", "torch", "spacy",
    "sentence-transformers", "semanticscholar", "papermage", "ruff", "scikit-learn", "pandas",
]


def _version(name: str) -> str | None:
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return None


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def collect(task_id: str, seed: int = 42) -> dict:
    versions = {p: _version(p) for p in PACKAGES if _version(p) is not None}
    return {
        "task_id": task_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "seed": seed,
        "packages": versions,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    task_id = sys.argv[1]
    out_dir = ROOT / "results" / task_id
    out_dir.mkdir(parents=True, exist_ok=True)
    data = collect(task_id)
    (out_dir / "env.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"wrote {out_dir / 'env.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
