"""Parser router with quality gate, fallback and JSON cache (M2-024).

Policy (ALGORITHM_SELECTION §1):
- ``prefer="auto"``: try GROBID; accept if the quality gate passes
  (non-empty title, >= min_sections sections, >= min_chars full_text).
  Otherwise fall back to PyMuPDF and mark ``ParserInfo.status="fallback"`` with
  ``fallback_from="grobid"`` and all collected errors.
- ``prefer="grobid"`` / ``prefer="pymupdf"``: force one parser, no fallback.
- Failures never raise; a failed result object with ``status="failed"`` is returned.
- Parsed JSON is cached at ``data/cache/parsed/{paper_id}.{parser}.json`` keyed by
  (PDF sha256, parser version); ``force=True`` bypasses/overwrites the cache.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any

from csmc07.config import Settings, get_settings
from csmc07.parsing.base import ParserError
from csmc07.parsing.grobid_parser import GrobidParser
from csmc07.parsing.pymupdf_parser import PyMuPdfParser, _parser_version
from csmc07.schemas import PaperRecord, ParsedPaper, ParserInfo, utcnow

logger = logging.getLogger(__name__)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ParserRouter:
    """Route PDFs through GROBID (primary) and PyMuPDF (fallback) with caching."""

    def __init__(
        self,
        parsers: dict[str, Any] | None = None,
        settings: Settings | None = None,
        cache_dir: str | Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        if parsers is None:
            parsers = {
                "grobid": GrobidParser(settings=self.settings),
                "pymupdf": PyMuPdfParser(),
            }
        self.parsers = dict(parsers)
        self.cache_dir = Path(cache_dir) if cache_dir else self.settings.parsed_cache_dir

    # ---------- cache helpers ----------
    def _cache_path(self, paper_id: str, parser_name: str) -> Path:
        return self.cache_dir / f"{paper_id}.{parser_name}.json"

    def _current_version(self, parser_name: str) -> str | None:
        parser = self.parsers.get(parser_name)
        if isinstance(parser, PyMuPdfParser):
            return _parser_version()
        if isinstance(parser, GrobidParser):
            return parser.version()
        version = getattr(parser, "version", None)
        if callable(version):
            try:
                return version()
            except Exception:
                return None
        return version

    def _read_cache(self, paper_id: str, parser_name: str, sha256: str) -> ParsedPaper | None:
        path = self._cache_path(paper_id, parser_name)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if payload.get("sha256") != sha256:
            return None
        stored_version = payload.get("parser_version") or None
        current = self._current_version(parser_name)
        if current is not None and stored_version != current:
            return None
        try:
            return ParsedPaper.model_validate(payload["parsed"])
        except Exception:
            return None

    def _write_cache(self, paper_id: str, parser_name: str, sha256: str,
                     parsed: ParsedPaper) -> None:
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path = self._cache_path(paper_id, parser_name)
            payload = {
                "sha256": sha256,
                "parser_version": parsed.parser.version,
                "parsed": parsed.model_dump(mode="json"),
            }
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            tmp.replace(path)
        except Exception as exc:  # cache failures must not break parsing
            logger.warning("cache write failed for %s/%s: %s", paper_id, parser_name, exc)

    # ---------- quality gate ----------
    def quality_ok(self, parsed: ParsedPaper) -> bool:
        q = self.settings.parser_quality
        return bool(
            parsed.metadata.title
            and len(parsed.sections) >= q.min_sections
            and len(parsed.full_text) >= q.min_chars
        )

    def _failed(self, paper_id: str, parser_name: str, pdf_path: str, errors: list[str],
                version: str | None = None) -> ParsedPaper:
        record = PaperRecord(paper_id=paper_id, title="", provider="parsed", retrieved_at=utcnow())
        return ParsedPaper(
            paper_id=paper_id, metadata=record, pdf_path=pdf_path,
            parser=ParserInfo(name=parser_name, version=version, status="failed",
                              errors=errors or ["PARSER_FAILED"]),
        )

    # ---------- public API ----------
    def parse(self, pdf_path: str | Path, paper_id: str, prefer: str = "auto",
              force: bool = False) -> ParsedPaper:
        """Parse a PDF; never raises for parser failures."""
        t0 = time.perf_counter()
        path = Path(pdf_path)
        prefer = (prefer or "auto").lower()
        if prefer not in {"auto", "grobid", "pymupdf"}:
            return self._failed(paper_id, "router", str(path), [f"UNKNOWN_PREFER: {prefer}"])

        try:
            sha = _sha256(path)
        except OSError as exc:
            return self._failed(paper_id, "pymupdf" if prefer != "grobid" else "grobid",
                                str(path), [f"PDF_NOT_READABLE: {exc}"])

        if prefer in {"grobid", "pymupdf"}:
            return self._parse_forced(prefer, path, paper_id, sha, force)
        return self._parse_auto(path, paper_id, sha, force, t0)

    def _parse_forced(self, parser_name: str, path: Path, paper_id: str, sha: str,
                      force: bool) -> ParsedPaper:
        parser = self.parsers.get(parser_name)
        if parser is None:
            return self._failed(paper_id, parser_name, str(path),
                                [f"PARSER_NOT_CONFIGURED: {parser_name}"])
        if not force:
            cached = self._read_cache(paper_id, parser_name, sha)
            if cached is not None:
                cached.parser.status = "ok"
                cached.parser.fallback_from = None
                logger.info("parse cache hit paper_id=%s parser=%s", paper_id, parser_name)
                return cached
        t0 = time.perf_counter()
        try:
            result = parser.parse(str(path), paper_id)
        except ParserError as exc:
            return self._failed(paper_id, parser_name, str(path), [str(exc)])
        except Exception as exc:  # defensive: a parser must not take the batch down
            logger.exception("parser %s crashed on %s", parser_name, path)
            return self._failed(paper_id, parser_name, str(path), [f"PARSER_CRASH: {exc}"])
        result.parser.name = parser_name
        if result.parser.status == "failed":
            return result
        result.parser.status = "ok"
        result.parser.fallback_from = None
        self._write_cache(paper_id, parser_name, sha, result)
        logger.info("parse paper_id=%s parser=%s status=ok duration_ms=%d", paper_id, parser_name,
                    int((time.perf_counter() - t0) * 1000))
        return result

    def _parse_auto(self, path: Path, paper_id: str, sha: str, force: bool,
                    t0: float) -> ParsedPaper:
        errors: list[str] = []

        # ---- try GROBID (primary) ----
        if "grobid" in self.parsers:
            if not force:
                cached = self._read_cache(paper_id, "grobid", sha)
                if cached is not None:
                    if self.quality_ok(cached):
                        cached.parser.status = "ok"
                        logger.info("parse cache hit paper_id=%s parser=grobid", paper_id)
                        return cached
                    errors.append("quality_gate_failed")
                else:
                    cached = None
            else:
                cached = None
            if cached is None:
                try:
                    parsed = self.parsers["grobid"].parse(str(path), paper_id)
                    parsed.parser.name = "grobid"
                    self._write_cache(paper_id, "grobid", sha, parsed)
                    if self.quality_ok(parsed):
                        parsed.parser.status = "ok"
                        parsed.parser.errors = []
                        logger.info("parse paper_id=%s parser=grobid status=ok duration_ms=%d",
                                    paper_id, int((time.perf_counter() - t0) * 1000))
                        return parsed
                    errors.append("quality_gate_failed")
                except ParserError as exc:
                    errors.append(str(exc))
                except Exception as exc:  # unexpected grobid failure -> fallback
                    logger.exception("grobid parser crashed on %s", path)
                    errors.append(f"GROBID_CRASH: {exc}")

        # ---- fallback PyMuPDF ----
        parser = self.parsers.get("pymupdf")
        if parser is None:
            return self._failed(paper_id, "pymupdf", str(path),
                                errors + ["PARSER_NOT_CONFIGURED: pymupdf"])
        if not force:
            cached = self._read_cache(paper_id, "pymupdf", sha)
            if cached is not None and cached.parser.status != "failed":
                cached.parser.status = "fallback"
                cached.parser.fallback_from = "grobid"
                cached.parser.errors = errors + cached.parser.errors
                logger.info("parse cache hit paper_id=%s parser=pymupdf (fallback)", paper_id)
                return cached
        try:
            result = parser.parse(str(path), paper_id)
        except Exception as exc:  # defensive
            logger.exception("pymupdf parser crashed on %s", path)
            return self._failed(paper_id, "pymupdf", str(path), errors + [f"PARSER_CRASH: {exc}"]
                                if not errors else [f"PARSER_CRASH: {exc}"])
        result.parser.name = "pymupdf"
        if result.parser.status == "failed":
            result.parser.errors = errors + result.parser.errors
            return result
        result.parser.status = "fallback"
        result.parser.fallback_from = "grobid"
        result.parser.errors = errors + result.parser.errors
        self._write_cache(paper_id, "pymupdf", sha, result)
        logger.info("parse paper_id=%s parser=pymupdf status=fallback duration_ms=%d", paper_id,
                    int((time.perf_counter() - t0) * 1000))
        return result
