"""Export the FastAPI OpenAPI schema to docs/openapi.json (M2-063).

Usage:
    python scripts/export_openapi.py [--out docs/openapi.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from csmc07.api.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def export_openapi(out_path: str | Path) -> tuple[Path, dict]:
    """Generate the schema from the real app and write indented JSON."""
    app = create_app()
    schema = app.openapi()
    target = Path(out_path)
    if not target.is_absolute():
        target = ROOT / target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target, schema


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export docs/openapi.json for the M2 API")
    parser.add_argument("--out", default="docs/openapi.json", help="Output path")
    args = parser.parse_args(argv)
    target, schema = export_openapi(args.out)
    routes = sorted(schema.get("paths", {}).keys())
    print(json.dumps({"path": str(target), "openapi": schema.get("openapi"), "paths": routes}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
