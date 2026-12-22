"""M2 end-to-end integration tests (M2-070).

Scenarios covered:

1. Offline topic query -> dedup (3 arXiv rows + 1 weak-title duplicate) -> fetch
   PDFs (licence guard) -> batch parse/chunk -> analyze (parse/status only).
   Semantic Scholar and PDF URLs are mocked with ``respx``.
2. Live GROBID variants (``@pytest.mark.grobid``; skipped when GROBID/local
   corpus PDFs are unavailable): forced GROBID parse on the synthetic PDF and
   scenario 1 over the three real manifest PDFs from ``data/corpus_pdfs``.
3. Upload two valid PDFs + one invalid file -> parse -> analyze (200 parse/status
   and structured 501) -> batch with real MiniLM chunk embeddings -> cache hit,
   cosine query retrieval, timings, exports, health.
4. GROBID unreachable: ``auto`` falls back to PyMuPDF with status ``fallback``;
   forced ``grobid`` returns 422 ``PARSE_FAILED`` instead of silently falling back.
5. Related-paper links with a mocked Semantic Scholar graph: title resolution,
   references cross-check (``source="both"``, ``parsed_ref_id``), citations, and
   persisted ``GET /papers/{id}/links``.
6. Batch failure isolation: corrupt PDF, blank PDF, missing path and a
   licence-blocked remote record never abort a valid paper; ordering and
   progress callbacks stay deterministic; API batch reports unknown ids too.
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import time
from pathlib import Path
from urllib.parse import urlparse

# Must be set before sentence-transformers/transformers import torch/TF.
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import httpx
import numpy as np
import pytest
import respx
from fastapi.testclient import TestClient

from csmc07.analysis.embeddings import get_embedder, reset_embedders
from csmc07.api.main import create_app
from csmc07.config import Settings, load_settings
from csmc07.parsing import chunking as chunking_mod
from csmc07.parsing.grobid import GrobidClient
from csmc07.pipeline import BatchOptions, PaperInput, run_batch
from csmc07.schemas import PaperRecord, make_paper_id, utcnow
from csmc07.storage import Repo

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"
S2_BASE = "https://api.s2.test/graph/v1"
PDF_URL_PREFIX = "https://pdfs.example.test"

# (arxiv_id, title, year, authors): first three OK rows of m1/data/corpus_manifest.csv
# (titles/years copied from the manifest so the licence guard accepts them).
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


def _gen_module():
    spec = importlib.util.spec_from_file_location("make_test_pdfs", GEN)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def pdfs(tmp_path_factory):
    out = tmp_path_factory.mktemp("m2_e2e_pdfs")
    mod = _gen_module()
    mod.make_synthetic(out)
    mod.make_two_column(out)
    mod.make_blank(out)
    corrupt = out / "corrupt.pdf"
    corrupt.write_bytes(b"%PDF-1.4\nthis is not a valid pdf body\n")
    return {
        "synthetic": out / "synthetic_paper.pdf",
        "two_column": out / "two_column.pdf",
        "blank": out / "no_text.pdf",
        "corrupt": corrupt,
        "missing": out / "missing.pdf",
    }


def _settings(tmp_path: Path, **overrides) -> Settings:
    base = {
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


@contextlib.contextmanager
def _api(settings: Settings, **kwargs):
    repo = Repo(settings)
    app = create_app(settings=settings, repo=repo, **kwargs)
    try:
        with TestClient(app) as client:
            yield client, repo
    finally:
        repo.close()


def _wait_for_run(client: TestClient, run_id: str, timeout: float = 30.0) -> dict:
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
    # Weak-title duplicate of the first row: distinct S2 id (so a distinct
    # canonical key) but same normalised title, year and first-author surname.
    payloads.append(
        _s2_record(
            "s2-dup-1",
            "Disco-RAG: Discourse-Aware Retrieval Augmented Generation",
            year=2026,
            authors=["Maya Rao"],
        )
    )
    return payloads


def _mock_pdf_routes(mock: respx.MockRouter, contents: dict[str, bytes]):
    for arxiv, data in contents.items():
        mock.get(f"{PDF_URL_PREFIX}/{arxiv}.pdf").mock(
            return_value=httpx.Response(
                200, content=data, headers={"Content-Type": "application/pdf"}
            )
        )


def _upload_valid(client: TestClient, pdf_path: Path) -> str:
    resp = client.post(
        "/papers/upload",
        files=[("files[]", (pdf_path.name, pdf_path.read_bytes(), "application/pdf"))],
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body) == 1 and body[0]["ok"] is True, body
    return body[0]["paper_id"]


def _grobid_alive(settings: Settings) -> bool:
    try:
        return bool(
            GrobidClient(
                base_url=settings.grobid_url, timeout_s=2.0, max_retries=0
            ).is_alive()
        )
    except Exception:
        return False


def _live_grobid_settings(tmp_path: Path, **overrides) -> Settings:
    live = load_settings()
    base = {
        "grobid_url": live.grobid_url,
        "grobid_timeout_s": max(60, int(live.grobid_timeout_s)),
    }
    base.update(overrides)
    return _settings(tmp_path, **base)


# ---------------------------------------------------------------------------
# Scenario 1 (offline): mocked S2 search -> dedup -> fetch -> parse -> analyze
# ---------------------------------------------------------------------------


@respx.mock
def test_scenario1_offline_search_dedup_fetch_parse_analyze(tmp_path: Path, pdfs):
    s = _settings(tmp_path, semantic_scholar_base_url=S2_BASE)
    synthetic = pdfs["synthetic"].read_bytes()
    respx.get(f"{S2_BASE}/paper/search").mock(
        return_value=httpx.Response(
            200, json={"total": 4, "data": _manifest_search_payloads()}
        )
    )
    _mock_pdf_routes(respx, {row[0]: synthetic for row in MANIFEST_ROWS})

    with _api(s, grobid_check=lambda _s: False) as (client, repo):
        search = client.post(
            "/search",
            json={"query": "research gaps in scientific summarization", "limit": 10},
        )
        assert search.status_code == 200, search.text
        body = search.json()
        assert body["errors"] == []
        assert len(body["results"]) == 3

        ordered_ids = [make_paper_id(f"arxiv:{row[0]}") for row in MANIFEST_ROWS]
        assert {r["paper_id"] for r in body["results"]} == set(ordered_ids)
        duplicate_id = make_paper_id("s2:s2-dup-1")
        merged = next(r for r in body["results"] if r["paper_id"] == ordered_ids[0])
        assert duplicate_id in merged["merged_from"]
        assert merged["arxiv_id"] == "2601.04377"
        assert merged["pdf_url"] == f"{PDF_URL_PREFIX}/2601.04377.pdf"
        assert repo.table_counts()["merge_events"] == 1
        assert all(repo.get_paper(pid) is not None for pid in ordered_ids)

        for pid in ordered_ids:
            fetched = client.post("/papers/fetch-pdf", json={"paper_id": pid})
            assert fetched.status_code == 200, fetched.text
            payload = fetched.json()
            assert payload["ok"] is True, payload
            assert payload["paper_id"] == pid
            assert payload["sha256"]
            assert Path(payload["path"]).is_file()
            assert repo.get_pdf(pid) is not None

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
        run_id = queued.json()["run_id"]
        run = _wait_for_run(client, run_id)
        assert run["status"] == "completed" and run["error"] is None
        result = run["result"]
        assert result["run_id"] == run_id
        assert [p["paper"]["paper_id"] for p in result["papers"]] == ordered_ids
        assert result["failures"] == {}
        for analysis in result["papers"]:
            assert analysis["parsed_status"]["name"] == "pymupdf"
            assert analysis["parsed_status"]["status"] == "ok"
            assert analysis["gap_analysis"] is None
            assert analysis["summaries"] == []
            pid = analysis["paper"]["paper_id"]
            assert analysis["paper"]["provider"] == "parsed"
            assert analysis["paper"]["arxiv_id"]
            assert analysis["paper"]["pdf_url"]
            chunks = repo.get_chunks(pid)
            assert chunks
            assert all(c.tokenizer == s.chunk_tokenizer for c in chunks)
            assert all(c.token_count <= s.chunk_max_tokens for c in chunks)
            parsed = repo.get_parsed(pid)
            assert parsed is not None and parsed.parser.name == "pymupdf"
            assert len(repo.get_analyses(pid)) == 1
        stages = {t.stage for t in repo.get_timings(run_id=run_id)}
        assert {"ingest", "parse", "chunk"} <= stages

        # Analyze endpoint: parse/status only; summaries and gap engine are
        # explicitly unavailable rather than fabricated.
        pid = ordered_ids[0]
        analyzed = client.post(f"/papers/{pid}/analyze", json={})
        assert analyzed.status_code == 200, analyzed.text
        analysis_body = analyzed.json()
        assert analysis_body["gap_analysis"] is None
        assert analysis_body["summaries"] == []
        assert any(
            "GAP_ANALYSIS_UNAVAILABLE" in e for e in analysis_body["errors"]
        )
        summaries = client.post(
            f"/papers/{pid}/analyze", json={"summarizers": ["bart"]}
        )
        assert summaries.status_code == 501
        assert summaries.json()["error"]["code"] == "SUMMARIZERS_NOT_IMPLEMENTED"
        assert summaries.json()["error"]["paper_id"] == pid


# ---------------------------------------------------------------------------
# Scenario 2: upload 2 valid + 1 invalid, real MiniLM embeddings, exports
# ---------------------------------------------------------------------------


def test_scenario2_upload_parse_embed_retrieve_exports(tmp_path: Path, pdfs):
    reset_embedders()
    chunking_mod.reset_tokenizers()
    s = _settings(tmp_path, s2_api_key="demo-secret-key")
    try:
        with _api(s, grobid_check=lambda _s: False) as (client, repo):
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
                # The synthetic PDF has a detectable title heading; the
                # two_column fixture is only a reading-order fixture with no
                # title heading, so its parsed title falls back to the
                # stored paper_id (the stored filename).
                assert pbody["metadata"]["title"]
                if idx == 0:
                    assert "synthetic" in pbody["metadata"]["title"].lower()
                else:
                    assert pbody["metadata"]["title"] == pid
                assert pbody["sections"]

                analyzed = client.post(f"/papers/{pid}/analyze", json={})
                assert analyzed.status_code == 200, analyzed.text
                abody = analyzed.json()
                assert abody["gap_analysis"] is None
                assert abody["summaries"] == []
                assert any(
                    "GAP_ANALYSIS_UNAVAILABLE" in e for e in abody["errors"]
                )

            summarizer = client.post(
                f"/papers/{valid_ids[0]}/analyze",
                json={"summarizers": ["bart"]},
            )
            assert summarizer.status_code == 501
            assert (
                summarizer.json()["error"]["code"]
                == "SUMMARIZERS_NOT_IMPLEMENTED"
            )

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
            legacy_error = legacy.json()["error"]
            assert legacy_error["code"] == "LEGACY_ANALYZER_UNAVAILABLE"
            assert repo.get_paper(legacy_error["paper_id"]) is not None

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
            run_id = queued.json()["run_id"]
            run = _wait_for_run(client, run_id, timeout=120.0)
            assert run["status"] == "completed", run
            result = run["result"]
            assert [p["paper"]["paper_id"] for p in result["papers"]] == valid_ids
            assert result["failures"] == {}
            assert result["config_snapshot"]["settings"]["s2_api_key"] == "***"

            model = s.embedding_model
            all_chunks: list[tuple[str, object, np.ndarray]] = []
            for pid in valid_ids:
                chunks = repo.get_chunks(pid)
                assert chunks
                assert all(c.tokenizer == s.chunk_tokenizer for c in chunks)
                assert all(c.token_count <= s.chunk_max_tokens for c in chunks)
                stored = dict(repo.get_chunk_embeddings(pid, model))
                assert len(stored) == len(chunks)
                for chunk in chunks:
                    assert chunk.chunk_id in stored
                    vector = stored[chunk.chunk_id]
                    assert vector.shape == (384,)
                    assert np.all(np.isfinite(vector))
                    assert abs(float(np.linalg.norm(vector)) - 1.0) < 1e-3
                    all_chunks.append((pid, chunk, vector))

            assert all_chunks
            # Text cache keyed by (sha1(text), model) is populated.
            first_pid, first_chunk, first_vector = all_chunks[0]
            cached = repo.get_embedding(first_chunk.text, model)
            assert cached is not None
            assert np.allclose(cached, first_vector)

            # Query retrieval over persisted chunk embeddings by cosine similarity.
            service = get_embedder(model, settings=s, repo=repo)
            query = (
                "limitation of our approach is the small dataset size and the "
                "missing human evaluation"
            )
            qvec = service.embed([query])[0]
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

            # Cache hit returns the identical vector.
            again = service.embed([top_chunk.text])[0]
            cached_top = repo.get_embedding(top_chunk.text, model)
            assert cached_top is not None
            assert np.allclose(again, cached_top)

            timings = repo.get_timings(run_id=run_id)
            stages = {t.stage for t in timings}
            assert {"ingest", "parse", "chunk", "other"} <= stages
            embedding_timings = [
                t for t in timings if t.stage == "other" and t.model == model
            ]
            assert len(embedding_timings) == len(valid_ids)
            chunk_timings = [t for t in timings if t.stage == "chunk"]
            assert len(chunk_timings) == len(valid_ids)

            health = client.get("/health")
            assert health.status_code == 200
            hbody = health.json()
            assert hbody["status"] == "ok"
            assert hbody["grobid"] is False
            assert model in hbody["models_loaded"]

            export_json = client.get(f"/batch/{run_id}/export?format=json")
            assert export_json.status_code == 200
            assert "demo-secret-key" not in export_json.text
            exported = json.loads(export_json.text)
            assert exported["run_id"] == run_id
            assert [p["paper"]["paper_id"] for p in exported["papers"]] == valid_ids

            export_md = client.get(f"/batch/{run_id}/export?format=md")
            assert export_md.status_code == 200
            assert f"Batch Report — {run_id}" in export_md.text
            assert valid_ids[0] in export_md.text

            bad_format = client.get(f"/batch/{run_id}/export?format=pdf")
            assert bad_format.status_code == 400
            assert bad_format.json()["error"]["code"] == "INVALID_FORMAT"
            assert (
                client.get(f"/papers/{valid_ids[0]}/links").status_code == 404
            )
    finally:
        reset_embedders()
        chunking_mod.reset_tokenizers()


# ---------------------------------------------------------------------------
# Scenario 3: GROBID unreachable -> deterministic fallback
# ---------------------------------------------------------------------------


def test_scenario3_grobid_down_auto_fallback_and_forced_grobid_fails(
    tmp_path: Path, pdfs
):
    s = _settings(
        tmp_path, grobid_url="http://127.0.0.1:9", grobid_timeout_s=1
    )
    # No grobid_check injection: /health must probe the configured (down) URL.
    with _api(s) as (client, repo):
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["grobid"] is False

        pid = _upload_valid(client, pdfs["synthetic"])
        parsed = client.post(
            f"/papers/{pid}/parse", json={"parser": "auto", "force": True}
        )
        assert parsed.status_code == 200, parsed.text
        body = parsed.json()
        assert body["parser"]["name"] == "pymupdf"
        assert body["parser"]["status"] == "fallback"
        assert body["parser"]["fallback_from"] == "grobid"
        assert body["parser"]["errors"]
        assert body["metadata"]["provider"] == "parsed"
        assert body["metadata"]["title"]
        assert len(body["sections"]) >= 2
        assert body["full_text"]

        # Forced GROBID must not silently fall back: it fails and reports 422.
        forced = client.post(
            f"/papers/{pid}/parse", json={"parser": "grobid", "force": True}
        )
        assert forced.status_code == 422, forced.text
        err = forced.json()["error"]
        assert err["code"] == "PARSE_FAILED"
        assert err["paper_id"] == pid
        assert "GROBID" in err["message"].upper() or "UNAVAILABLE" in err[
            "message"
        ].upper()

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
        run = _wait_for_run(client, queued.json()["run_id"])
        assert run["status"] == "completed", run
        result = run["result"]
        assert result["failures"] == {}
        analysis = result["papers"][0]
        assert analysis["parsed_status"]["name"] == "pymupdf"
        assert analysis["parsed_status"]["status"] == "fallback"
        assert analysis["parsed_status"]["fallback_from"] == "grobid"
        assert repo.get_chunks(pid)
        stored = repo.get_parsed(pid)
        assert stored is not None and stored.parser.status == "fallback"


# ---------------------------------------------------------------------------
# Scenario 4: related-paper links via mocked Semantic Scholar graph
# ---------------------------------------------------------------------------


@respx.mock
def test_scenario4_links_resolve_crosscheck_and_persist(tmp_path: Path, pdfs):
    s = _settings(tmp_path, semantic_scholar_base_url=S2_BASE)
    search_route = respx.get(f"{S2_BASE}/paper/search").mock(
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
    references_route = respx.get(f"{S2_BASE}/paper/s2-root/references").mock(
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
                        "contexts": ["Recent work studies abstractive summarization [1]."],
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
    citations_route = respx.get(f"{S2_BASE}/paper/s2-root/citations").mock(
        return_value=httpx.Response(200, json={"total": 0, "data": []})
    )

    with _api(s, grobid_check=lambda _s: False) as (client, repo):
        pid = _upload_valid(client, pdfs["synthetic"])
        parsed = client.post(
            f"/papers/{pid}/parse", json={"parser": "pymupdf", "force": True}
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
        run = _wait_for_run(client, queued.json()["run_id"])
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
        assert links["citations"] == []
        assert links["errors"] == []
        assert len(links["references"]) == 2
        by_title = {r["record"]["title"]: r for r in links["references"]}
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


# ---------------------------------------------------------------------------
# Scenario 5: failure isolation (pipeline + API batch)
# ---------------------------------------------------------------------------


def test_scenario5_failure_isolation_batch(tmp_path: Path, pdfs):
    s = _settings(
        tmp_path, grobid_url="http://127.0.0.1:9", grobid_timeout_s=1
    )
    repo = Repo(s)
    success_pid = ""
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
        success_pid = result.papers[0].paper.paper_id
        assert result.papers[0].paper.provider == "parsed"
        assert repo.get_chunks(success_pid)
        assert len(result.failures) == 4

        # deterministic ordering + progress callback over all 5 inputs
        assert [p[0] for p in progress] == [1, 2, 3, 4, 5]
        assert all(p[1] == 5 for p in progress)
        assert [p[3] for p in progress] == [
            "ok",
            "failed",
            "failed",
            "failed",
            "failed",
        ]
        failure_values = list(result.failures.values())
        assert any(v in {"CORRUPT", "NOT_PDF"} for v in failure_values)
        assert any("NO_TEXT_LAYER" in v for v in failure_values)
        assert any(v == "NOT_FOUND" for v in failure_values)
        assert result.failures[blocked.paper_id] == "LICENCE_BLOCKED"
        assert len([k for k in result.failures if k.startswith("input:")]) == 1
        assert repo.get_run(result.run_id)["status"] == "completed"
        assert repo.get_parsed(success_pid) is not None
        assert len(repo.get_analyses(success_pid)) == 1
    finally:
        repo.close()

    # API batch: valid paper still succeeds when another id is unknown.
    with _api(s, grobid_check=lambda _s: False) as (client, repo2):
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
        run = _wait_for_run(client, queued.json()["run_id"])
        assert run["status"] == "completed", run
        payload = run["result"]
        assert [p["paper"]["paper_id"] for p in payload["papers"]] == [success_pid]
        assert payload["failures"] == {missing_id: "PAPER_NOT_FOUND"}
        assert repo2.get_run(run["run_id"])["status"] == "completed"


# ---------------------------------------------------------------------------
# Live GROBID variants (marked grobid; skip when service/PDFs unavailable)
# ---------------------------------------------------------------------------


@pytest.mark.grobid
def test_grobid_live_forced_parse_and_chunk(tmp_path: Path, pdfs):
    s = _live_grobid_settings(tmp_path)
    if not _grobid_alive(s):
        pytest.skip("GROBID service not running at configured URL")
    with _api(s, grobid_check=lambda _s: True) as (client, repo):
        pid = _upload_valid(client, pdfs["synthetic"])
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
        assert run["result"]["failures"] == {}
        assert run["result"]["papers"][0]["parsed_status"]["name"] == "grobid"
        assert repo.get_chunks(pid)


@pytest.mark.grobid
def test_scenario1_live_grobid_real_manifest_pdfs(tmp_path: Path, pdfs):
    s = _live_grobid_settings(tmp_path, semantic_scholar_base_url=S2_BASE)
    if not _grobid_alive(s):
        pytest.skip("GROBID service not running at configured URL")
    real_pdfs = {
        arxiv: ROOT / "data" / "corpus_pdfs" / f"{arxiv}.pdf"
        for arxiv, *_ in MANIFEST_ROWS
    }
    missing = [str(p) for p in real_pdfs.values() if not p.is_file()]
    if missing:
        pytest.skip(
            "local corpus PDFs not present (run m1/scripts/fetch_corpus_pdfs.py): "
            + ", ".join(missing)
        )

    grobid_parts = urlparse(s.grobid_url)
    grobid_host = grobid_parts.hostname or "localhost"
    grobid_port = grobid_parts.port or (443 if grobid_parts.scheme == "https" else 80)
    with respx.mock(assert_all_called=False) as mock:
        # Let live GROBID traffic through while S2 and PDF URLs stay mocked.
        mock.route(host=grobid_host, port=grobid_port).pass_through()
        mock.get(f"{S2_BASE}/paper/search").mock(
            return_value=httpx.Response(
                200, json={"total": 4, "data": _manifest_search_payloads()}
            )
        )
        _mock_pdf_routes(
            mock, {arxiv: path.read_bytes() for arxiv, path in real_pdfs.items()}
        )
        with _api(s, grobid_check=lambda _s: True) as (client, repo):
            search = client.post(
                "/search",
                json={"query": "research gaps in scientific summarization", "limit": 10},
            )
            assert search.status_code == 200, search.text
            assert len(search.json()["results"]) == 3

            ordered_ids = [make_paper_id(f"arxiv:{row[0]}") for row in MANIFEST_ROWS]
            for pid in ordered_ids:
                fetched = client.post("/papers/fetch-pdf", json={"paper_id": pid})
                assert fetched.status_code == 200, fetched.text
                assert fetched.json()["ok"] is True, fetched.text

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
            run_id = queued.json()["run_id"]
            run = _wait_for_run(client, run_id, timeout=240.0)
            assert run["status"] == "completed", run
            result = run["result"]
            assert [p["paper"]["paper_id"] for p in result["papers"]] == ordered_ids
            assert result["failures"] == {}
            for analysis in result["papers"]:
                assert analysis["parsed_status"]["name"] == "grobid"
                assert analysis["parsed_status"]["status"] == "ok"
                pid = analysis["paper"]["paper_id"]
                parsed = repo.get_parsed(pid)
                assert parsed is not None and parsed.parser.name == "grobid"
                assert parsed.metadata.title
                assert len(parsed.sections) >= 3
                assert len(parsed.references) >= 1
                assert parsed.full_text
                assert repo.get_chunks(pid)
            stages = {t.stage for t in repo.get_timings(run_id=run_id)}
            assert {"ingest", "parse", "chunk"} <= stages
