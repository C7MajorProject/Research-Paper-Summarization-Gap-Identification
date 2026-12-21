"""M2-045/M2-046 live report: references/citations + parsed-reference cross-check.

Uses 10 parser-test-set corpus papers.  Resolution is supplied from the M1
corpus manifest arXiv ids because `/paper/ARXIV:{id}` returned HTTP 429 while
the `/references` endpoint returned HTTP 200.  All failures are recorded.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from csmc07.config import load_settings  # noqa: E402
from csmc07.parsing.pymupdf_parser import PyMuPdfParser  # noqa: E402
from csmc07.retrieval.links import build_links  # noqa: E402
from csmc07.retrieval.semantic_scholar_graph import Resolution, SemanticScholarGraph  # noqa: E402
from csmc07.schemas import make_paper_id  # noqa: E402

MANIFEST = ROOT / "m1" / "data" / "corpus_manifest.csv"


class _ProvidedResolutionGraph:
    """Delegate network calls to the real graph, with resolution supplied."""

    def __init__(self, graph: SemanticScholarGraph, key: str) -> None:
        self._graph = graph
        self._key = key

    def resolve(self, parsed):
        return Resolution(s2_paper_id=self._key, matched_by="arxiv", record=None)

    def get_references(self, paper_key, limit=100, max_links=500):
        return self._graph.get_references(paper_key, limit=limit, max_links=max_links)

    def get_citations(self, paper_key, limit=100, max_links=500):
        return self._graph.get_citations(paper_key, limit=limit, max_links=max_links)


def main() -> None:
    out45 = ROOT / "results" / "M2-045"
    out46 = ROOT / "results" / "M2-046"
    out45.mkdir(parents=True, exist_ok=True)
    out46.mkdir(parents=True, exist_ok=True)

    with MANIFEST.open("r", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("pdf_local_path") and r.get("arxiv_id")][:10]

    settings = load_settings().model_copy(
        update={"semantic_scholar_max_retries": 0, "semantic_scholar_timeout_s": 20.0}
    )
    graph = SemanticScholarGraph(settings)
    parser = PyMuPdfParser()

    per_paper = []
    link_objects = []
    for row in rows:
        arxiv_id = row["arxiv_id"].strip()
        pdf_path = ROOT / row["pdf_local_path"]
        key = f"ARXIV:{arxiv_id}"
        entry: dict = {
            "corpus_id": row["corpus_id"],
            "arxiv_id": arxiv_id,
            "paper_key": key,
            "pdf": row["pdf_local_path"],
        }
        try:
            parsed = parser.parse(str(pdf_path), make_paper_id(f"arxiv:{arxiv_id}"))
            entry["parser_sections"] = len(parsed.sections)
            entry["parser_references"] = len(parsed.references)
            links = build_links(
                parsed,
                graph=_ProvidedResolutionGraph(graph, key),
                limit=50,
                max_links=200,
            )
            entry["links_status"] = links.status
            entry["n_references"] = len(links.references)
            entry["n_citations"] = len(links.citations)
            entry["n_parsed_refs"] = links.n_parsed_refs
            entry["n_matched_refs"] = links.n_matched_refs
            entry["match_rate"] = (
                round(links.n_matched_refs / links.n_parsed_refs, 4)
                if links.n_parsed_refs
                else None
            )
            entry["truncated"] = links.truncated
            entry["errors"] = links.errors
            link_objects.append(links.model_dump(mode="json"))
        except Exception as exc:  # noqa: BLE001 - report exact failure
            entry["links_status"] = "ERROR"
            entry["errors"] = [f"{type(exc).__name__}: {exc}"]
        entry["captured_at_utc"] = datetime.now(timezone.utc).isoformat()
        per_paper.append(entry)
        print(
            entry["corpus_id"],
            entry.get("links_status"),
            entry.get("n_references"),
            entry.get("n_citations"),
            entry.get("n_matched_refs"),
            entry.get("errors"),
        )

    ok = [e for e in per_paper if e.get("links_status") == "OK"]
    summary = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "n_papers": len(per_paper),
        "n_ok": len(ok),
        "n_error": sum(1 for e in per_paper if e.get("links_status") == "ERROR"),
        "total_references": sum(e.get("n_references", 0) for e in ok),
        "total_citations": sum(e.get("n_citations", 0) for e in ok),
        "total_parsed_refs": sum(e.get("n_parsed_refs", 0) for e in ok),
        "total_matched_refs": sum(e.get("n_matched_refs", 0) for e in ok),
        "papers": per_paper,
    }
    (out45 / "links_fetch_report.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    (out46 / "paper_links.json").write_text(
        json.dumps(link_objects, indent=2), encoding="utf-8"
    )

    lines = [
        "# M2-046 Related-paper links report",
        "",
        f"Generated: {summary['captured_at_utc']}",
        "",
        f"- Papers processed: {summary['n_papers']}",
        f"- Status OK: {summary['n_ok']}",
        f"- Status ERROR: {summary['n_error']}",
        f"- S2 references retrieved: {summary['total_references']}",
        f"- S2 citations retrieved: {summary['total_citations']}",
        f"- Parsed references cross-checked: {summary['total_parsed_refs']}",
        f"- Parsed references matched to S2: {summary['total_matched_refs']}",
        "",
        "| Corpus id | arXiv | Status | S2 refs | S2 cites | Parsed refs | Matched | Errors |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in per_paper:
        errs = "; ".join(e.get("errors") or [])[:120]
        lines.append(
            f"| {e['corpus_id']} | {e['arxiv_id']} | {e.get('links_status')} | "
            f"{e.get('n_references', 0)} | {e.get('n_citations', 0)} | "
            f"{e.get('n_parsed_refs', 0)} | {e.get('n_matched_refs', 0)} | {errs} |"
        )
    lines += [
        "",
        "## Method and limitations",
        "",
        "- Resolution was supplied from the M1 corpus manifest arXiv ids because "
        "the live `/paper/ARXIV:{id}` endpoint returned HTTP 429 during probing; "
        "the `/references` endpoint returned HTTP 200.",
        "- References/citations were fetched live with `semantic_scholar_max_retries=0` "
        "to avoid long blocks while unauthenticated; HTTP 429 failures are recorded per paper.",
        "- Parsed references come from the current PyMuPDF fallback parser output; "
        "matching uses DOI exact or title fuzzy >= 90 with year +/-1 (M2-046).",
        "- Full `PaperLinks` objects are saved in `paper_links.json`.",
    ]
    (out46 / "links_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps({k: summary[k] for k in ("n_papers", "n_ok", "n_error", "total_references", "total_citations", "total_parsed_refs", "total_matched_refs")}))


if __name__ == "__main__":
    main()
