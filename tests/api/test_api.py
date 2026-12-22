"""TestClient coverage for the M2 API routes (M2-063)."""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from csmc07.analysis.embeddings import reset_embedders
from csmc07.api.main import create_app
from csmc07.config import Settings
from csmc07.ingestion.validate import ingest_pdf
from csmc07.retrieval.base import ProviderError
from csmc07.schemas import (
    IngestResult,
    PaperLinks,
    PaperRecord,
    make_paper_id,
    utcnow,
)
from csmc07.storage import Repo

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"


def _gen_module():
    spec = importlib.util.spec_from_file_location("make_test_pdfs", GEN)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def pdf_bytes(tmp_path_factory) -> tuple[bytes, bytes]:
    out = tmp_path_factory.mktemp("api_pdfs")
    mod = _gen_module()
    mod.make_synthetic(out)
    mod.make_blank(out)
    return (
        (out / "synthetic_paper.pdf").read_bytes(),
        (out / "no_text.pdf").read_bytes(),
    )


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
        }
    }
    base.update(overrides)
    return Settings(**base)


@pytest.fixture()
def api(tmp_path: Path):
    s = _settings(tmp_path)
    repo = Repo(s)
    app = create_app(settings=s, repo=repo, grobid_check=lambda _s: False)
    with TestClient(app) as client:
        yield client, s, repo
    repo.close()


def _upload(client: TestClient, data: bytes, name: str = "synthetic_paper.pdf", field: str = "files[]"):
    resp = client.post(
        "/papers/upload",
        files=[(field, (name, data, "application/pdf"))],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


class FakeSearchProvider:
    def __init__(self, records=None, *, error: Exception | None = None, errors: list[str] | None = None):
        self.records = list(records or [])
        self.error = error
        self.last_errors = list(errors or [])
        self.calls: list[dict] = []

    def search(self, query, limit=20, year_min=None, year_max=None, **kwargs):
        self.calls.append(
            {"query": query, "limit": limit, "year_min": year_min, "year_max": year_max}
        )
        if self.error is not None:
            raise self.error
        return self.records[:limit]


def _record(key: str, title: str = "Paper", **extra) -> PaperRecord:
    payload = {
        "paper_id": make_paper_id(key),
        "title": title,
        "provider": "semantic_scholar",
        "retrieved_at": utcnow(),
    }
    payload.update(extra)
    return PaperRecord(**payload)


# ---------- health & envelopes ----------


def test_health_and_models_loaded(tmp_path: Path):
    reset_embedders()
    try:
        s = _settings(tmp_path)
        repo = Repo(s)
        app = create_app(settings=s, repo=repo, grobid_check=lambda _s: True)
        with TestClient(app) as client:
            resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "grobid": True, "models_loaded": []}
        repo.close()
    finally:
        reset_embedders()


def test_health_grobid_down_still_reports(api):
    client, _, _ = api
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["grobid"] is False


def test_error_envelope_for_unknown_route_and_method(api):
    client, _, _ = api
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404
    body = resp.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "NOT_FOUND"
    assert isinstance(body["error"]["message"], str)

    resp = client.delete("/health")
    assert resp.status_code == 405
    assert resp.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_cors_headers_for_configured_origin(api):
    client, _, _ = api
    resp = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    denied = client.options(
        "/health",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert denied.headers.get("access-control-allow-origin") is None


def test_openapi_document_lists_all_contract_paths(api):
    client, _, _ = api
    schema = client.get("/openapi.json").json()
    paths = set(schema["paths"])
    assert {
        "/health",
        "/papers/upload",
        "/search",
        "/papers/fetch-pdf",
        "/papers/{paper_id}/parse",
        "/papers/{paper_id}/analyze",
        "/papers/{paper_id}/links",
        "/batch",
        "/batch/{run_id}",
        "/batch/{run_id}/export",
        "/api/v0/analyze",
    } <= paths
    docs = client.get("/docs")
    assert docs.status_code == 200


# ---------- upload ----------


def test_upload_valid_pdf_persists_paper_and_pdf(api, pdf_bytes):
    client, _, repo = api
    synthetic, _ = pdf_bytes
    results = _upload(client, synthetic)
    assert len(results) == 1
    result = results[0]
    assert result["ok"] is True and result["error"] is None
    assert result["page_count"] == 2
    pid = result["paper_id"]
    assert repo.get_paper(pid).provider == "upload"
    stored = repo.get_pdf(pid)
    assert stored is not None and Path(stored["path"]).is_file()
    # compatibility alias field ``files`` is accepted too
    results2 = _upload(client, synthetic, field="files")
    assert results2[0]["paper_id"] == pid
    assert repo.table_counts()["pdf_files"] == 1


def test_upload_invalid_file_returns_per_file_error(api):
    client, _, _ = api
    resp = client.post(
        "/papers/upload",
        files=[
            ("files[]", ("notes.txt", b"plain text, not a pdf", "text/plain")),
            ("files[]", ("empty.pdf", b"", "application/pdf")),
        ],
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert len(payload) == 2
    assert payload[0]["ok"] is False and payload[0]["error"] == "NOT_PDF"
    assert payload[1]["ok"] is False and payload[1]["error"] == "NOT_PDF"
    assert all("paper_id" in item for item in payload)


def test_upload_without_files_returns_envelope(api):
    client, _, _ = api
    resp = client.post("/papers/upload")
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "NO_FILES"


def test_upload_too_large_is_reported_per_file(tmp_path: Path, pdf_bytes):
    synthetic, _ = pdf_bytes
    s = _settings(tmp_path, max_pdf_mb=0.001)
    repo = Repo(s)
    app = create_app(settings=s, repo=repo, grobid_check=lambda _s: False)
    with TestClient(app) as client:
        resp = client.post(
            "/papers/upload",
            files=[("files[]", ("synthetic_paper.pdf", synthetic, "application/pdf"))],
        )
    assert resp.status_code == 200
    assert resp.json()[0]["ok"] is False
    assert resp.json()[0]["error"] == "TOO_LARGE"
    repo.close()


# ---------- search ----------


def test_search_dedups_persists_and_forwards_filters(api):
    client, _, repo = api
    duplicate_a = _record("s2:a", "Same Paper", doi="10.1000/same", year=2024)
    duplicate_b = _record("s2:b", "Same Paper", doi="10.1000/same", year=2024)
    other = _record("s2:c", "Other Paper", doi="10.1000/other", year=2023)
    provider = FakeSearchProvider([duplicate_a, duplicate_b, other], errors=["partial warning"])
    client.app.state.search_provider_factory = lambda _s: provider
    resp = client.post("/search", json={"query": "graphs", "limit": 5, "year_min": 2020})
    assert resp.status_code == 200
    body = resp.json()
    assert provider.calls == [{"query": "graphs", "limit": 5, "year_min": 2020, "year_max": None}]
    assert len(body["results"]) == 2
    assert all(r["provider"] == "semantic_scholar" for r in body["results"])
    assert body["errors"] == ["partial warning"]
    kept = {r["paper_id"] for r in body["results"]}
    assert all(repo.get_paper(pid) is not None for pid in kept)
    assert repo.table_counts()["merge_events"] == 1


def test_search_provider_failure_returns_502_envelope(api):
    client, _, _ = api
    provider = FakeSearchProvider(error=ProviderError("upstream down", provider="semantic_scholar", status_code=503))
    client.app.state.search_provider_factory = lambda _s: provider
    resp = client.post("/search", json={"query": "anything"})
    assert resp.status_code == 502
    body = resp.json()
    assert body["error"]["code"] == "PROVIDER_ERROR"
    assert "upstream down" in body["error"]["message"]


def test_search_validation_errors_use_envelope(api):
    client, _, _ = api
    for payload in (
        {"query": "", "limit": 5},
        {"query": "ok", "limit": 51},
        {"query": "ok", "limit": 0},
        {"query": "ok", "year_min": 2024, "year_max": 2020},
    ):
        resp = client.post("/search", json=payload)
        assert resp.status_code == 422, payload
        assert set(resp.json()) == {"error"}
        assert resp.json()["error"]["code"] in {"VALIDATION_ERROR", "INVALID_YEAR_RANGE"}


# ---------- fetch-pdf ----------


def test_fetch_pdf_success_licence_block_and_missing_url(api, pdf_bytes):
    client, s, repo = api
    synthetic, _ = pdf_bytes
    missing = _record("fetch:none", "No URL", pdf_url=None)
    repo.upsert_paper(missing)
    resp = client.post("/papers/fetch-pdf", json={"paper_id": missing.paper_id})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "NO_PDF_URL"

    unknown = client.post("/papers/fetch-pdf", json={"paper_id": "p_ffffffffffff"})
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "PAPER_NOT_FOUND"

    blocked = _record("fetch:blocked", "Blocked", pdf_url="https://example.test/blocked.pdf")
    repo.upsert_paper(blocked)
    calls: list[str] = []

    def blocked_fetch(record, settings):
        calls.append(record.paper_id)
        return IngestResult(
            paper_id=record.paper_id,
            sha256="",
            path="",
            size_bytes=0,
            page_count=0,
            ok=False,
            error="LICENCE_BLOCKED",
        )

    client.app.state.fetch_pdf_fn = blocked_fetch
    resp = client.post("/papers/fetch-pdf", json={"paper_id": blocked.paper_id})
    assert resp.status_code == 200
    assert resp.json()["ok"] is False and resp.json()["error"] == "LICENCE_BLOCKED"
    assert calls == [blocked.paper_id]
    assert repo.get_pdf(blocked.paper_id) is None

    allowed = _record("fetch:allowed", "Allowed", pdf_url="https://example.test/allowed.pdf")
    repo.upsert_paper(allowed)

    def allowed_fetch(record, settings):
        result = ingest_pdf(synthetic, filename="allowed.pdf", settings=settings)
        assert result.ok
        return result  # content-addressed id; route links it to record.paper_id

    client.app.state.fetch_pdf_fn = allowed_fetch
    resp = client.post("/papers/fetch-pdf", json={"paper_id": allowed.paper_id})
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True and body["paper_id"] == allowed.paper_id
    assert Path(body["path"]).is_file()
    assert repo.get_pdf(allowed.paper_id) is not None


# ---------- parse / analyze / links ----------


def test_parse_persists_parsed_paper_and_handles_errors(api, pdf_bytes):
    client, _, repo = api
    synthetic, blank = pdf_bytes
    pid = _upload(client, synthetic)[0]["paper_id"]

    resp = client.post(f"/papers/{pid}/parse", json={"parser": "pymupdf"})
    assert resp.status_code == 200
    parsed = resp.json()
    assert parsed["paper_id"] == pid
    assert parsed["parser"]["name"] == "pymupdf"
    assert parsed["parser"]["status"] == "ok"
    assert parsed["metadata"]["provider"] == "parsed"
    assert parsed["metadata"]["title"]
    assert len(parsed["sections"]) >= 2
    assert repo.get_parsed(pid) == repo.get_parsed(pid, "pymupdf")
    assert repo.get_paper(pid).title == parsed["metadata"]["title"]

    # optional body defaults to auto; force cached pymupdf result explicit
    unknown = client.post("/papers/p_ffffffffffff/parse", json={"parser": "pymupdf"})
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "PAPER_NOT_FOUND"

    bad_parser = client.post(f"/papers/{pid}/parse", json={"parser": "magic"})
    assert bad_parser.status_code == 422
    assert bad_parser.json()["error"]["code"] == "VALIDATION_ERROR"

    blank_pid = _upload(client, blank, name="no_text.pdf")[0]["paper_id"]
    blank_resp = client.post(f"/papers/{blank_pid}/parse", json={"parser": "pymupdf"})
    assert blank_resp.status_code == 422
    err = blank_resp.json()["error"]
    assert err["code"] == "PARSE_FAILED" and err["paper_id"] == blank_pid
    assert "NO_TEXT_LAYER" in err["message"]

    no_pdf = _record("parse:no-pdf", "No PDF")
    repo.upsert_paper(no_pdf)
    no_pdf_resp = client.post(f"/papers/{no_pdf.paper_id}/parse", json={"parser": "pymupdf"})
    assert no_pdf_resp.status_code == 404
    assert no_pdf_resp.json()["error"]["code"] == "PDF_NOT_FOUND"


def test_analyze_parse_status_only_and_structured_501(api, pdf_bytes):
    client, s, repo = api
    synthetic, _ = pdf_bytes
    pid = _upload(client, synthetic)[0]["paper_id"]

    not_parsed = client.post(f"/papers/{pid}/analyze", json={})
    assert not_parsed.status_code == 404
    assert not_parsed.json()["error"]["code"] == "PARSED_PAPER_NOT_FOUND"
    assert client.post("/papers/p_ffffffffffff/analyze", json={}).status_code == 404

    assert client.post(f"/papers/{pid}/parse", json={"parser": "pymupdf"}).status_code == 200
    resp = client.post(f"/papers/{pid}/analyze", json={})
    assert resp.status_code == 200
    body = resp.json()
    assert body["gap_analysis"] is None
    assert body["summaries"] == []
    assert body["parsed_status"]["name"] == "pymupdf"
    assert any("GAP_ANALYSIS_UNAVAILABLE" in e for e in body["errors"])
    assert len(repo.get_analyses(pid)) == 1

    no_body = client.post(f"/papers/{pid}/analyze")
    assert no_body.status_code == 200

    summaries = client.post(f"/papers/{pid}/analyze", json={"summarizers": ["bart"]})
    assert summaries.status_code == 501
    assert summaries.json()["error"]["code"] == "SUMMARIZERS_NOT_IMPLEMENTED"
    assert summaries.json()["error"]["paper_id"] == pid


def test_analyze_disabled_bridge_with_run_gap_engine_true_returns_501(tmp_path: Path, pdf_bytes):
    synthetic, _ = pdf_bytes
    s = _settings(tmp_path, run_gap_engine=True)
    repo = Repo(s)
    app = create_app(settings=s, repo=repo, grobid_check=lambda _s: False)
    with TestClient(app) as client:
        pid = _upload(client, synthetic)[0]["paper_id"]
        assert client.post(f"/papers/{pid}/parse", json={"parser": "pymupdf"}).status_code == 200
        resp = client.post(f"/papers/{pid}/analyze", json={})
        assert resp.status_code == 501
        assert resp.json()["error"]["code"] == "GAP_ENGINE_NOT_IMPLEMENTED"
    repo.close()


def test_links_endpoint_returns_persisted_links(api, pdf_bytes):
    client, _, repo = api
    synthetic, _ = pdf_bytes
    pid = _upload(client, synthetic)[0]["paper_id"]
    assert client.post(f"/papers/{pid}/parse", json={"parser": "pymupdf"}).status_code == 200
    resp = client.get(f"/papers/{pid}/links")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "LINKS_NOT_FOUND"

    links = PaperLinks(
        paper_id=pid,
        s2_paper_id="s2-1",
        status="UNRESOLVED",
        matched_by="none",
        retrieved_at=utcnow(),
    )
    repo.save_links(links)
    resp = client.get(f"/papers/{pid}/links")
    assert resp.status_code == 200
    assert resp.json()["paper_id"] == pid and resp.json()["status"] == "UNRESOLVED"
    assert client.get("/papers/p_ffffffffffff/links").status_code == 404


# ---------- batch ----------


def test_batch_background_success_failure_export_and_validation(api, pdf_bytes):
    client, _, repo = api
    synthetic, _ = pdf_bytes
    pid = _upload(client, synthetic)[0]["paper_id"]
    missing = "p_ffffffffffff"

    resp = client.post(
        "/batch",
        json={
            "paper_ids": [pid, missing],
            "options": {"prefer_parser": "pymupdf", "force_parse": True, "chunk": False},
        },
    )
    assert resp.status_code == 202, resp.text
    run_id = resp.json()["run_id"]
    assert "error" not in resp.json()

    run_resp = client.get(f"/batch/{run_id}")
    assert run_resp.status_code == 200
    run = run_resp.json()
    assert run["status"] == "completed"
    assert run["error"] is None
    result = run["result"]
    assert result["run_id"] == run_id
    assert [p["paper"]["paper_id"] for p in result["papers"]] == [pid]
    assert result["failures"][missing] == "PAPER_NOT_FOUND"
    assert repo.get_run(run_id)["status"] == "completed"
    assert repo.get_timings(run_id=run_id)

    export_json = client.get(f"/batch/{run_id}/export?format=json")
    assert export_json.status_code == 200
    assert "batch_" in export_json.headers["content-disposition"]
    assert export_json.headers["content-disposition"].endswith('.json"')
    payload = json.loads(export_json.text)
    assert payload["run_id"] == run_id
    assert payload["failures"][missing] == "PAPER_NOT_FOUND"

    export_md = client.get(f"/batch/{run_id}/export?format=md")
    assert export_md.status_code == 200
    assert export_md.headers["content-disposition"].endswith('.md"')
    assert f"Batch Report — {run_id}" in export_md.text
    assert "PAPER_NOT_FOUND" in export_md.text

    assert client.get(f"/batch/{run_id}/export?format=pdf").status_code == 400
    assert client.get(f"/batch/{run_id}/export?format=pdf").json()["error"]["code"] == "INVALID_FORMAT"
    assert client.get("/batch/nope").status_code == 404
    assert client.get("/batch/nope/export").status_code == 404

    # Invalid/unsupported options are rejected before queuing.
    bad_worker = client.post(
        "/batch",
        json={"paper_ids": [pid], "options": {"max_workers": 0, "chunk": False}},
    )
    assert bad_worker.status_code == 422
    assert bad_worker.json()["error"]["code"] == "INVALID_OPTIONS"

    unknown_option = client.post(
        "/batch",
        json={"paper_ids": [pid], "options": {"not_a_real_option": 1}},
    )
    assert unknown_option.status_code == 422
    assert unknown_option.json()["error"]["code"] == "INVALID_OPTIONS"

    gap = client.post(
        "/batch",
        json={"paper_ids": [pid], "options": {"run_gap_engine": True, "chunk": False}},
    )
    assert gap.status_code == 501
    assert gap.json()["error"]["code"] == "GAP_ENGINE_NOT_IMPLEMENTED"

    summaries = client.post(
        "/batch",
        json={"paper_ids": [pid], "options": {"summarizers": ["bart"], "chunk": False}},
    )
    assert summaries.status_code == 501
    assert summaries.json()["error"]["code"] == "SUMMARIZERS_NOT_IMPLEMENTED"

    empty = client.post("/batch", json={"paper_ids": [], "options": {}})
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------- legacy ----------


def test_legacy_analyze_validates_and_reports_missing_bridge(api, pdf_bytes):
    client, _, repo = api
    synthetic, _ = pdf_bytes
    resp = client.post(
        "/api/v0/analyze",
        files={"file": ("synthetic_paper.pdf", synthetic, "application/pdf")},
    )
    assert resp.status_code == 501
    error = resp.json()["error"]
    assert error["code"] == "LEGACY_ANALYZER_UNAVAILABLE"
    assert "M2-060" in error["message"] and "M2-061" in error["message"]
    assert repo.get_paper(error["paper_id"]) is not None

    bad = client.post(
        "/api/v0/analyze",
        files={"file": ("bad.txt", b"not a pdf", "text/plain")},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "INVALID_PDF"

    empty = client.post("/api/v0/analyze")
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "NO_FILES"


def test_non_api_package_does_not_import_api_or_ui_frameworks():
    """M2-063 addendum (INT-043): only ``csmc07.api`` may depend on web/UI frameworks."""
    forbidden = ("fastapi", "starlette", "streamlit")
    offenders: list[str] = []
    package_root = ROOT / "src" / "csmc07"
    for path in sorted(package_root.rglob("*.py")):
        if "api" in path.relative_to(package_root).parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.split(".", 1)[0] in forbidden:
                    offenders.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno} imports {name}")
    assert offenders == [], offenders
