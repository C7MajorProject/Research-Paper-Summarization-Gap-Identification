"""Probe ARXIV resolve and references/citations for one corpus paper."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import httpx  # noqa: E402

from csmc07.config import load_settings  # noqa: E402

s = load_settings()
headers = {"Accept": "application/json"}
if s.s2_api_key:
    headers["x-api-key"] = s.s2_api_key
base = s.semantic_scholar_base_url.rstrip("/")
out = {}
with httpx.Client(headers=headers, timeout=30.0) as c:
    for label, path in [
        ("resolve_arxiv", "/paper/ARXIV:2601.04377"),
        ("refs", "/paper/ARXIV:2601.04377/references"),
        ("cite", "/paper/ARXIV:2601.04377/citations"),
    ]:
        r = c.get(base + path, params={"limit": 2, "fields": "paperId,title,year"})
        out[label] = {"status": r.status_code, "preview": r.text[:200]}
print(json.dumps(out, indent=2))
