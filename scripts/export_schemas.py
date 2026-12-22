"""Export JSON Schemas for all data contracts to docs/schemas/*.json."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from csmc07.schemas import export_json_schemas  # noqa: E402


def main() -> int:
    out = ROOT / "docs" / "schemas"
    written = export_json_schemas(str(out))
    print(f"Wrote {len(written)} schema files to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
