# GROBID setup (M2-022)

GROBID is the primary scholarly PDF parser (M2 official 2.1). It runs as a local
Docker service exposing REST endpoints on port 8070.

## Start

```bash
# verify the pinned tag exists (network required)
docker manifest inspect grobid/grobid:0.8.1 >/dev/null && echo ok
# start service (pulls the image on first run; ~4 GB RAM)
docker compose -f docker/docker-compose.grobid.yml up -d
# or: bash scripts/start_grobid.sh
```

Check health: `curl http://localhost:8070/api/isalive` → `true`;
`curl http://localhost:8070/api/version` → version string.

Override the URL with `CSMC07_GROBID_URL` (default `http://localhost:8070`).

## Client

`src/csmc07/parsing/grobid.py::GrobidClient`

- `is_alive() -> bool` — `GET /api/isalive`
- `version() -> str` — `GET /api/version`
- `process_fulltext(pdf_path, paper_id=None) -> str` — `POST /api/processFulltextDocument`
  (multipart `input=<pdf>`; `consolidateHeader=0`, `consolidateCitations=0`,
  `segmentSentences=1`, `teiCoordinates=head,s,biblStruct,ref`).
  - HTTP 200 → TEI XML string; if `paper_id` is given the raw TEI is persisted at
    `data/cache/tei/{paper_id}.tei.xml` (gitignored).
  - HTTP 204 → `GrobidUnavailable("no content")`.
  - HTTP 503 / 429 → retried up to 3 times honouring `Retry-After` or exponential backoff.
  - Timeout → `GrobidUnavailable("timeout")`.
  - Connection refused / network error → `GrobidUnavailable`.

The router (`parsing/router.py`) catches `GrobidUnavailable` and `TeiParseError`
and falls back to PyMuPDF.

## Tests

- Unit tests mock HTTP with `respx` (`tests/unit/test_grobid_client.py`).
- Live integration test is marked `@pytest.mark.grobid` and skipped when the
  service is not running:
  `pytest -q -m grobid tests/integration/test_grobid_live.py`.
- Live TEI fixtures for the 4 reference PDFs are produced by
  `python scripts/run_grobid_fixtures.py` when the service is up.

## Version pin (Batch B)

- Compose pins `grobid/grobid:0.8.1@sha256:201340c63c3457ea2068271d8fd68509ed2efc5d07737c3dbf65be31cc49ff6c`
  (official multi-arch RepoDigest for the `0.8.1` tag).
- The official `0.8.1` image **ships** `grobid-*-0.8.2-SNAPSHOT.jar` and
  reports `0.8.2-SNAPSHOT` from `/api/version`; its image label says `0.8.1`.
  This is an upstream packaging detail of the pinned image, not local drift.
- Intended production version: the pinned `0.8.1` Docker tag/digest.
  `ParserInfo.version` records the live `/api/version` response
  (`0.8.2-SNAPSHOT` for this image).
- Evidence: `results/M2-022/image_version_evidence.json`,
  `results/M2-022/version_evidence.md`.

## Status

- Client + mocked tests: implemented/tested.
- Live service + 30-paper batch rerun on 2026-12-21 against the pinned digest;
  evidence in `results/VALIDATION/phase2/` (`grobid_live_console.txt`,
  `grobid_pytest_live.txt`, `realpdf_grobid.json`).
