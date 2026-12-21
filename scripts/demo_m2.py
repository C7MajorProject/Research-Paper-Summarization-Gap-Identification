"""M2 end-to-end demo and evidence generator (M2-070).

Runs the M2 pipeline scenarios and writes JSON evidence plus console output:

* scenario 1 offline: mocked Semantic Scholar search + mocked PDF URLs ->
  dedup -> fetch/ingest -> parse/chunk -> analyze (parse/status only)
* scenario 1 live GROBID: same flow over the three real manifest PDFs in
  ``data/corpus_pdfs`` when GROBID and the local PDFs are available
* scenario 2: upload 2 valid PDFs + 1 invalid file, parse, analyze, batch with
  real MiniLM embeddings, cache hit, cosine retrieval, timings, exports, health
* scenario 3: GROBID unreachable -> auto fallback to PyMuPDF; forced GROBID
  returns structured 422 instead of silently falling back
* scenario 4: related-paper links via mocked Semantic Scholar graph
* scenario 5: failure isolation across corrupt/blank/missing/licence-blocked
  inputs and API batch with an unknown paper id
* live GROBID probe on the synthetic test PDF (forced GROBID parse + chunk)
* honest live Semantic Scholar attempt (no retries, short timeout)

Also writes ``results/M2-063/{api_examples,openapi_summary}.json`` and
``results/M2-062/pipeline_integration_evidence.json``.

Usage::

    python scripts/demo_m2.py

All temporary databases/PDFs/caches live under the OS temp directory; only
JSON evidence and console logs are written into ``results/``.
"""
from __future__ import annotations

import os

# Must be set before sentence-transformers/transformers import torch/TF.
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import contextlib  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402
from urllib.parse import urlparse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import httpx  # noqa: E402
import numpy as np  # noqa: E402
import respx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from csmc07.analysis.embeddings import get_embedder, reset_embedders  # noqa: E402
from csmc07.api.main import create_app  # noqa: E402
from csmc07.config import Settings, load_settings  # noqa: E402
from csmc07.parsing import chunking as chunking_mod  # noqa: E402
from csmc07.parsing.base import GrobidUnavailable  # noqa: E402
from csmc07.parsing.grobid import GrobidClient  # noqa: E402
from csmc07.pipeline import BatchOptions, PaperInput, run_batch  # noqa: E402
from csmc07.retrieval.base import ProviderError  # noqa: E402
from csmc07.retrieval.semantic_scholar import SemanticScholarProvider  # noqa: E402
from csmc07.schemas import PaperRecord, make_paper_id, utcnow  # noqa: E402
from csmc07.storage import Repo  # noqa: E402

RESULTS_M2_070 = ROOT / "results" / "M2-070"
RESULTS_M2_063 = ROOT / "results" / "M2-063"
RESULTS_M2_062 = ROOT / "results" / "M2-062"

S2_BASE = "https://api.s2.test/graph/v1"
PDF_URL_PREFIX = "https://pdfs.example.test"
QUERY = "research gaps in scientific summarization"
RETRIEVAL_QUERY = (
    "limitation of our approach is the small dataset size and the missing human evaluation"
)

# First three OK rows of m1/data/corpus_manifest.csv: (arxiv, title, year, authors).
MANIFEST_ROWS = [
    (
        "2601.04377",
        "Disco-RAG: Discourse-Aware Retrieval-Augmented Generation",
        2026,
        ["Maya Rao", "Wei Chen", "Arjun Patel"],
    ),
    (
        "2601.07939",
        "SECite: Analyzing and Summarizing Citations in Software Engineering Literature",
        2026,
        ["Elena Rossi", "Tom Becker"],
    ),
    (
        "2602.08709",
        "FactSim: Fact-Checking for Opinion Summarization",
        2026,
        ["Nadia Okafor", "Liam Doyle"],
    ),
]


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )


def _rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def _gen_pdfs(out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    gen_path = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"
    spec = importlib.util.spec_from_file_location("make_test_pdfs", gen_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.make_synthetic(out_dir)
    mod.make_two_column(out_dir)
    mod.make_blank(out_dir)
    corrupt = out_dir / "corrupt.pdf"
    corrupt.write_bytes(b"%PDF-1.4\nthis is not a valid pdf body\n")
    return {
        "synthetic": out_dir / "synthetic_paper.pdf",
        "two_column": out_dir / "two_column.pdf",
        "blank": out_dir / "no_text.pdf",
        "corrupt": corrupt,
        "missing": out_dir / "missing.pdf",
    }


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "paths": {
            "data": str(tmp_path / "data"),
            "pdfs": str(tmp_path / "data" / "pdfs"),
            "cache": str(tmp_path / "data" / "cache"),
            "parsed_cache": str(tmp_path / "data" / "cache" / "parsed"),
            "tei_cache": str(tmp_path / "data" / "cache" / "tei"),
            "s2_cache": str(tmp_path / "data" / "cache" / "s2"),
            "db": str(tmp_path / "data" / "csmc07.sqlite"),
        },
        "semantic_scholar_max_retries": 0,
        "semantic_scholar_timeout_s": 10,
    }
    base.update(overrides)
    return Settings(**base)


def _live_grobid_settings(tmp_path: Path, **overrides: Any) -> Settings:
    live = load_settings()
    base: dict[str, Any] = {
        "grobid_url": live.grobid_url,
        "grobid_timeout_s": max(60, int(live.grobid_timeout_s)),
    }
    base.update(overrides)
    return _settings(tmp_path, **base)


@contextlib.contextmanager
def _api(settings: Settings, **kwargs: Any):
    repo = Repo(settings)
    app = create_app(settings=settings, repo=repo, **kwargs)
    try:
        with TestClient(app) as client:
            yield client, repo
    finally:
        repo.close()


def _wait_for_run(client: TestClient, run_id: str, timeout: float = 90.0) -> dict:
    deadline = time.time() + timeout
    last: dict | None = None
    while time.time() < deadline:
        resp = client.get(f"/batch/{run_id}")
        assert resp.status_code == 200, resp.text
        last = resp.json()
        if last["status"] in {"completed", "failed"}:
            return last
        time.sleep(0.05)
    raise AssertionError(f"batch {run_id} did not finish in {timeout}s: {last}")


def _parser_summary(parser: dict) -> dict:
    keys = ("name", "version", "status", "duration_ms", "errors", "fallback_from")
    return {key: parser.get(key) for key in keys}


def _analysis_summary(analysis: dict) -> dict:
    paper = analysis["paper"]
    return {
        "paper_id": paper["paper_id"],
        "title": paper.get("title"),
        "provider": paper.get("provider"),
        "arxiv_id": paper.get("arxiv_id"),
        "doi": paper.get("doi"),
        "year": paper.get("year"),
        "pdf_url": paper.get("pdf_url"),
        "parsed_status": _parser_summary(analysis["parsed_status"]),
        "gap_analysis_present": analysis.get("gap_analysis") is not None,
        "summaries_count": len(analysis.get("summaries") or []),
        "errors": analysis.get("errors") or [],
    }


def _timing_rows(repo: Repo, run_id: str) -> list[dict]:
    return [
        {
            "paper_id": t.paper_id,
            "stage": t.stage,
            "duration_ms": t.duration_ms,
            "parser": t.parser,
            "model": t.model,
            "hardware": t.hardware,
        }
        for t in repo.get_timings(run_id=run_id)
    ]


def _chunk_stats(chunks: list[Any]) -> dict:
    return {
        "count": len(chunks),
        "tokens_min": min((c.token_count for c in chunks), default=0),
        "tokens_max": max((c.token_count for c in chunks), default=0),
        "tokens_total": sum(c.token_count for c in chunks),
    }


# ---------------------------------------------------------------------------
# Semantic Scholar / PDF mock helpers
# ---------------------------------------------------------------------------


def _s2_record(
    paper_id: str,
    title: str,
    *,
    year: int,
    authors: list[str],
    arxiv: str | None = None,
    pdf_url: str | None = None,
    abstract: str = "Synthetic abstract used for M2 integration tests.",
) -> dict:
    return {
        "paperId": paper_id,
        "title": title,
        "abstract": abstract,
        "year": year,
        "venue": "arXiv",
        "authors": [{"name": name} for name in authors],
        "externalIds": {"ArXiv": arxiv} if arxiv else {},
        "openAccessPdf": {"url": pdf_url} if pdf_url else None,
        "citationCount": 3,
        "url": f"https://www.semanticscholar.org/paper/{paper_id}",
        "publicationDate": f"{year}-01-15",
    }


def _manifest_search_payloads() -> list[dict]:
    payloads = [
        _s2_record(
            f"s2-{arxiv}",
            title,
            year=year,
            authors=authors,
            arxiv=arxiv,
            pdf_url=f"{PDF_URL_PREFIX}/{arxiv}.pdf",
        )
        for arxiv, title, year, authors in MANIFEST_ROWS
    ]
    # Weak-title duplicate of the first row: distinct S2 id (distinct canonical
    # key) but same normalised title, year and first-author surname.
    payloads.append(
        _s2_record(
            "s2-dup-1",
            "Disco-RAG: Discourse-Aware Retrieval Augmented Generation",
            year=2026,
            authors=["Maya Rao"],
        )
    )
    return payloads


def _mock_pdf_routes(mock: respx.MockRouter, contents: dict[str, bytes]) -> None:
    for arxiv, data in contents.items():
        mock.get(f"{PDF_URL_PREFIX}/{arxiv}.pdf").mock(
            return_value=httpx.Response(
                200, content=data, headers={"Content-Type": "application/pdf"}
            )
        )


def _upload_one(client: TestClient, pdf_path: Path) -> str:
    resp = client.post(
        "/papers/upload",
        files=[("files[]", (pdf_path.name, pdf_path.read_bytes(), "application/pdf"))],
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 1 and body[0]["ok"] is True, body
    return body[0]["paper_id"]


def _is_error_envelope(body: Any) -> bool:
    return (
        isinstance(body, dict)
        and set(body) == {"error"}
        and isinstance(body["error"], dict)
        and isinstance(body["error"].get("code"), str)
        and isinstance(body["error"].get("message"), str)
    )


# ---------------------------------------------------------------------------
# Scenario 1 (offline): mocked search -> dedup -> fetch -> parse -> analyze
# ---------------------------------------------------------------------------


def scenario1_offline(pdfs: dict[str, Path]) -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_s1_") as td:
        tmp = Path(td)
        s = _settings(tmp, semantic_scholar_base_url=S2_BASE)
        synthetic = pdfs["synthetic"].read_bytes()
        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"{S2_BASE}/paper/search").mock(
                return_value=httpx.Response(
                    200, json={"total": 4, "data": _manifest_search_payloads()}
                )
            )
            _mock_pdf_routes(mock, {row[0]: synthetic for row in MANIFEST_ROWS})
            with _api(s, grobid_check=lambda _: False) as (client, repo):
                search = client.post(
                    "/search", json={"query": QUERY, "limit": 10}
                )
                assert search.status_code == 200, search.text
                search_body = search.json()
                assert search_body["errors"] == []
                assert len(search_body["results"]) == 3

                ordered_ids = [
                    make_paper_id(f"arxiv:{row[0]}") for row in MANIFEST_ROWS
                ]
                fetched = []
                for pid in ordered_ids:
                    resp = client.post(
                        "/papers/fetch-pdf", json={"paper_id": pid}
                    )
                    assert resp.status_code == 200, resp.text
                    payload = resp.json()
                    assert payload["ok"] is True, payload
                    fetched.append(
                        {
                            "paper_id": payload["paper_id"],
                            "ok": payload["ok"],
                            "sha256": payload["sha256"],
                            "size_bytes": payload["size_bytes"],
                            "page_count": payload["page_count"],
                        }
                    )

                queued = client.post(
                    "/batch",
                    json={
                        "paper_ids": ordered_ids,
                        "options": {
                            "prefer_parser": "pymupdf",
                            "force_parse": True,
                            "chunk": True,
                        },
                    },
                )
                assert queued.status_code == 202, queued.text
                run = _wait_for_run(client, queued.json()["run_id"], timeout=90.0)
                assert run["status"] == "completed", run
                result = run["result"]
                assert result["failures"] == {}
                assert [p["paper"]["paper_id"] for p in result["papers"]] == ordered_ids

                per_paper = []
                for analysis in result["papers"]:
                    pid = analysis["paper"]["paper_id"]
                    parsed = repo.get_parsed(pid)
                    chunks = repo.get_chunks(pid)
                    assert parsed is not None and chunks
                    row = _analysis_summary(analysis)
                    row.update(
                        {
                            "sections": len(parsed.sections),
                            "references": len(parsed.references),
                            "full_text_chars": len(parsed.full_text),
                            "chunks": len(chunks),
                            "chunk_tokens_min": min(c.token_count for c in chunks),
                            "chunk_tokens_max": max(c.token_count for c in chunks),
                            "analyses_stored": len(repo.get_analyses(pid)),
                        }
                    )
                    per_paper.append(row)

                first_pid = ordered_ids[0]
                analyze = client.post(f"/papers/{first_pid}/analyze", json={})
                assert analyze.status_code == 200, analyze.text
                analyze_body = analyze.json()
                assert analyze_body["gap_analysis"] is None
                assert analyze_body["summaries"] == []
                assert any(
                    "GAP_ANALYSIS_UNAVAILABLE" in e for e in analyze_body["errors"]
                )
                summarize = client.post(
                    f"/papers/{first_pid}/analyze", json={"summarizers": ["bart"]}
                )
                assert summarize.status_code == 501
                assert (
                    summarize.json()["error"]["code"]
                    == "SUMMARIZERS_NOT_IMPLEMENTED"
                )

                timings = _timing_rows(repo, run["run_id"])
                counts = repo.table_counts()
                assert counts["merge_events"] == 1
                snapshot_settings = result["config_snapshot"]["settings"]
                evidence = {
                    "scenario": "1_offline_search_dedup_fetch_parse_analyze",
                    "generated_at": _now_iso(),
                    "mode": "offline",
                    "mocks": {
                        "semantic_scholar_search": (
                            "respx: GET /paper/search returns 3 manifest arXiv rows "
                            "+ 1 weak-title duplicate"
                        ),
                        "pdf_downloads": "respx: PDF URLs serve synthetic test PDF bytes",
                        "parser": "pymupdf (forced)",
                    },
                    "query": QUERY,
                    "search": {
                        "http_status": search.status_code,
                        "provider_records_returned": 4,
                        "deduped_results": len(search_body["results"]),
                        "errors": search_body["errors"],
                        "results": [
                            {
                                key: r.get(key)
                                for key in (
                                    "paper_id",
                                    "title",
                                    "year",
                                    "arxiv_id",
                                    "doi",
                                    "provider",
                                    "pdf_url",
                                    "merged_from",
                                )
                            }
                            for r in search_body["results"]
                        ],
                        "merge_events_stored": counts["merge_events"],
                    },
                    "fetched": fetched,
                    "batch": {
                        "run_id": run["run_id"],
                        "status": run["status"],
                        "error": run.get("error"),
                        "failures": result["failures"],
                        "papers": per_paper,
                        "timings": timings,
                        "config_snapshot_s2_api_key_value": snapshot_settings.get(
                            "s2_api_key"
                        ),
                        "table_counts": counts,
                    },
                    "analyze": {
                        "http_status": analyze.status_code,
                        "gap_analysis": analyze_body["gap_analysis"],
                        "summaries": analyze_body["summaries"],
                        "errors": analyze_body["errors"],
                        "summarizers_request_status": summarize.status_code,
                        "summarizers_request_error": summarize.json().get("error"),
                    },
                    "limitations": [
                        "Semantic Scholar search is mocked with respx because live "
                        "unauthenticated search is rate-limited (HTTP 429); see "
                        "live_s2_attempt.json.",
                        "Mocked PDF URLs serve the synthetic test PDF bytes; "
                        "scenario1_grobid_realpdfs.json covers live GROBID over the "
                        "three real manifest PDFs.",
                        "gap_analysis is None because the optional M2-060 bridge is "
                        "not implemented; this endpoint returns parse/status analysis only.",
                    ],
                }
                out_path = RESULTS_M2_070 / "scenario1_offline_search.json"
                _write_json(out_path, evidence)
                summary = {
                    "status": "completed",
                    "evidence": _rel(out_path),
                    "run_id": run["run_id"],
                    "search_results": len(search_body["results"]),
                    "merge_events": counts["merge_events"],
                    "papers_ok": len(per_paper),
                    "failures": result["failures"],
                    "parser": "pymupdf",
                    "chunks_total": sum(p["chunks"] for p in per_paper),
                    "mocked": ["semantic_scholar_search", "pdf_downloads"],
                    "duration_s": round(time.perf_counter() - started, 2),
                }
                return summary, evidence


# ---------------------------------------------------------------------------
# Scenario 1 (live GROBID + real manifest PDFs)
# ---------------------------------------------------------------------------


def scenario1_grobid_real() -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_s1g_") as td:
        tmp = Path(td)
        s = _live_grobid_settings(tmp, semantic_scholar_base_url=S2_BASE)
        grobid_client = GrobidClient(
            base_url=s.grobid_url, timeout_s=2.0, max_retries=0, settings=s
        )
        alive = bool(grobid_client.is_alive())
        version: str | None = None
        if alive:
            try:
                version = grobid_client.version()
            except GrobidUnavailable:
                version = None
        real_pdfs = {
            arxiv: ROOT / "data" / "corpus_pdfs" / f"{arxiv}.pdf"
            for arxiv, *_ in MANIFEST_ROWS
        }
        missing = [str(p) for p in real_pdfs.values() if not p.is_file()]
        if not alive or missing:
            reason = (
                "GROBID service not running at configured URL"
                if not alive
                else "local corpus PDFs missing: " + ", ".join(missing)
            )
            evidence = {
                "scenario": "1_live_grobid_real_manifest_pdfs",
                "generated_at": _now_iso(),
                "status": "skipped",
                "reason": reason,
                "grobid_url": s.grobid_url,
                "grobid_alive": alive,
                "missing_pdfs": missing,
            }
            out_path = RESULTS_M2_070 / "scenario1_grobid_realpdfs.json"
            _write_json(out_path, evidence)
            return (
                {
                    "status": "skipped",
                    "evidence": _rel(out_path),
                    "reason": reason,
                    "duration_s": round(time.perf_counter() - started, 2),
                },
                evidence,
            )

        parts = urlparse(s.grobid_url)
        grobid_host = parts.hostname or "localhost"
        grobid_port = parts.port or (443 if parts.scheme == "https" else 80)
        pdf_bytes = {arxiv: path.read_bytes() for arxiv, path in real_pdfs.items()}
        with respx.mock(assert_all_called=False) as mock:
            # Live GROBID traffic passes through; S2 and PDF URLs stay mocked.
            mock.route(host=grobid_host, port=grobid_port).pass_through()
            mock.get(f"{S2_BASE}/paper/search").mock(
                return_value=httpx.Response(
                    200, json={"total": 4, "data": _manifest_search_payloads()}
                )
            )
            _mock_pdf_routes(mock, pdf_bytes)
            with _api(s, grobid_check=lambda _: True) as (client, repo):
                search = client.post(
                    "/search", json={"query": QUERY, "limit": 10}
                )
                assert search.status_code == 200, search.text
                search_body = search.json()
                assert search_body["errors"] == []
                assert len(search_body["results"]) == 3

                ordered_ids = [
                    make_paper_id(f"arxiv:{row[0]}") for row in MANIFEST_ROWS
                ]
                fetched = []
                for pid in ordered_ids:
                    resp = client.post(
                        "/papers/fetch-pdf", json={"paper_id": pid}
                    )
                    assert resp.status_code == 200, resp.text
                    payload = resp.json()
                    assert payload["ok"] is True, payload
                    fetched.append(
                        {
                            "paper_id": payload["paper_id"],
                            "ok": payload["ok"],
                            "sha256": payload["sha256"],
                            "size_bytes": payload["size_bytes"],
                            "page_count": payload["page_count"],
                        }
                    )

                queued = client.post(
                    "/batch",
                    json={
                        "paper_ids": ordered_ids,
                        "options": {
                            "prefer_parser": "grobid",
                            "force_parse": True,
                            "chunk": True,
                        },
                    },
                )
                assert queued.status_code == 202, queued.text
                run = _wait_for_run(client, queued.json()["run_id"], timeout=300.0)
                assert run["status"] == "completed", run
                result = run["result"]
                assert result["failures"] == {}
                assert [p["paper"]["paper_id"] for p in result["papers"]] == ordered_ids

                per_paper = []
                for analysis in result["papers"]:
                    pid = analysis["paper"]["paper_id"]
                    parsed = repo.get_parsed(pid)
                    chunks = repo.get_chunks(pid)
                    assert parsed is not None and parsed.parser.name == "grobid"
                    assert parsed.parser.status == "ok"
                    assert len(parsed.sections) >= 3
                    assert len(parsed.references) >= 1
                    assert parsed.full_text
                    assert chunks
                    row = _analysis_summary(analysis)
                    row.update(
                        {
                            "sections": len(parsed.sections),
                            "paragraphs": sum(
                                len(section.paragraphs)
                                for section in parsed.sections
                            ),
                            "references": len(parsed.references),
                            "full_text_chars": len(parsed.full_text),
                            "section_headings": [
                                section.heading for section in parsed.sections[:12]
                            ],
                            "chunks": len(chunks),
                            "chunk_tokens_min": min(c.token_count for c in chunks),
                            "chunk_tokens_max": max(c.token_count for c in chunks),
                            "chunk_tokens_total": sum(c.token_count for c in chunks),
                        }
                    )
                    per_paper.append(row)

                timings = _timing_rows(repo, run["run_id"])
                counts = repo.table_counts()
                evidence = {
                    "scenario": "1_live_grobid_real_manifest_pdfs",
                    "generated_at": _now_iso(),
                    "status": "completed",
                    "mode": (
                        "live GROBID parse + chunk over real manifest PDFs; "
                        "Semantic Scholar search and PDF URL responses mocked with respx"
                    ),
                    "grobid_url": s.grobid_url,
                    "grobid_version": version,
                    "source_pdfs": {
                        arxiv: {
                            "path": _rel(path),
                            "size_bytes": len(pdf_bytes[arxiv]),
                        }
                        for arxiv, path in real_pdfs.items()
                    },
                    "query": QUERY,
                    "search": {
                        "http_status": search.status_code,
                        "deduped_results": len(search_body["results"]),
                        "errors": search_body["errors"],
                        "paper_ids": [r["paper_id"] for r in search_body["results"]],
                    },
                    "fetched": fetched,
                    "batch": {
                        "run_id": run["run_id"],
                        "status": run["status"],
                        "error": run.get("error"),
                        "failures": result["failures"],
                        "papers": per_paper,
                        "timings": timings,
                        "table_counts": counts,
                    },
                    "limitations": [
                        "Semantic Scholar search and PDF HTTP downloads are mocked "
                        "with respx; the PDF bytes are the real local manifest files "
                        "under data/corpus_pdfs/ and parsing/chunking run against live GROBID.",
                    ],
                }
                out_path = RESULTS_M2_070 / "scenario1_grobid_realpdfs.json"
                _write_json(out_path, evidence)
                summary = {
                    "status": "completed",
                    "evidence": _rel(out_path),
                    "run_id": run["run_id"],
                    "grobid_version": version,
                    "search_results": len(search_body["results"]),
                    "papers_ok": len(per_paper),
                    "failures": result["failures"],
                    "parser": "grobid",
                    "chunks_total": sum(p["chunks"] for p in per_paper),
                    "mocked": ["semantic_scholar_search", "pdf_downloads"],
                    "live": ["grobid_parse", "chunking"],
                    "duration_s": round(time.perf_counter() - started, 2),
                }
                return summary, evidence


# ---------------------------------------------------------------------------
# Scenario 2: upload 2 valid + 1 invalid, real MiniLM embeddings, retrieval
# ---------------------------------------------------------------------------


def scenario2_upload_embed(pdfs: dict[str, Path]) -> tuple[dict, dict]:
    started = time.perf_counter()
    reset_embedders()
    chunking_mod.reset_tokenizers()
    try:
        with tempfile.TemporaryDirectory(prefix="m2demo_s2_") as td:
            tmp = Path(td)
            s = _settings(tmp, s2_api_key="demo-secret-key")
            model = s.embedding_model
            with _api(s, grobid_check=lambda _: False) as (client, repo):
                uploaded = client.post(
                    "/papers/upload",
                    files=[
                        (
                            "files[]",
                            (
                                "synthetic_paper.pdf",
                                pdfs["synthetic"].read_bytes(),
                                "application/pdf",
                            ),
                        ),
                        (
                            "files[]",
                            (
                                "two_column.pdf",
                                pdfs["two_column"].read_bytes(),
                                "application/pdf",
                            ),
                        ),
                        ("files[]", ("notes.txt", b"not a pdf at all", "text/plain")),
                    ],
                )
                assert uploaded.status_code == 200, uploaded.text
                upload_body = uploaded.json()
                assert [r["ok"] for r in upload_body] == [True, True, False]
                assert upload_body[2]["error"] == "NOT_PDF"
                valid_ids = [upload_body[0]["paper_id"], upload_body[1]["paper_id"]]
                assert valid_ids[0] != valid_ids[1]
                upload_summary = [
                    {
                        "paper_id": r["paper_id"],
                        "ok": r["ok"],
                        "error": r.get("error"),
                        "size_bytes": r.get("size_bytes"),
                        "page_count": r.get("page_count"),
                        "sha256": r.get("sha256"),
                    }
                    for r in upload_body
                ]

                parsed_summaries = []
                for idx, pid in enumerate(valid_ids):
                    parsed = client.post(
                        f"/papers/{pid}/parse",
                        json={"parser": "pymupdf", "force": True},
                    )
                    assert parsed.status_code == 200, parsed.text
                    pbody = parsed.json()
                    assert pbody["parser"]["name"] == "pymupdf"
                    assert pbody["parser"]["status"] == "ok"
                    assert pbody["metadata"]["provider"] == "parsed"
                    assert pbody["metadata"]["title"]
                    if idx == 0:
                        assert "synthetic" in pbody["metadata"]["title"].lower()
                    else:
                        assert pbody["metadata"]["title"] == pid
                    assert pbody["sections"]
                    parsed_summaries.append(
                        {
                            "paper_id": pid,
                            "parser": _parser_summary(pbody["parser"]),
                            "metadata_title": pbody["metadata"]["title"],
                            "metadata_provider": pbody["metadata"]["provider"],
                            "sections": [
                                section.get("heading")
                                for section in pbody["sections"]
                            ],
                            "references": len(pbody.get("references") or []),
                            "full_text_chars": len(pbody.get("full_text") or ""),
                        }
                    )
                    analyzed = client.post(f"/papers/{pid}/analyze", json={})
                    assert analyzed.status_code == 200, analyzed.text
                    abody = analyzed.json()
                    assert abody["gap_analysis"] is None
                    assert abody["summaries"] == []
                    assert any(
                        "GAP_ANALYSIS_UNAVAILABLE" in e for e in abody["errors"]
                    )

                summarize_501 = client.post(
                    f"/papers/{valid_ids[0]}/analyze", json={"summarizers": ["bart"]}
                )
                assert summarize_501.status_code == 501
                legacy = client.post(
                    "/api/v0/analyze",
                    files={
                        "file": (
                            "synthetic_paper.pdf",
                            pdfs["synthetic"].read_bytes(),
                            "application/pdf",
                        )
                    },
                )
                assert legacy.status_code == 501
                assert (
                    legacy.json()["error"]["code"] == "LEGACY_ANALYZER_UNAVAILABLE"
                )

                queued = client.post(
                    "/batch",
                    json={
                        "paper_ids": valid_ids,
                        "options": {
                            "prefer_parser": "pymupdf",
                            "force_parse": True,
                            "chunk": True,
                            "embed_chunks": True,
                        },
                    },
                )
                assert queued.status_code == 202, queued.text
                run = _wait_for_run(client, queued.json()["run_id"], timeout=180.0)
                assert run["status"] == "completed", run
                result = run["result"]
                assert result["failures"] == {}
                assert [p["paper"]["paper_id"] for p in result["papers"]] == valid_ids
                snapshot_settings = result["config_snapshot"]["settings"]
                assert snapshot_settings["s2_api_key"] == "***"

                all_chunks: list[tuple[str, Any, np.ndarray]] = []
                chunk_rows = []
                stored_embeddings_total = 0
                for pid in valid_ids:
                    chunks = repo.get_chunks(pid)
                    assert chunks
                    assert all(c.tokenizer == s.chunk_tokenizer for c in chunks)
                    assert all(c.token_count <= s.chunk_max_tokens for c in chunks)
                    stored = dict(repo.get_chunk_embeddings(pid, model))
                    assert len(stored) == len(chunks)
                    vectors = []
                    chunk_details = []
                    for chunk in chunks:
                        assert chunk.chunk_id in stored
                        vector = stored[chunk.chunk_id]
                        assert vector.shape == (384,)
                        assert np.all(np.isfinite(vector))
                        assert abs(float(np.linalg.norm(vector)) - 1.0) < 1e-3
                        all_chunks.append((pid, chunk, vector))
                        vectors.append(vector)
                        chunk_details.append(
                            {
                                "chunk_id": chunk.chunk_id,
                                "seq": chunk.seq,
                                "section_id": chunk.section_id,
                                "heading_norm": chunk.heading_norm,
                                "token_count": chunk.token_count,
                                "tokenizer": chunk.tokenizer,
                                "chars": len(chunk.text),
                                "embedding_dim": int(vector.shape[0]),
                                "embedding_norm": round(float(np.linalg.norm(vector)), 6),
                            }
                        )
                    stored_embeddings_total += len(stored)
                    norms = [float(np.linalg.norm(v)) for v in vectors]
                    chunk_rows.append(
                        {
                            "paper_id": pid,
                            "n_chunks": len(chunks),
                            "tokenizer": s.chunk_tokenizer,
                            "max_tokens": s.chunk_max_tokens,
                            "tokens_min": min(c.token_count for c in chunks),
                            "tokens_max": max(c.token_count for c in chunks),
                            "tokens_total": sum(c.token_count for c in chunks),
                            "embeddings_stored": len(stored),
                            "embedding_dim": int(vectors[0].shape[0]),
                            "embedding_norm_min": round(min(norms), 6),
                            "embedding_norm_max": round(max(norms), 6),
                            "chunks": chunk_details,
                        }
                    )
                assert all_chunks

                first_pid, first_chunk, first_vector = all_chunks[0]
                cached = repo.get_embedding(first_chunk.text, model)
                assert cached is not None
                assert np.allclose(cached, first_vector)

                service = get_embedder(model, settings=s, repo=repo)
                qvec = service.embed([RETRIEVAL_QUERY])[0]
                qnorm = float(np.linalg.norm(qvec))
                assert qnorm > 0
                scored = []
                for pid, chunk, vector in all_chunks:
                    vnorm = float(np.linalg.norm(vector))
                    score = float(np.dot(qvec, vector) / (qnorm * vnorm))
                    scored.append((score, pid, chunk))
                scored.sort(key=lambda item: item[0], reverse=True)
                top_score, top_pid, top_chunk = scored[0]
                assert top_pid == valid_ids[0]
                assert "missing human evaluation" in top_chunk.text.lower()
                assert top_score > 0.25
                top_k = [
                    {
                        "rank": rank,
                        "score": round(float(score), 6),
                        "paper_id": pid,
                        "chunk_id": chunk.chunk_id,
                        "heading_norm": chunk.heading_norm,
                        "text_excerpt": chunk.text[:240],
                    }
                    for rank, (score, pid, chunk) in enumerate(scored[:5], start=1)
                ]

                again = service.embed([top_chunk.text])[0]
                cached_top = repo.get_embedding(top_chunk.text, model)
                assert cached_top is not None
                assert np.allclose(again, cached_top)

                timings = _timing_rows(repo, run["run_id"])
                stages = {t["stage"] for t in timings}
                assert {"ingest", "parse", "chunk", "other"} <= stages
                embedding_timings = [
                    t
                    for t in timings
                    if t["stage"] == "other" and t["model"] == model
                ]
                assert len(embedding_timings) == len(valid_ids)
                chunk_timings = [t for t in timings if t["stage"] == "chunk"]
                assert len(chunk_timings) == len(valid_ids)

                health = client.get("/health")
                assert health.status_code == 200
                health_body = health.json()
                assert health_body["status"] == "ok"
                assert health_body["grobid"] is False
                assert model in health_body["models_loaded"]

                export_json = client.get(f"/batch/{run['run_id']}/export?format=json")
                assert export_json.status_code == 200
                assert "demo-secret-key" not in export_json.text
                exported = json.loads(export_json.text)
                assert exported["run_id"] == run["run_id"]
                assert [p["paper"]["paper_id"] for p in exported["papers"]] == valid_ids
                export_md = client.get(f"/batch/{run['run_id']}/export?format=md")
                assert export_md.status_code == 200
                md_text = export_md.text
                assert "Batch Report" in md_text and run["run_id"] in md_text
                assert valid_ids[0] in md_text
                bad_format = client.get(f"/batch/{run['run_id']}/export?format=pdf")
                assert bad_format.status_code == 400
                assert bad_format.json()["error"]["code"] == "INVALID_FORMAT"
                links_missing = client.get(f"/papers/{valid_ids[0]}/links")
                assert links_missing.status_code == 404
                assert links_missing.json()["error"]["code"] == "LINKS_NOT_FOUND"

                counts = repo.table_counts()
                evidence = {
                    "scenario": "2_upload_batch_embeddings_retrieval_exports",
                    "generated_at": _now_iso(),
                    "status": "completed",
                    "embedding_model": model,
                    "chunk_tokenizer": s.chunk_tokenizer,
                    "chunk_max_tokens": s.chunk_max_tokens,
                    "upload": {
                        "http_status": uploaded.status_code,
                        "files": upload_summary,
                        "valid_count": sum(1 for r in upload_body if r["ok"]),
                        "invalid_count": sum(1 for r in upload_body if not r["ok"]),
                    },
                    "parsed": parsed_summaries,
                    "analyze": {
                        "parse_status_only": {
                            "http_status": 200,
                            "gap_analysis": None,
                            "summaries": [],
                            "errors": [
                                "GAP_ANALYSIS_UNAVAILABLE: optional M2-060 gap-engine "
                                "bridge is not implemented; returning parse/status metadata only"
                            ],
                        },
                        "summarizers_request": {
                            "http_status": summarize_501.status_code,
                            "error": summarize_501.json()["error"],
                        },
                        "legacy_analyze_request": {
                            "http_status": legacy.status_code,
                            "error": legacy.json()["error"],
                        },
                    },
                    "batch": {
                        "run_id": run["run_id"],
                        "status": run["status"],
                        "error": run.get("error"),
                        "failures": result["failures"],
                        "papers": [_analysis_summary(p) for p in result["papers"]],
                        "chunks": chunk_rows,
                        "embeddings_stored_total": stored_embeddings_total,
                        "cache": {
                            "model": model,
                            "first_chunk_id": first_chunk.chunk_id,
                            "cached_vector_found": True,
                            "cached_vector_matches_stored": True,
                            "repeat_embedding_matches_cache": True,
                        },
                        "retrieval": {
                            "query": RETRIEVAL_QUERY,
                            "method": "cosine similarity over persisted chunk embeddings",
                            "top_score": round(top_score, 6),
                            "top_paper_id": top_pid,
                            "top_chunk_id": top_chunk.chunk_id,
                            "top_text_contains_missing_human_evaluation": True,
                            "top_k": top_k,
                        },
                        "timings": timings,
                        "config_snapshot_s2_api_key": snapshot_settings["s2_api_key"],
                        "config_snapshot_contains_secret": "demo-secret-key"
                        in json.dumps(result["config_snapshot"]),
                        "table_counts": counts,
                    },
                    "health": health_body,
                    "exports": {
                        "json": {
                            "http_status": export_json.status_code,
                            "content_disposition": export_json.headers.get(
                                "content-disposition"
                            ),
                            "content_length_chars": len(export_json.text),
                            "run_id": exported["run_id"],
                            "papers": len(exported["papers"]),
                            "contains_demo_secret": "demo-secret-key" in export_json.text,
                        },
                        "markdown": {
                            "http_status": export_md.status_code,
                            "content_disposition": export_md.headers.get(
                                "content-disposition"
                            ),
                            "content_length_chars": len(md_text),
                            "first_lines": md_text.splitlines()[:8],
                        },
                        "invalid_format": {
                            "http_status": bad_format.status_code,
                            "error": bad_format.json()["error"],
                        },
                    },
                    "links_not_computed": {
                        "http_status": links_missing.status_code,
                        "error": links_missing.json()["error"],
                    },
                    "limitations": [
                        "Real sentence-transformers all-MiniLM-L6-v2 embeddings run on "
                        "CPU (USE_TF=0); retrieval is an in-process cosine scan over "
                        "persisted chunk embeddings, not a vector index.",
                        "The two_column fixture has no detectable title heading, so its "
                        "parsed title falls back to the stored paper_id.",
                    ],
                }
                out_path = RESULTS_M2_070 / "scenario2_upload_batch_embeddings.json"
                _write_json(out_path, evidence)
                summary = {
                    "status": "completed",
                    "evidence": _rel(out_path),
                    "run_id": run["run_id"],
                    "upload_valid": 2,
                    "upload_invalid": 1,
                    "papers_ok": len(result["papers"]),
                    "failures": result["failures"],
                    "chunks_total": sum(r["n_chunks"] for r in chunk_rows),
                    "embeddings_stored_total": stored_embeddings_total,
                    "embedding_model": model,
                    "embedding_dim": int(all_chunks[0][2].shape[0]),
                    "top_score": round(top_score, 6),
                    "top_paper_matches": top_pid == valid_ids[0],
                    "top_text_matches": True,
                    "cache_vector_matches": True,
                    "secret_redacted": snapshot_settings["s2_api_key"] == "***"
                    and "demo-secret-key" not in export_json.text,
                    "timings_stages": sorted(stages),
                    "duration_s": round(time.perf_counter() - started, 2),
                }
                return summary, evidence
    finally:
        reset_embedders()
        chunking_mod.reset_tokenizers()


# ---------------------------------------------------------------------------
# Scenario 3: GROBID unreachable -> fallback / forced failure
# ---------------------------------------------------------------------------


def scenario3_grobid_fallback(pdfs: dict[str, Path]) -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_s3_") as td:
        tmp = Path(td)
        s = _settings(
            tmp, grobid_url="http://127.0.0.1:9", grobid_timeout_s=1
        )
        with _api(s) as (client, repo):
            health = client.get("/health")
            assert health.status_code == 200
            health_body = health.json()
            assert health_body["grobid"] is False

            pid = _upload_one(client, pdfs["synthetic"])
            auto = client.post(
                f"/papers/{pid}/parse", json={"parser": "auto", "force": True}
            )
            assert auto.status_code == 200, auto.text
            auto_body = auto.json()
            assert auto_body["parser"]["name"] == "pymupdf"
            assert auto_body["parser"]["status"] == "fallback"
            assert auto_body["parser"]["fallback_from"] == "grobid"
            assert auto_body["parser"]["errors"]
            assert auto_body["metadata"]["provider"] == "parsed"
            assert auto_body["metadata"]["title"]
            assert len(auto_body["sections"]) >= 2
            assert auto_body["full_text"]

            forced = client.post(
                f"/papers/{pid}/parse", json={"parser": "grobid", "force": True}
            )
            assert forced.status_code == 422, forced.text
            forced_error = forced.json()["error"]
            assert forced_error["code"] == "PARSE_FAILED"
            assert forced_error["paper_id"] == pid
            assert "GROBID" in forced_error["message"].upper() or "UNAVAILABLE" in (
                forced_error["message"].upper()
            )

            queued = client.post(
                "/batch",
                json={
                    "paper_ids": [pid],
                    "options": {
                        "prefer_parser": "auto",
                        "force_parse": True,
                        "chunk": True,
                    },
                },
            )
            assert queued.status_code == 202, queued.text
            run = _wait_for_run(client, queued.json()["run_id"], timeout=60.0)
            assert run["status"] == "completed", run
            result = run["result"]
            assert result["failures"] == {}
            analysis = result["papers"][0]
            assert analysis["parsed_status"]["name"] == "pymupdf"
            assert analysis["parsed_status"]["status"] == "fallback"
            assert analysis["parsed_status"]["fallback_from"] == "grobid"
            chunks = repo.get_chunks(pid)
            assert chunks
            stored = repo.get_parsed(pid)
            assert stored is not None and stored.parser.status == "fallback"
            counts = repo.table_counts()

            evidence = {
                "scenario": "3_grobid_unreachable_fallback",
                "generated_at": _now_iso(),
                "status": "completed",
                "grobid_url": s.grobid_url,
                "note": (
                    "GROBID was not stopped mid-run; an unreachable URL "
                    "(127.0.0.1:9) is used so fallback/failure behavior is reproducible."
                ),
                "health": health_body,
                "paper_id": pid,
                "auto_parse": {
                    "http_status": auto.status_code,
                    "parser": _parser_summary(auto_body["parser"]),
                    "metadata_title": auto_body["metadata"]["title"],
                    "metadata_provider": auto_body["metadata"]["provider"],
                    "sections": len(auto_body["sections"]),
                    "full_text_chars": len(auto_body["full_text"]),
                },
                "forced_grobid": {
                    "http_status": forced.status_code,
                    "error": forced_error,
                },
                "batch": {
                    "run_id": run["run_id"],
                    "status": run["status"],
                    "failures": result["failures"],
                    "paper": _analysis_summary(analysis),
                    "parsed_status_stored": {
                        "name": stored.parser.name,
                        "status": stored.parser.status,
                        "fallback_from": stored.parser.fallback_from,
                        "errors": stored.parser.errors,
                    },
                    "chunks": _chunk_stats(chunks),
                    "table_counts": counts,
                },
            }
            out_path = RESULTS_M2_070 / "scenario3_grobid_fallback.json"
            _write_json(out_path, evidence)
            summary = {
                "status": "completed",
                "evidence": _rel(out_path),
                "run_id": run["run_id"],
                "health_grobid": health_body["grobid"],
                "auto_parser": auto_body["parser"]["name"],
                "auto_status": auto_body["parser"]["status"],
                "auto_fallback_from": auto_body["parser"]["fallback_from"],
                "forced_grobid_http_status": forced.status_code,
                "forced_grobid_error_code": forced_error["code"],
                "batch_run_status": run["status"],
                "chunks_total": len(chunks),
                "duration_s": round(time.perf_counter() - started, 2),
            }
            return summary, evidence


# ---------------------------------------------------------------------------
# Scenario 4: related-paper links via mocked Semantic Scholar graph
# ---------------------------------------------------------------------------


def scenario4_links(pdfs: dict[str, Path]) -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_s4_") as td:
        tmp = Path(td)
        s = _settings(tmp, semantic_scholar_base_url=S2_BASE)
        with respx.mock(assert_all_called=False) as mock:
            search_route = mock.get(f"{S2_BASE}/paper/search").mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "total": 1,
                        "data": [
                            _s2_record(
                                "s2-root",
                                "A Synthetic Study of Gaps in Research Summarization",
                                year=2026,
                                authors=["Ada Lovelace"],
                            )
                        ],
                    },
                )
            )
            references_route = mock.get(
                f"{S2_BASE}/paper/s2-root/references"
            ).mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "total": 2,
                        "data": [
                            {
                                "citedPaper": _s2_record(
                                    "s2-ref1",
                                    "A Study of Transformers",
                                    year=2017,
                                    authors=["A. Author"],
                                ),
                                "contexts": [
                                    "Recent work studies abstractive summarization [1]."
                                ],
                                "isInfluential": False,
                            },
                            {
                                "citedPaper": _s2_record(
                                    "s2-ref2",
                                    "Denoising Sequence Models",
                                    year=2019,
                                    authors=["B. Writer"],
                                ),
                                "contexts": [],
                            },
                        ],
                    },
                )
            )
            citations_route = mock.get(
                f"{S2_BASE}/paper/s2-root/citations"
            ).mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "total": 1,
                        "data": [
                            {
                                "citingPaper": _s2_record(
                                    "s2-cite1",
                                    "Follow-up Study of Gaps",
                                    year=2026,
                                    authors=["C. Writer"],
                                ),
                                "contexts": ["Our benchmark extends prior work."],
                                "isInfluential": True,
                            }
                        ],
                    },
                )
            )
            with _api(s, grobid_check=lambda _: False) as (client, repo):
                pid = _upload_one(client, pdfs["synthetic"])
                parsed = client.post(
                    f"/papers/{pid}/parse",
                    json={"parser": "pymupdf", "force": True},
                )
                assert parsed.status_code == 200, parsed.text
                ref_ids = [r["ref_id"] for r in parsed.json()["references"]]
                assert "b0" in ref_ids and "b1" in ref_ids

                queued = client.post(
                    "/batch",
                    json={
                        "paper_ids": [pid],
                        "options": {
                            "prefer_parser": "pymupdf",
                            "force_parse": True,
                            "chunk": False,
                            "run_links": True,
                        },
                    },
                )
                assert queued.status_code == 202, queued.text
                run = _wait_for_run(client, queued.json()["run_id"], timeout=60.0)
                assert run["status"] == "completed", run
                result = run["result"]
                assert result["failures"] == {}
                assert result["papers"][0]["errors"] == []
                assert search_route.call_count == 1
                assert references_route.call_count == 1
                assert citations_route.call_count == 1

                links_resp = client.get(f"/papers/{pid}/links")
                assert links_resp.status_code == 200, links_resp.text
                links = links_resp.json()
                assert links["paper_id"] == pid
                assert links["status"] == "OK"
                assert links["s2_paper_id"] == "s2-root"
                assert links["matched_by"] == "title"
                assert links["n_parsed_refs"] == 2
                assert links["n_matched_refs"] == 1
                assert links["errors"] == []
                assert len(links["citations"]) == 1
                by_title = {
                    r["record"]["title"]: r for r in links["references"]
                }
                matched = by_title["A Study of Transformers"]
                assert matched["source"] == "both"
                assert matched["parsed_ref_id"] == "b0"
                other = by_title["Denoising Sequence Models"]
                assert other["source"] == "s2"
                assert other["parsed_ref_id"] is None

                persisted = repo.get_links(pid)
                assert persisted is not None
                assert persisted.s2_paper_id == "s2-root"
                assert persisted.n_matched_refs == 1
                assert any(
                    link.source == "both" and link.parsed_ref_id == "b0"
                    for link in persisted.references
                )
                counts = repo.table_counts()
                evidence = {
                    "scenario": "4_related_paper_links",
                    "generated_at": _now_iso(),
                    "status": "completed",
                    "mode": (
                        "Semantic Scholar graph endpoints mocked with respx; "
                        "resolution, cross-check, persistence and API route are real code"
                    ),
                    "paper_id": pid,
                    "batch": {
                        "run_id": run["run_id"],
                        "status": run["status"],
                        "failures": result["failures"],
                        "paper": _analysis_summary(result["papers"][0]),
                    },
                    "http_calls": {
                        "paper_search": search_route.call_count,
                        "references": references_route.call_count,
                        "citations": citations_route.call_count,
                    },
                    "links_api_response": links,
                    "persisted": {
                        "paper_id": persisted.paper_id,
                        "s2_paper_id": persisted.s2_paper_id,
                        "status": persisted.status,
                        "matched_by": persisted.matched_by,
                        "n_parsed_refs": persisted.n_parsed_refs,
                        "n_matched_refs": persisted.n_matched_refs,
                        "references": [
                            {
                                "s2_paper_id": link.record.s2_paper_id,
                                "title": link.record.title,
                                "source": link.source,
                                "parsed_ref_id": link.parsed_ref_id,
                            }
                            for link in persisted.references
                        ],
                        "citations": [
                            {
                                "s2_paper_id": link.record.s2_paper_id,
                                "title": link.record.title,
                                "source": link.source,
                                "is_influential": link.is_influential,
                            }
                            for link in persisted.citations
                        ],
                        "table_counts": counts,
                    },
                    "limitations": [
                        "Semantic Scholar endpoints are mocked with respx because live "
                        "search/graph calls are rate-limited without an API key.",
                    ],
                }
                out_path = RESULTS_M2_070 / "scenario4_links.json"
                _write_json(out_path, evidence)
                summary = {
                    "status": "completed",
                    "evidence": _rel(out_path),
                    "run_id": run["run_id"],
                    "links_status": links["status"],
                    "matched_by": links["matched_by"],
                    "n_parsed_refs": links["n_parsed_refs"],
                    "n_matched_refs": links["n_matched_refs"],
                    "ref_both_b0": matched["source"] == "both"
                    and matched["parsed_ref_id"] == "b0",
                    "citations_count": len(links["citations"]),
                    "persisted": True,
                    "mocked": ["semantic_scholar_graph"],
                    "duration_s": round(time.perf_counter() - started, 2),
                }
                return summary, evidence


# ---------------------------------------------------------------------------
# Scenario 5: failure isolation (pipeline + API batch)
# ---------------------------------------------------------------------------


def scenario5_failure_isolation(pdfs: dict[str, Path]) -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_s5_") as td:
        tmp = Path(td)
        s = _settings(
            tmp, grobid_url="http://127.0.0.1:9", grobid_timeout_s=1
        )
        repo = Repo(s)
        try:
            blocked = PaperRecord(
                paper_id=make_paper_id("arxiv:9999.99999"),
                title="Unlicensed Remote Paper",
                arxiv_id="9999.99999",
                provider="semantic_scholar",
                retrieved_at=utcnow(),
            )
            repo.upsert_paper(blocked)
            progress: list[tuple[int, int, str, str]] = []
            inputs = [
                PaperInput(pdf_path=str(pdfs["synthetic"])),
                PaperInput(pdf_path=str(pdfs["corrupt"])),
                PaperInput(pdf_path=str(pdfs["blank"])),
                PaperInput(pdf_path=str(pdfs["missing"])),
                PaperInput(paper_id=blocked.paper_id),
            ]
            result = run_batch(
                inputs,
                BatchOptions(prefer_parser="pymupdf", force_parse=True, chunk=True),
                settings=s,
                repo=repo,
                progress=lambda *args: progress.append(args),
            )
            assert len(result.papers) == 1
            assert len(result.failures) == 4
            success_pid = result.papers[0].paper.paper_id
            assert result.papers[0].paper.provider == "parsed"
            assert repo.get_chunks(success_pid)
            assert [p[0] for p in progress] == [1, 2, 3, 4, 5]
            assert all(p[1] == 5 for p in progress)
            assert [p[3] for p in progress] == [
                "ok",
                "failed",
                "failed",
                "failed",
                "failed",
            ]
            assert result.failures[blocked.paper_id] == "LICENCE_BLOCKED"
            assert len([k for k in result.failures if k.startswith("input:")]) == 1
            assert repo.get_run(result.run_id)["status"] == "completed"
            counts = repo.table_counts()
            pipeline_evidence = {
                "run_id": result.run_id,
                "papers": [_analysis_summary(p.model_dump(mode="json")) for p in result.papers],
                "failures": result.failures,
                "progress": [
                    {
                        "index": p[0],
                        "total": p[1],
                        "paper_id": p[2],
                        "status": p[3],
                    }
                    for p in progress
                ],
                "run_status": repo.get_run(result.run_id)["status"],
                "success_paper_chunks": _chunk_stats(repo.get_chunks(success_pid)),
                "table_counts": counts,
                "timings": _timing_rows(repo, result.run_id),
            }
        finally:
            repo.close()

        # API batch: valid paper succeeds while an unknown id is reported in failures.
        with _api(s, grobid_check=lambda _: False) as (client, repo2):
            missing_id = "p_ffffffffffff"
            queued = client.post(
                "/batch",
                json={
                    "paper_ids": [success_pid, missing_id],
                    "options": {
                        "prefer_parser": "pymupdf",
                        "force_parse": True,
                        "chunk": False,
                    },
                },
            )
            assert queued.status_code == 202, queued.text
            run = _wait_for_run(client, queued.json()["run_id"], timeout=60.0)
            assert run["status"] == "completed", run
            payload = run["result"]
            assert [p["paper"]["paper_id"] for p in payload["papers"]] == [success_pid]
            assert payload["failures"] == {missing_id: "PAPER_NOT_FOUND"}
            assert repo2.get_run(run["run_id"])["status"] == "completed"

            evidence = {
                "scenario": "5_failure_isolation",
                "generated_at": _now_iso(),
                "status": "completed",
                "pipeline": pipeline_evidence,
                "api_batch": {
                    "queued_http_status": queued.status_code,
                    "run_id": run["run_id"],
                    "status": run["status"],
                    "failures": payload["failures"],
                    "papers": [_analysis_summary(p) for p in payload["papers"]],
                    "persisted_run_status": repo2.get_run(run["run_id"])["status"],
                },
                "notes": [
                    "One valid synthetic PDF succeeds while corrupt, blank, missing-path "
                    "and licence-blocked inputs fail without aborting the batch.",
                    "Missing input paths use stable 'input:<index>' failure keys; the "
                    "licence-blocked record keeps its paper_id.",
                ],
            }
            out_path = RESULTS_M2_070 / "scenario5_failure_isolation.json"
            _write_json(out_path, evidence)
            summary = {
                "status": "completed",
                "evidence": _rel(out_path),
                "run_id": result.run_id,
                "papers_ok": len(result.papers),
                "failures_count": len(result.failures),
                "failures": result.failures,
                "progress_order_ok": True,
                "progress_statuses": [p[3] for p in progress],
                "api_run_id": run["run_id"],
                "api_run_status": run["status"],
                "api_failures": payload["failures"],
                "duration_s": round(time.perf_counter() - started, 2),
            }
            return summary, evidence


# ---------------------------------------------------------------------------
# Live GROBID probe on the synthetic PDF
# ---------------------------------------------------------------------------


def grobid_live_probe(pdfs: dict[str, Path]) -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_gl_") as td:
        tmp = Path(td)
        s = _live_grobid_settings(tmp)
        grobid_client = GrobidClient(
            base_url=s.grobid_url, timeout_s=2.0, max_retries=0, settings=s
        )
        alive = bool(grobid_client.is_alive())
        version: str | None = None
        if alive:
            try:
                version = grobid_client.version()
            except GrobidUnavailable:
                version = None
        out_path = RESULTS_M2_070 / "grobid_live.json"
        if not alive:
            evidence = {
                "scenario": "grobid_live_probe",
                "generated_at": _now_iso(),
                "status": "skipped",
                "reason": "GROBID service not running at configured URL",
                "grobid_url": s.grobid_url,
                "alive": False,
            }
            _write_json(out_path, evidence)
            return (
                {
                    "status": "skipped",
                    "evidence": _rel(out_path),
                    "reason": evidence["reason"],
                    "duration_s": round(time.perf_counter() - started, 2),
                },
                evidence,
            )

        with _api(s, grobid_check=lambda _: True) as (client, repo):
            pid = _upload_one(client, pdfs["synthetic"])
            parsed = client.post(
                f"/papers/{pid}/parse", json={"parser": "grobid", "force": True}
            )
            assert parsed.status_code == 200, parsed.text
            body = parsed.json()
            assert body["parser"]["name"] == "grobid"
            assert body["parser"]["status"] == "ok"
            assert body["metadata"]["provider"] == "parsed"
            assert body["metadata"]["title"]
            assert len(body["sections"]) >= 2
            assert len(body["references"]) >= 2
            assert body["full_text"]
            markers = [
                marker
                for section in body["sections"]
                for paragraph in section["paragraphs"]
                for marker in paragraph["citation_markers"]
            ]
            assert markers and all(m.startswith("b") for m in markers)

            queued = client.post(
                "/batch",
                json={
                    "paper_ids": [pid],
                    "options": {
                        "prefer_parser": "grobid",
                        "force_parse": True,
                        "chunk": True,
                    },
                },
            )
            assert queued.status_code == 202, queued.text
            run = _wait_for_run(client, queued.json()["run_id"], timeout=120.0)
            assert run["status"] == "completed", run
            result = run["result"]
            assert result["failures"] == {}
            assert result["papers"][0]["parsed_status"]["name"] == "grobid"
            chunks = repo.get_chunks(pid)
            assert chunks
            evidence = {
                "scenario": "grobid_live_probe",
                "generated_at": _now_iso(),
                "status": "completed",
                "grobid_url": s.grobid_url,
                "alive": True,
                "version": version,
                "paper_id": pid,
                "forced_parse": {
                    "http_status": parsed.status_code,
                    "parser": _parser_summary(body["parser"]),
                    "metadata_title": body["metadata"]["title"],
                    "metadata_provider": body["metadata"]["provider"],
                    "sections": [
                        {
                            "section_id": section["section_id"],
                            "heading": section.get("heading"),
                            "paragraphs": len(section["paragraphs"]),
                        }
                        for section in body["sections"]
                    ],
                    "references": [
                        {
                            "ref_id": ref["ref_id"],
                            "title": ref.get("title"),
                            "year": ref.get("year"),
                            "authors": ref.get("authors"),
                        }
                        for ref in body["references"]
                    ],
                    "citation_markers": sorted(set(markers)),
                    "full_text_chars": len(body["full_text"]),
                },
                "batch": {
                    "run_id": run["run_id"],
                    "status": run["status"],
                    "failures": result["failures"],
                    "paper": _analysis_summary(result["papers"][0]),
                    "chunks": _chunk_stats(chunks),
                    "timings": _timing_rows(repo, run["run_id"]),
                },
                "note": (
                    "Forced GROBID parse of the synthetic test PDF; live GROBID "
                    "parses real manifest PDFs in scenario1_grobid_realpdfs.json."
                ),
            }
            _write_json(out_path, evidence)
            summary = {
                "status": "completed",
                "evidence": _rel(out_path),
                "alive": True,
                "version": version,
                "parser": body["parser"]["name"],
                "sections": len(body["sections"]),
                "references": len(body["references"]),
                "citation_markers": len(set(markers)),
                "chunks_total": len(chunks),
                "duration_s": round(time.perf_counter() - started, 2),
            }
            return summary, evidence


# ---------------------------------------------------------------------------
# Honest live Semantic Scholar attempt
# ---------------------------------------------------------------------------


def live_s2_attempt() -> tuple[dict, dict]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="m2demo_s2live_") as td:
        tmp = Path(td)
        base = load_settings()
        s = _settings(
            tmp,
            semantic_scholar_base_url=base.semantic_scholar_base_url,
            semantic_scholar_timeout_s=10,
            semantic_scholar_max_retries=0,
            s2_api_key=base.s2_api_key,
        )
        api_key = s.s2_api_key
        provider = SemanticScholarProvider(settings=s)
        query = "limitations of retrieval augmented generation in scientific summarization"
        evidence: dict[str, Any] = {
            "scenario": "live_semantic_scholar_attempt",
            "generated_at": _now_iso(),
            "mode": "live network attempt (no retries, timeout 10s)",
            "provider": provider.name,
            "base_url": s.semantic_scholar_base_url,
            "query": query,
            "limit": 5,
            "timeout_s": s.semantic_scholar_timeout_s,
            "max_retries": s.semantic_scholar_max_retries,
            "semantic_scholar_api_key_present": bool(api_key),
        }
        try:
            records = provider.search(query, limit=5)
            evidence.update(
                {
                    "outcome": "ok",
                    "result_count": len(records),
                    "results": [
                        {
                            "paper_id": r.paper_id,
                            "title": r.title,
                            "year": r.year,
                            "arxiv_id": r.arxiv_id,
                            "doi": r.doi,
                            "provider": r.provider,
                        }
                        for r in records
                    ],
                    "last_errors": list(provider.last_errors),
                }
            )
        except ProviderError as exc:
            message = str(exc)
            if api_key:
                message = message.replace(api_key, "***")
            evidence.update(
                {
                    "outcome": "error",
                    "error_type": type(exc).__name__,
                    "http_status": getattr(exc, "status_code", None),
                    "provider_error_provider": getattr(exc, "provider", None),
                    "message": message,
                    "last_errors": list(getattr(provider, "last_errors", []) or []),
                }
            )
        except Exception as exc:  # recorded honestly, never swallowed silently
            message = str(exc)
            if api_key:
                message = message.replace(api_key, "***")
            evidence.update(
                {
                    "outcome": "error",
                    "error_type": type(exc).__name__,
                    "message": message,
                }
            )
        finally:
            provider.client.close()
        evidence["duration_s"] = round(time.perf_counter() - started, 2)
        evidence["notes"] = [
            "No Semantic Scholar API key is present in this environment; "
            "unauthenticated /paper/search has been returning HTTP 429 rate limits.",
            "Scenario 1 search results are respx-mocked; this file records the real live attempt honestly.",
        ]
        out_path = RESULTS_M2_070 / "live_s2_attempt.json"
        _write_json(out_path, evidence)
        summary = {
            "status": "recorded",
            "evidence": _rel(out_path),
            "outcome": evidence["outcome"],
            "http_status": evidence.get("http_status"),
            "result_count": evidence.get("result_count"),
            "error_type": evidence.get("error_type"),
            "duration_s": evidence["duration_s"],
        }
        return summary, evidence


# ---------------------------------------------------------------------------
# M2-063: API examples + OpenAPI summary
# ---------------------------------------------------------------------------


def api_examples(pdfs: dict[str, Path]) -> dict:
    examples: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="m2demo_api_") as td:
        tmp = Path(td)
        s = _settings(
            tmp,
            grobid_url="http://127.0.0.1:9",
            grobid_timeout_s=1,
            semantic_scholar_base_url=S2_BASE,
        )
        with _api(s) as (client, repo):
            def add(
                name: str,
                method: str,
                path: str,
                response: Any,
                *,
                request: Any = None,
                body: Any = None,
                note: str | None = None,
            ) -> Any:
                if body is None:
                    try:
                        body = response.json()
                    except Exception:
                        body = response.text[:500]
                if response.status_code >= 400:
                    assert _is_error_envelope(body), body
                item: dict[str, Any] = {
                    "name": name,
                    "method": method,
                    "path": path,
                    "request": request or {},
                    "status_code": response.status_code,
                    "body": body,
                }
                if note:
                    item["note"] = note
                examples.append(item)
                return body

            health = client.get("/health")
            add("health_ok", "GET", "/health", health)

            no_files = client.post("/papers/upload")
            add("upload_no_files", "POST", "/papers/upload", no_files)

            mixed = client.post(
                "/papers/upload",
                files=[
                    (
                        "files[]",
                        (
                            "synthetic_paper.pdf",
                            pdfs["synthetic"].read_bytes(),
                            "application/pdf",
                        ),
                    ),
                    ("files[]", ("notes.txt", b"not a pdf", "text/plain")),
                ],
            )
            mixed_body = mixed.json()
            assert mixed.status_code == 200 and [r["ok"] for r in mixed_body] == [
                True,
                False,
            ]
            pid = mixed_body[0]["paper_id"]
            add(
                "upload_mixed_valid_invalid",
                "POST",
                "/papers/upload",
                mixed,
                request={
                    "files": ["synthetic_paper.pdf", "notes.txt (not a PDF)"]
                },
                body=[
                    {
                        "paper_id": r["paper_id"],
                        "ok": r["ok"],
                        "error": r.get("error"),
                        "size_bytes": r.get("size_bytes"),
                        "page_count": r.get("page_count"),
                    }
                    for r in mixed_body
                ],
                note="Per-file validation; invalid files do not abort valid uploads.",
            )

            no_url = client.post("/papers/fetch-pdf", json={"paper_id": pid})
            add(
                "fetch_pdf_without_pdf_url",
                "POST",
                "/papers/fetch-pdf",
                no_url,
                request={"paper_id": pid},
            )

            parsed = client.post(
                f"/papers/{pid}/parse", json={"parser": "pymupdf", "force": True}
            )
            parsed_body = parsed.json()
            assert parsed.status_code == 200
            add(
                "parse_pymupdf_ok",
                "POST",
                f"/papers/{pid}/parse",
                parsed,
                request={"parser": "pymupdf", "force": True},
                body={
                    "paper_id": parsed_body["paper_id"],
                    "parser": _parser_summary(parsed_body["parser"]),
                    "metadata_title": parsed_body["metadata"]["title"],
                    "metadata_provider": parsed_body["metadata"]["provider"],
                    "sections": len(parsed_body["sections"]),
                    "references": len(parsed_body["references"]),
                    "full_text_chars": len(parsed_body["full_text"]),
                },
                note="Success body summarized; schema is ParsedPaper.",
            )

            unknown_parse = client.post(
                "/papers/p_ffffffffffff/parse", json={"parser": "pymupdf"}
            )
            add(
                "parse_unknown_paper",
                "POST",
                "/papers/p_ffffffffffff/parse",
                unknown_parse,
                request={"parser": "pymupdf"},
            )

            links_missing = client.get(f"/papers/{pid}/links")
            add("links_not_computed", "GET", f"/papers/{pid}/links", links_missing)

            analyze = client.post(f"/papers/{pid}/analyze", json={})
            analyze_body = analyze.json()
            assert analyze.status_code == 200
            assert analyze_body["gap_analysis"] is None
            assert analyze_body["summaries"] == []
            add(
                "analyze_parse_status_only",
                "POST",
                f"/papers/{pid}/analyze",
                analyze,
                request={},
                body={
                    "paper_id": analyze_body["paper"]["paper_id"],
                    "parsed_status": _parser_summary(analyze_body["parsed_status"]),
                    "gap_analysis": analyze_body["gap_analysis"],
                    "summaries": analyze_body["summaries"],
                    "errors": analyze_body["errors"],
                },
                note="No gaps or summaries are fabricated; full body is a PaperAnalysis.",
            )

            summaries = client.post(
                f"/papers/{pid}/analyze", json={"summarizers": ["bart"]}
            )
            add(
                "analyze_summarizers_not_implemented",
                "POST",
                f"/papers/{pid}/analyze",
                summaries,
                request={"summarizers": ["bart"]},
            )

            gap = client.post(
                "/batch",
                json={
                    "paper_ids": [pid],
                    "options": {"run_gap_engine": True, "chunk": False},
                },
            )
            add(
                "batch_gap_engine_not_implemented",
                "POST",
                "/batch",
                gap,
                request={
                    "paper_ids": [pid],
                    "options": {"run_gap_engine": True, "chunk": False},
                },
            )

            batch_summaries = client.post(
                "/batch",
                json={
                    "paper_ids": [pid],
                    "options": {"summarizers": ["bart"], "chunk": False},
                },
            )
            add(
                "batch_summarizers_not_implemented",
                "POST",
                "/batch",
                batch_summaries,
                request={
                    "paper_ids": [pid],
                    "options": {"summarizers": ["bart"], "chunk": False},
                },
            )

            legacy_ok = client.post(
                "/api/v0/analyze",
                files={
                    "file": (
                        "synthetic_paper.pdf",
                        pdfs["synthetic"].read_bytes(),
                        "application/pdf",
                    )
                },
            )
            add(
                "legacy_analyze_unavailable",
                "POST",
                "/api/v0/analyze",
                legacy_ok,
                request={"file": "synthetic_paper.pdf"},
                note="Upload is validated and stored before the structured 501.",
            )

            legacy_bad = client.post(
                "/api/v0/analyze",
                files={"file": ("bad.txt", b"not a pdf", "text/plain")},
            )
            add(
                "legacy_analyze_invalid_pdf",
                "POST",
                "/api/v0/analyze",
                legacy_bad,
                request={"file": "bad.txt (not a PDF)"},
            )

            bad_years = client.post(
                "/search",
                json={"query": "x", "year_min": 2024, "year_max": 2020},
            )
            add(
                "search_invalid_year_range",
                "POST",
                "/search",
                bad_years,
                request={"query": "x", "year_min": 2024, "year_max": 2020},
            )

            bad_export = client.get("/batch/unknown/export?format=pdf")
            add(
                "export_invalid_format",
                "GET",
                "/batch/unknown/export?format=pdf",
                bad_export,
            )

            missing_run = client.get("/batch/unknown")
            add("batch_run_not_found", "GET", "/batch/unknown", missing_run)

            with respx.mock(assert_all_called=True) as mock:
                mock.get(f"{S2_BASE}/paper/search").mock(
                    return_value=httpx.Response(
                        503, json={"error": "simulated provider outage"}
                    )
                )
                provider_fail = client.post(
                    "/search", json={"query": "limitations in summarization"}
                )
            assert provider_fail.status_code == 502
            add(
                "search_provider_failure",
                "POST",
                "/search",
                provider_fail,
                request={"query": "limitations in summarization"},
                note="Semantic Scholar /paper/search simulated HTTP 503 via respx.",
            )

            queued = client.post(
                "/batch",
                json={
                    "paper_ids": [pid],
                    "options": {
                        "prefer_parser": "pymupdf",
                        "force_parse": True,
                        "chunk": True,
                    },
                },
            )
            queued_body = queued.json()
            add(
                "batch_accepted",
                "POST",
                "/batch",
                queued,
                request={
                    "paper_ids": [pid],
                    "options": {
                        "prefer_parser": "pymupdf",
                        "force_parse": True,
                        "chunk": True,
                    },
                },
            )
            run = _wait_for_run(client, queued_body["run_id"], timeout=60.0)
            assert run["status"] == "completed"
            run_resp = client.get(f"/batch/{run['run_id']}")
            add(
                "batch_run_completed",
                "GET",
                f"/batch/{run['run_id']}",
                run_resp,
                body={
                    "run_id": run["run_id"],
                    "status": run["status"],
                    "papers": [_analysis_summary(p) for p in run["result"]["papers"]],
                    "failures": run["result"]["failures"],
                },
                note="Result body summarized; full run body includes serialized BatchResult.",
            )

            export_json = client.get(f"/batch/{run['run_id']}/export?format=json")
            export_payload = json.loads(export_json.text)
            add(
                "batch_export_json",
                "GET",
                f"/batch/{run['run_id']}/export?format=json",
                export_json,
                body={
                    "run_id": export_payload["run_id"],
                    "papers": len(export_payload["papers"]),
                    "failures": export_payload["failures"],
                    "content_disposition": export_json.headers.get(
                        "content-disposition"
                    ),
                },
            )
            export_md = client.get(f"/batch/{run['run_id']}/export?format=md")
            add(
                "batch_export_markdown",
                "GET",
                f"/batch/{run['run_id']}/export?format=md",
                export_md,
                body={
                    "content_disposition": export_md.headers.get("content-disposition"),
                    "first_lines": export_md.text.splitlines()[:8],
                },
            )
            counts = repo.table_counts()
            evidence = {
                "generated_at": _now_iso(),
                "api_title": "CSM-C07 M2 API",
                "health": health.json(),
                "example_count": len(examples),
                "status_counts": {
                    str(code): sum(
                        1 for e in examples if e["status_code"] == code
                    )
                    for code in sorted({e["status_code"] for e in examples})
                },
                "error_envelope_shape": {"error": {"code": "str", "message": "str", "paper_id": "optional str"}},
                "examples": examples,
                "table_counts_after_examples": counts,
                "notes": [
                    "All error responses match the DATA_AND_API_CONTRACTS error envelope.",
                    "Successful parse/analyze/batch/export bodies are summarized where noted; "
                    "error bodies are verbatim.",
                    "502 example uses respx to simulate a Semantic Scholar HTTP 503.",
                ],
            }
            out_path = RESULTS_M2_063 / "api_examples.json"
            _write_json(out_path, evidence)
            return {
                "status": "completed",
                "evidence": _rel(out_path),
                "example_count": len(examples),
                "status_counts": evidence["status_counts"],
            }


def openapi_summary() -> dict:
    exported_path = ROOT / "docs" / "openapi.json"
    exported = json.loads(exported_path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="m2demo_oa_") as td:
        tmp = Path(td)
        s = _settings(tmp)
        repo = Repo(s)
        try:
            app = create_app(settings=s, repo=repo, grobid_check=lambda _: False)
            live_schema = app.openapi()
        finally:
            repo.close()

    def operations(schema: dict) -> dict[str, list[str]]:
        return {
            path: sorted(method.upper() for method in ops)
            for path, ops in schema.get("paths", {}).items()
        }

    exported_ops = operations(exported)
    app_ops = operations(live_schema)
    exported_schemas = sorted(
        (exported.get("components", {}).get("schemas") or {}).keys()
    )
    app_schemas = sorted(
        (live_schema.get("components", {}).get("schemas") or {}).keys()
    )
    summary = {
        "generated_at": _now_iso(),
        "exported_path": _rel(exported_path),
        "openapi": exported.get("openapi"),
        "info": exported.get("info"),
        "path_count": len(exported_ops),
        "operation_count": sum(len(v) for v in exported_ops.values()),
        "schema_count": len(exported_schemas),
        "paths": exported_ops,
        "exported_matches_app": exported_ops == app_ops
        and exported_schemas == app_schemas,
        "path_method_differences": {
            "only_in_exported": sorted(set(exported_ops) - set(app_ops)),
            "only_in_app": sorted(set(app_ops) - set(exported_ops)),
            "method_mismatches": {
                path: {"exported": exported_ops.get(path), "app": app_ops.get(path)}
                for path in sorted(set(exported_ops) & set(app_ops))
                if exported_ops[path] != app_ops[path]
            },
        },
        "schema_differences": {
            "only_in_exported": sorted(set(exported_schemas) - set(app_schemas)),
            "only_in_app": sorted(set(app_schemas) - set(exported_schemas)),
        },
        "notes": [
            "docs/openapi.json is generated by scripts/export_openapi.py; this check "
            "compares it with create_app().openapi() at demo time.",
        ],
    }
    out_path = RESULTS_M2_063 / "openapi_summary.json"
    _write_json(out_path, summary)
    assert summary["exported_matches_app"], summary["path_method_differences"]
    return {
        "status": "completed",
        "evidence": _rel(out_path),
        "openapi": summary["openapi"],
        "path_count": summary["path_count"],
        "operation_count": summary["operation_count"],
        "schema_count": summary["schema_count"],
        "exported_matches_app": summary["exported_matches_app"],
    }


# ---------------------------------------------------------------------------
# M2-062 pipeline integration evidence
# ---------------------------------------------------------------------------


def pipeline_integration_evidence(runs: dict[str, tuple[dict, dict]]) -> dict:
    s1_sum, s1_ev = runs["scenario1_offline"]
    s1g_sum, s1g_ev = runs["scenario1_grobid_realpdfs"]
    s2_sum, s2_ev = runs["scenario2_upload_batch_embeddings"]
    s3_sum, s3_ev = runs["scenario3_grobid_fallback"]
    s4_sum, s4_ev = runs["scenario4_links"]
    s5_sum, s5_ev = runs["scenario5_failure_isolation"]

    def completed(summary: dict) -> bool:
        return summary["status"] == "completed"

    evidence = {
        "generated_at": _now_iso(),
        "task": "M2-062 batch pipeline integration evidence",
        "checks": {
            "ordering_and_failure_isolation": {
                "passed": completed(s5_sum)
                and len(s5_ev["pipeline"]["papers"]) == 1
                and len(s5_ev["pipeline"]["failures"]) == 4
                and s5_sum["progress_order_ok"]
                and s5_ev["pipeline"]["progress"][0]["status"] == "ok"
                and [p["status"] for p in s5_ev["pipeline"]["progress"][1:]]
                == ["failed", "failed", "failed", "failed"],
                "evidence": s5_sum["evidence"],
                "notes": "scenario 5: one valid paper, four isolated failures, deterministic progress order",
            },
            "timings_and_run_persistence": {
                "passed": completed(s1_sum)
                and completed(s2_sum)
                and {"ingest", "parse", "chunk"} <= set(s2_sum["timings_stages"])
                and s1_ev["batch"]["table_counts"].get("runs", 0) >= 1,
                "evidence": [s1_sum["evidence"], s2_sum["evidence"], s5_sum["evidence"]],
                "notes": "stage timings (ingest/parse/chunk/embedding) and run table rows persisted",
            },
            "config_snapshot_redaction": {
                "passed": completed(s2_sum)
                and s2_ev["batch"]["config_snapshot_s2_api_key"] == "***"
                and s2_ev["batch"]["config_snapshot_contains_secret"] is False,
                "evidence": s2_sum["evidence"],
                "notes": "s2_api_key is replaced with '***' in config snapshot and exports",
            },
            "chunk_embedding_cache_retrieval": {
                "passed": completed(s2_sum)
                and s2_sum["embeddings_stored_total"] == s2_sum["chunks_total"]
                and s2_sum["top_paper_matches"]
                and s2_sum["top_text_matches"]
                and s2_sum["cache_vector_matches"]
                and s2_sum["top_score"] > 0.25,
                "evidence": s2_sum["evidence"],
                "notes": "real MiniLM embeddings persisted, cache hit verified, cosine retrieval top-1 matches method-section limitation",
            },
            "parser_auto_fallback": {
                "passed": completed(s3_sum)
                and s3_sum["auto_parser"] == "pymupdf"
                and s3_sum["auto_status"] == "fallback"
                and s3_sum["auto_fallback_from"] == "grobid"
                and s3_sum["forced_grobid_http_status"] == 422
                and s3_sum["forced_grobid_error_code"] == "PARSE_FAILED",
                "evidence": s3_sum["evidence"],
                "notes": "auto falls back with status=fallback; forced grobid reports structured 422",
            },
            "links_crosscheck_and_persistence": {
                "passed": completed(s4_sum)
                and s4_sum["links_status"] == "OK"
                and s4_sum["matched_by"] == "title"
                and s4_sum["ref_both_b0"]
                and s4_sum["persisted"],
                "evidence": s4_sum["evidence"],
                "notes": "S2 refs/citations merged with parsed-reference cross-check and persisted",
            },
            "live_grobid_scenario1": {
                "status": s1g_sum["status"],
                "passed": completed(s1g_sum)
                and s1g_sum.get("parser") == "grobid"
                and not s1g_sum.get("failures"),
                "evidence": s1g_sum["evidence"],
                "notes": (
                    "live GROBID over three real manifest PDFs"
                    if completed(s1g_sum)
                    else s1g_sum.get("reason", "skipped")
                ),
            },
        },
        "scenarios": {
            "scenario1_offline": s1_sum,
            "scenario1_grobid_realpdfs": s1g_sum,
            "scenario2_upload_batch_embeddings": s2_sum,
            "scenario3_grobid_fallback": s3_sum,
            "scenario4_links": s4_sum,
            "scenario5_failure_isolation": s5_sum,
        },
        "mocked_boundaries": [
            "scenario1_offline: Semantic Scholar search + PDF downloads mocked with respx",
            "scenario1_grobid_realpdfs: Semantic Scholar search + PDF downloads mocked with respx; parse/chunk live GROBID",
            "scenario4_links: Semantic Scholar graph endpoints mocked with respx",
        ],
        "evidence_files": [
            s1_sum["evidence"],
            s1g_sum["evidence"],
            s2_sum["evidence"],
            s3_sum["evidence"],
            s4_sum["evidence"],
            s5_sum["evidence"],
        ],
    }
    out_path = RESULTS_M2_062 / "pipeline_integration_evidence.json"
    _write_json(out_path, evidence)
    return {
        "status": "completed",
        "evidence": _rel(out_path),
        "checks_passed": {
            key: value.get("passed")
            for key, value in evidence["checks"].items()
            if key != "live_grobid_scenario1"
        },
        "live_grobid_scenario1_status": evidence["checks"]["live_grobid_scenario1"]["status"],
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    RESULTS_M2_070.mkdir(parents=True, exist_ok=True)
    RESULTS_M2_063.mkdir(parents=True, exist_ok=True)
    RESULTS_M2_062.mkdir(parents=True, exist_ok=True)

    print("M2 demo starting (real MiniLM embeddings; live GROBID when available)")
    with tempfile.TemporaryDirectory(prefix="m2demo_pdfs_") as td:
        pdfs = _gen_pdfs(Path(td))
        runs: dict[str, tuple[dict, dict]] = {}

        print("[scenario1_offline] running...")
        runs["scenario1_offline"] = scenario1_offline(pdfs)
        print(
            "[scenario1_offline] "
            f"{runs['scenario1_offline'][0]['status']} "
            f"results={runs['scenario1_offline'][0]['search_results']} "
            f"merge_events={runs['scenario1_offline'][0]['merge_events']} "
            f"chunks={runs['scenario1_offline'][0]['chunks_total']}"
        )

        print("[scenario1_grobid_realpdfs] running...")
        runs["scenario1_grobid_realpdfs"] = scenario1_grobid_real()
        print(
            "[scenario1_grobid_realpdfs] "
            f"{runs['scenario1_grobid_realpdfs'][0]['status']} "
            f"{runs['scenario1_grobid_realpdfs'][0].get('reason', '')}"
        )

        print("[scenario2_upload_batch_embeddings] running (loads all-MiniLM-L6-v2)...")
        runs["scenario2_upload_batch_embeddings"] = scenario2_upload_embed(pdfs)
        print(
            "[scenario2_upload_batch_embeddings] "
            f"{runs['scenario2_upload_batch_embeddings'][0]['status']} "
            f"chunks={runs['scenario2_upload_batch_embeddings'][0]['chunks_total']} "
            f"embeddings={runs['scenario2_upload_batch_embeddings'][0]['embeddings_stored_total']} "
            f"top_score={runs['scenario2_upload_batch_embeddings'][0]['top_score']}"
        )

        print("[scenario3_grobid_fallback] running...")
        runs["scenario3_grobid_fallback"] = scenario3_grobid_fallback(pdfs)
        print(
            "[scenario3_grobid_fallback] "
            f"{runs['scenario3_grobid_fallback'][0]['status']} "
            f"auto={runs['scenario3_grobid_fallback'][0]['auto_parser']}/"
            f"{runs['scenario3_grobid_fallback'][0]['auto_status']} "
            f"forced_status={runs['scenario3_grobid_fallback'][0]['forced_grobid_http_status']}"
        )

        print("[scenario4_links] running...")
        runs["scenario4_links"] = scenario4_links(pdfs)
        print(
            "[scenario4_links] "
            f"{runs['scenario4_links'][0]['status']} "
            f"links={runs['scenario4_links'][0]['links_status']} "
            f"matched_by={runs['scenario4_links'][0]['matched_by']} "
            f"matched_refs={runs['scenario4_links'][0]['n_matched_refs']}/"
            f"{runs['scenario4_links'][0]['n_parsed_refs']}"
        )

        print("[scenario5_failure_isolation] running...")
        runs["scenario5_failure_isolation"] = scenario5_failure_isolation(pdfs)
        print(
            "[scenario5_failure_isolation] "
            f"{runs['scenario5_failure_isolation'][0]['status']} "
            f"papers_ok={runs['scenario5_failure_isolation'][0]['papers_ok']} "
            f"failures={runs['scenario5_failure_isolation'][0]['failures_count']}"
        )

        print("[grobid_live] running...")
        grobid_summary, _ = grobid_live_probe(pdfs)
        print(
            "[grobid_live] "
            f"{grobid_summary['status']} "
            f"{grobid_summary.get('reason', grobid_summary.get('parser', ''))}"
        )

        print("[live_s2_attempt] running...")
        s2_summary, _ = live_s2_attempt()
        print(
            "[live_s2_attempt] "
            f"{s2_summary['status']} outcome={s2_summary['outcome']} "
            f"http_status={s2_summary.get('http_status')} "
            f"results={s2_summary.get('result_count')}"
        )

        print("[api_examples] running...")
        api_summary = api_examples(pdfs)
        print(
            "[api_examples] "
            f"{api_summary['status']} examples={api_summary['example_count']} "
            f"status_counts={api_summary['status_counts']}"
        )

        print("[openapi_summary] running...")
        openapi_result = openapi_summary()
        print(
            "[openapi_summary] "
            f"{openapi_result['status']} paths={openapi_result['path_count']} "
            f"matches_exported={openapi_result['exported_matches_app']}"
        )

        print("[pipeline_integration_evidence] running...")
        pipeline_summary = pipeline_integration_evidence(runs)
        print(
            "[pipeline_integration_evidence] "
            f"{pipeline_summary['status']} checks={pipeline_summary['checks_passed']} "
            f"live_grobid={pipeline_summary['live_grobid_scenario1_status']}"
        )

        live = load_settings()
        env_grobid_version: str | None = None
        probe_client = GrobidClient(
            base_url=live.grobid_url, timeout_s=2.0, max_retries=0
        )
        env_grobid_alive = bool(probe_client.is_alive())
        if env_grobid_alive:
            try:
                env_grobid_version = probe_client.version()
            except GrobidUnavailable:
                env_grobid_version = None

        scenario_summaries = {
            name: summary for name, (summary, _ev) in runs.items()
        }
        scenario_summaries["grobid_live"] = grobid_summary
        scenario_summaries["live_s2_attempt"] = s2_summary
        scenario_summaries["api_examples"] = api_summary
        scenario_summaries["openapi_summary"] = openapi_result
        scenario_summaries["pipeline_integration_evidence"] = pipeline_summary

        evidence_files = [
            "results/M2-070/scenario1_offline_search.json",
            "results/M2-070/scenario1_grobid_realpdfs.json",
            "results/M2-070/scenario2_upload_batch_embeddings.json",
            "results/M2-070/scenario3_grobid_fallback.json",
            "results/M2-070/scenario4_links.json",
            "results/M2-070/scenario5_failure_isolation.json",
            "results/M2-070/grobid_live.json",
            "results/M2-070/live_s2_attempt.json",
            "results/M2-063/api_examples.json",
            "results/M2-063/openapi_summary.json",
            "results/M2-062/pipeline_integration_evidence.json",
        ]
        for rel_path in evidence_files:
            assert (ROOT / rel_path).is_file(), f"missing evidence file: {rel_path}"

        demo_results = {
            "generated_at": _now_iso(),
            "script": "scripts/demo_m2.py",
            "python": platform.python_version(),
            "platform": platform.platform(),
            "environment": {
                "use_tf": os.environ.get("USE_TF"),
                "tf_cpp_min_log_level": os.environ.get("TF_CPP_MIN_LOG_LEVEL"),
                "grobid_url": live.grobid_url,
                "grobid_alive": env_grobid_alive,
                "grobid_version": env_grobid_version,
                "semantic_scholar_api_key_present": bool(live.s2_api_key),
                "embedding_model": live.embedding_model,
                "chunk_tokenizer": live.chunk_tokenizer,
            },
            "scenarios": scenario_summaries,
            "evidence_files": evidence_files,
            "limitations": [
                "Live unauthenticated Semantic Scholar search remains rate-limited (HTTP 429); "
                "scenario 1 search and scenario 4 graph calls are respx-mocked and the live "
                "attempt is recorded in live_s2_attempt.json.",
                "The optional M2-060 gap-engine bridge and M2-061 legacy converter are not "
                "implemented; /papers/{id}/analyze returns parse/status only and "
                "/api/v0/analyze returns a structured 501.",
                "M3 summarizers are not implemented; summary requests return structured 501.",
                "GROBID live checks require the local Docker container; if unavailable the "
                "GROBID scenarios are marked skipped with the reason recorded.",
            ],
        }
        demo_path = RESULTS_M2_070 / "demo_results.json"
        _write_json(demo_path, demo_results)
        print(f"[done] wrote {_rel(demo_path)}")
        print(f"[done] evidence files: {len(evidence_files)}")
        print("M2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
