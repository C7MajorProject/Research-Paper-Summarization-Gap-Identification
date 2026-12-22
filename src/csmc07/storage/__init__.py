"""Persistence layer for M2 (M2-050).

SQLite is the default development database; any SQLAlchemy URL (for example
PostgreSQL) can be supplied through ``Settings.database_url``.  Public callers
use :class:`csmc07.storage.repo.Repo`; the SQLAlchemy tables are implementation
details.
"""
from __future__ import annotations

from csmc07.storage.repo import Repo, StorageError

__all__ = ["Repo", "StorageError"]
