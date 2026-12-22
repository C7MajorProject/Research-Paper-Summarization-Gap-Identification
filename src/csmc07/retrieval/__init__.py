"""Related-paper retrieval (M2-040 .. M2-046).

Modules
-------
``normalize``  metadata normalisation and deterministic ids (M2-041)
``http``       shared retrying/caching JSON client (M2-040)
``semantic_scholar``        search provider (M2-040)
``semantic_scholar_graph``  paper resolution, references and citations (M2-045)
``dedup``      union-find deduplication (M2-042)
``pdf_fetch``  open-access PDF fetch with licence guard (M2-043)
``links``      related-paper links for a parsed paper (M2-046)
"""
from __future__ import annotations

from csmc07.retrieval.base import ProviderError

__all__ = ["ProviderError"]
