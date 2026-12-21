"""Create the M2 SQLite/PostgreSQL schema (M2-050).

Usage:
    python scripts/init_db.py [--database-url URL] [--settings PATH]

Without ``--database-url`` the URL is taken from ``Settings.database_url`` or
``Settings.paths.db`` (SQLite by default).
"""
from __future__ import annotations

import argparse
import json

from csmc07.config import load_settings
from csmc07.storage import Repo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialise the CSM-C07 database schema.")
    parser.add_argument("--database-url", default=None, help="SQLAlchemy URL (overrides settings)")
    parser.add_argument("--settings", default=None, help="Path to settings.yaml")
    args = parser.parse_args(argv)

    settings = load_settings(args.settings) if args.settings else load_settings()
    repo = Repo(settings, database_url=args.database_url)
    try:
        repo.create_all()
        payload = {
            "database_url": str(repo.engine.url).replace(repo.engine.url.password or "", "***")
            if repo.engine.url.password
            else str(repo.engine.url),
            "tables": repo.schema_tables(),
            "counts": repo.table_counts(),
        }
        print(json.dumps(payload, indent=2))
    finally:
        repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
