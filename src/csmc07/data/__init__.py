"""Dataset loaders and deterministic split helpers for M1 (official 1.1-1.3).

All loaders in this package fail closed on licence: they consult
``csmc07.licences.is_use_permitted`` before reading dataset content and raise
:class:`DatasetLicenceError` when the registry does not permit the requested
use.  Split ids are deterministic hash assignments seeded with 42.
"""
from __future__ import annotations


class DatasetLicenceError(PermissionError):
    """Raised when the licence registry does not permit the requested use."""
