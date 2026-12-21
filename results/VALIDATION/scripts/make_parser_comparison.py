"""Build the M2 parser comparison table from actual validation outputs.

Inputs (all under results/VALIDATION/phase2/):
  * realpdf_pymupdf.json      - PyMuPdfParser on 30 real PDFs
  * realpdf_grobid.json       - GrobidParser on the same 30 real PDFs (if live run completed)
  * papermage_vila_results.json - PapermageParser (VILA, pinned isolated env) on the
    documented 4-reference-PDF subset (same PDFs, same metrics)
  * papermage_raw_pdfplumber.json - supplementary raw PDFPlumberParser probe (not mandatory comparison)

Writes:
  parser_comparison.json
  parser_comparison.md
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
P2 = ROOT / "results" / "VALIDATION" / "phase2"


def _load(name: str):
    p = P2 / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _agg(rows: list[dict], sec_key: str = "section_metrics_provisional") -> dict:
    ok = [r for r in rows if r.get("status") == "ok"]
    sec_rows = [r for r in rows if sec_key in r]
    accs = [r[sec_key]["levels_1_2"]["section_split_accuracy"] for r in sec_rows
            if r[sec_key]["levels_1_2"].get("section_split_accuracy") is not None]
    precs = [r[sec_key]["levels_1_2"]["heading_precision"] for r in sec_rows
             if r[sec_key]["levels_1_2"].get("heading_precision") is not None]
    recs = [r[sec_key]["levels_1_2"]["heading_recall"] for r in sec_rows
            if r[sec_key]["levels_1_2"].get("heading_recall") is not None]
    f1s = []
    for r in sec_rows:
        m = r[sec_key]["levels_1_2"]
        p, rc = m.get("heading_precision"), m.get("heading_recall")
        if p is not None and rc is not None and (p + rc) > 0:
            f1s.append(round(2 * p * rc / (p + rc), 4))
    import statistics
    return {
        "n_pdfs": len(rows), "n_ok": len(ok),
        "extraction_success_rate": round(len(ok) / len(rows), 4) if rows else None,
        "schema_valid_all": all(r.get("schema_valid") for r in ok) if ok else None,
        "median_ms": round(statistics.median([r["duration_ms"] for r in rows]), 2) if rows else None,
        "p95_ms": round(sorted([r["duration_ms"] for r in rows])[max(0, int(0.95 * len(rows)) - 1)], 2) if rows else None,
        "max_ms": round(max([r["duration_ms"] for r in rows]), 2) if rows else None,
        "total_time_s": round(sum(r["duration_ms"] for r in rows) / 1000, 2) if rows else None,
        "median_peak_kb": round(statistics.median([r["tracemalloc_peak_kb"] for r in rows]), 1) if rows else None,
        "max_peak_kb": round(max([r["tracemalloc_peak_kb"] for r in rows]), 1) if rows else None,
        "median_sections": round(statistics.median([r["n_sections"] for r in ok]), 1) if ok else None,
        "max_sections": max([r["n_sections"] for r in ok]) if ok else None,
        "median_references": round(statistics.median([r["n_references"] for r in ok]), 1) if ok else None,
        "total_references": sum(r["n_references"] for r in ok),
        "total_sections": sum(r["n_sections"] for r in ok),
        "toc_papers": len(sec_rows),
        "section_split_accuracy_mean_provisional": round(sum(accs) / len(accs), 4) if accs else None,
        "section_split_accuracy_min_provisional": min(accs) if accs else None,
        "section_split_accuracy_max_provisional": max(accs) if accs else None,
        "heading_precision_mean_provisional": round(sum(precs) / len(precs), 4) if precs else None,
        "heading_recall_mean_provisional": round(sum(recs) / len(recs), 4) if recs else None,
        "total_citation_markers": sum(r.get("n_citation_markers", 0) for r in ok),
        "non_b_id_citation_markers": sum(r.get("n_citation_markers_non_b_id", 0) for r in ok),
        "coords_coverage_mean": round(sum(r.get("coords_coverage", 0) for r in ok) / len(ok), 4) if ok else None,
        "heading_f1_mean_provisional": round(sum(f1s) / len(f1s), 4) if f1s else None,
        "heading_f1_n_papers": len(f1s),
        "papers_no_outline": len(rows) - len(sec_rows),
        "abstract_missing": sum(1 for r in ok if not r.get("abstract_chars")),
        "authors_missing": sum(1 for r in ok if not r.get("n_authors")),
        "title_missing": sum(1 for r in ok if not r.get("has_title")),
        "papers_with_reference_leak": sum(1 for r in ok if r.get("references_leaked_into_full_text", 0) > 0),
    }


def main() -> int:
    pym = _load("realpdf_pymupdf.json")
    gro = _load("realpdf_grobid.json")
    pm = _load("papermage_vila_results.json")
    pmr = _load("papermage_raw_pdfplumber.json")

    table: dict = {"captured_at_utc": datetime.now(timezone.utc).isoformat(),
                   "gold_reference": {
                       "status": "provisional_needs_human_review",
                       "human_verified": False,
                       "source": "PDF outline/bookmarks (PyMuPDF get_toc) levels 1-2 excluding References",
                       "note": "M2-011 human-labelled parser test set/gold does not exist.",
                   },
                   "parsers": {}}
    if pym:
        table["parsers"]["pymupdf"] = {"aggregate": _agg(pym["per_paper"]),
                                       "source_file": "realpdf_pymupdf.json"}
    if gro and isinstance(gro.get("per_paper"), list):
        table["parsers"]["grobid"] = {"aggregate": _agg(gro["per_paper"]),
                                      "source_file": "realpdf_grobid.json",
                                      "grobid_version": gro.get("grobid_version")}
    elif gro:
        table["parsers"]["grobid"] = {"aggregate": None, "status": "BLOCKED", "detail": gro}
    if pm and isinstance(pm.get("per_paper"), list):
        table["parsers"]["papermage_vila"] = {
            "aggregate": _agg(pm["per_paper"]),
            "source_file": "papermage_vila_results.json",
            "subset": pm.get("subset"),
            "model_name": pm.get("model_name"),
            "versions": pm.get("versions"),
            "predictor_load_ms": pm.get("predictor_load_ms"),
            "deviations": pm.get("deviations"),
            "note": ("Papermage VILA adapter on the documented 4-reference-PDF subset "
                     "(86 pages), same metrics/PDFs as PyMuPDF/GROBID. Not stock "
                     "CoreRecipe (heuristic blocks substitute dead PubLayNet model)."),
        }
    elif pm and pm.get("status") == "BLOCKED":
        table["parsers"]["papermage_vila"] = {"aggregate": None, "status": "BLOCKED", "detail": pm}
    if pmr and isinstance(pmr.get("per_paper"), list):
        raw_rows = []
        for r in pmr["per_paper"]:
            raw_rows.append({
                "status": r["status"], "duration_ms": r["duration_ms"],
                "tracemalloc_peak_kb": 0.0, "n_sections": 0, "n_references": 0,
                "schema_valid": None, "n_citation_markers": 0, "non_b_id_citation_markers": 0,
                "coords_coverage": 0.0,
            })
        table["parsers"]["papermage_raw_pdfplumber"] = {
            "aggregate": _agg(raw_rows),
            "supplementary_only": True,
            "mandatory_m2_031_comparison": "supplementary probe only; not the VILA adapter comparison",
            "source_file": "papermage_raw_pdfplumber.json",
            "note": "raw token/pages extraction only; produces no sections/headings/references",
        }

    # per-paper side-by-side (keyed by file) for pymupdf and grobid
    if pym and gro and isinstance(gro.get("per_paper"), list):
        gro_by_file = {r["file"]: r for r in gro["per_paper"]}
        per_paper = []
        for r in pym["per_paper"]:
            g = gro_by_file.get(r["file"], {})
            per_paper.append({
                "file": r["file"], "group": r.get("group"),
                "sha256_match_input": r.get("paper_id") == g.get("paper_id"),
                "pymupdf": {
                    "status": r.get("status"), "duration_ms": r.get("duration_ms"),
                    "n_sections": r.get("n_sections"), "n_references": r.get("n_references"),
                    "heading_precision": (r.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {}).get("heading_precision"),
                    "heading_recall": (r.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {}).get("heading_recall"),
                    "section_split_accuracy": (r.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {}).get("section_split_accuracy"),
                    "has_title": r.get("has_title"), "abstract_chars": r.get("abstract_chars"),
                    "n_authors": r.get("n_authors"), "schema_valid": r.get("schema_valid"),
                },
                "grobid": {
                    "status": g.get("status"), "duration_ms": g.get("duration_ms"),
                    "n_sections": g.get("n_sections"), "n_references": g.get("n_references"),
                    "heading_precision": (g.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {}).get("heading_precision"),
                    "heading_recall": (g.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {}).get("heading_recall"),
                    "section_split_accuracy": (g.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {}).get("section_split_accuracy"),
                    "has_title": g.get("has_title"), "abstract_chars": g.get("abstract_chars"),
                    "n_authors": g.get("n_authors"), "schema_valid": g.get("schema_valid"),
                    "coords_coverage": g.get("coords_coverage"),
                    "citation_context_resolution_rate": g.get("citation_context_resolution_rate"),
                },
            })
        table["per_paper"] = per_paper

    # Same-subset comparison (PyMuPDF + GROBID filtered to the exact Papermage
    # VILA subset files; Papermage rows as run). Same metric helpers.
    subset_files: list[str] = []
    if pm and isinstance(pm.get("per_paper"), list):
        subset_files = [r["file"] for r in pm["per_paper"]]
    elif pym and isinstance(pym.get("per_paper"), list):
        subset_files = [r["file"] for r in pym["per_paper"] if r.get("group") == "reference"]
    if subset_files and pym and gro and isinstance(gro.get("per_paper"), list):
        subset_set = set(subset_files)
        pym_sub = [r for r in pym["per_paper"] if r["file"] in subset_set]
        gro_sub = [r for r in gro["per_paper"] if r["file"] in subset_set]
        pm_sub = [r for r in (pm or {}).get("per_paper", []) if r["file"] in subset_set] if pm else []
        table["subset_comparison"] = {
            "subset_files": subset_files,
            "aggregates": {
                "pymupdf": _agg(pym_sub),
                "grobid": _agg(gro_sub),
            },
        }
        if pm_sub:
            table["subset_comparison"]["aggregates"]["papermage_vila"] = _agg(pm_sub)
        gro_sub_by_file = {r["file"]: r for r in gro_sub}
        pm_sub_by_file = {r["file"]: r for r in pm_sub}
        subset_per_paper = []
        for r in pym_sub:
            f = r["file"]
            g = gro_sub_by_file.get(f, {})
            m = pm_sub_by_file.get(f, {})

            def _metrics(row: dict) -> dict:
                sec = (row.get("section_metrics_provisional", {}) or {}).get("levels_1_2", {})
                return {
                    "status": row.get("status"),
                    "duration_ms": row.get("duration_ms"),
                    "n_sections": row.get("n_sections"),
                    "n_references": row.get("n_references"),
                    "heading_precision": sec.get("heading_precision"),
                    "heading_recall": sec.get("heading_recall"),
                    "section_split_accuracy": sec.get("section_split_accuracy"),
                    "has_title": row.get("has_title"),
                    "abstract_chars": row.get("abstract_chars"),
                    "n_authors": row.get("n_authors"),
                    "schema_valid": row.get("schema_valid"),
                    "coords_coverage": row.get("coords_coverage"),
                }

            entry = {
                "file": f,
                "group": r.get("group"),
                "sha256_match": (
                    r.get("paper_id") == g.get("paper_id")
                    and (not m or r.get("paper_id") == m.get("paper_id"))
                ),
                "pymupdf": _metrics(r),
                "grobid": _metrics(g),
            }
            if m:
                entry["papermage_vila"] = _metrics(m)
            subset_per_paper.append(entry)
        table["subset_comparison"]["per_paper"] = subset_per_paper

    (P2 / "parser_comparison.json").write_text(json.dumps(table, indent=2, default=str), encoding="utf-8")

    # markdown
    lines = ["# M2 Parser Comparison (validator-built from actual runs)", ""]
    lines.append(f"Captured: {table['captured_at_utc']}")
    lines.append("")
    lines.append("Gold reference: **provisional PDF outlines (levels 1-2), human_verified=false** — M2-011 human gold is absent.")
    lines.append("")
    cols = ["parser", "n_pdfs", "n_ok", "success", "median_ms", "p95_ms", "median_sections", "median_refs",
            "prov_sec_split_acc_mean", "prov_prec_mean", "prov_rec_mean", "prov_f1_mean",
            "abstract_missing", "authors_missing", "refs_with_leak", "schema_valid_all"]
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "|".join(["---"] * len(cols)) + "|")
    for name, info in table["parsers"].items():
        a = info.get("aggregate")
        if not a:
            lines.append(f"| {name} | BLOCKED | | | | | | | | | | |")
            continue
        lines.append("| " + " | ".join(str(x) for x in [
            name, a["n_pdfs"], a["n_ok"], a["extraction_success_rate"], a["median_ms"], a["p95_ms"],
            a["median_sections"], a["median_references"], a["section_split_accuracy_mean_provisional"],
            a["heading_precision_mean_provisional"], a["heading_recall_mean_provisional"],
            a.get("heading_f1_mean_provisional"), a.get("abstract_missing"),
            a.get("authors_missing"), a.get("papers_with_reference_leak"), a["schema_valid_all"],
        ]) + " |")
    lines.append("")
    if "papermage_vila" in table["parsers"]:
        pm_info = table["parsers"]["papermage_vila"]
        sub = pm_info.get("subset") or {}
        lines.append(
            "**Papermage mandatory M2-031 comparison: ADAPTER + DOCUMENTED SUBSET RUN.** "
            "`src/csmc07/parsing/papermage_parser.py` runs the official VILA predictor "
            f"(`{pm_info.get('model_name')}`) on the {sub.get('name', 'documented subset')} "
            f"({sub.get('total_pages')} pages: {', '.join(sub.get('files', []))}). "
            "It runs in the isolated pinned environment (`transformers 4.31.0`, "
            "`tokenizers 0.13.3`, `smashed 0.1.10`, `vila 0.5.0`) because those pins "
            "conflict with the main environment. **Documented deviation:** stock "
            "`papermage.recipes.CoreRecipe` remains unusable (dead upstream PubLayNet "
            "weights URL + Windows iopath cache-path bug), so VILA is invoked directly "
            "with a deterministic heuristic row-grouping `blocks` layer instead of the "
            "PubLayNet block model. This is not stock CoreRecipe. The full 30-PDF VILA "
            "run was not performed (CPU prediction ~10-20 s/page, estimated ~110 min); "
            "the subset table below compares all three parsers on the exact same 4 PDFs."
        )
        lines.append("")
    elif "papermage_raw_pdfplumber" in table["parsers"]:
        lines.append("**Papermage mandatory M2-031 comparison: NOT RUN** — adapter run output absent; "
                     "`papermage.recipes.CoreRecipe` import fails in the main env "
                     "(`ModuleNotFoundError: No module named 'smashed'`). The raw PDFPlumberParser "
                     "row above is a supplementary probe only and produces no sections/headings/references.")
        lines.append("")
    if "subset_comparison" in table:
        sc = table["subset_comparison"]
        lines.append("## Same-subset comparison (4 reference PDFs, identical SHA-256 inputs)")
        lines.append("")
        cols2 = ["parser", "n_pdfs", "n_ok", "success", "median_ms", "p95_ms", "median_sections",
                 "median_refs", "prov_sec_split_acc_mean", "prov_prec_mean", "prov_rec_mean",
                 "prov_f1_mean", "abstract_missing", "authors_missing", "refs_with_leak", "schema_valid_all"]
        lines.append("| " + " | ".join(cols2) + " |")
        lines.append("|" + "|".join(["---"] * len(cols2)) + "|")
        for name, a in sc["aggregates"].items():
            lines.append("| " + " | ".join(str(x) for x in [
                name, a["n_pdfs"], a["n_ok"], a["extraction_success_rate"], a["median_ms"], a["p95_ms"],
                a["median_sections"], a["median_references"], a["section_split_accuracy_mean_provisional"],
                a["heading_precision_mean_provisional"], a["heading_recall_mean_provisional"],
                a.get("heading_f1_mean_provisional"), a.get("abstract_missing"),
                a.get("authors_missing"), a.get("papers_with_reference_leak"), a["schema_valid_all"],
            ]) + " |")
        lines.append("")
        if "per_paper" in sc:
            lines.append("| file | pymupdf sec/refs | grobid sec/refs | papermage sec/refs | "
                         "pymupdf acc* | grobid acc* | papermage acc* | sha match |")
            lines.append("|---|---|---|---|---|---|---|---|")
            for r in sc["per_paper"]:
                def _sr(entry: dict) -> str:
                    if not entry:
                        return "-"
                    return f"{entry['n_sections']}/{entry['n_references']}"
                def _acc(entry: dict):
                    if not entry:
                        return None
                    return entry["section_split_accuracy"]
                lines.append(
                    f"| {r['file']} | {_sr(r['pymupdf'])} | {_sr(r['grobid'])} | "
                    f"{_sr(r.get('papermage_vila', {}))} | {_acc(r['pymupdf'])} | "
                    f"{_acc(r['grobid'])} | {_acc(r.get('papermage_vila', {}))} | {r['sha256_match']} |"
                )
            lines.append("")
    if "per_paper" in table:
        lines.append("## Per-paper (same input PDFs by SHA-256)")
        lines.append("")
        lines.append("| file | pymupdf sec | grobid sec | pymupdf refs | grobid refs | pymupdf acc* | grobid acc* | sha match |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in table["per_paper"]:
            p, g = r["pymupdf"], r["grobid"]
            lines.append(f"| {r['file']} | {p['n_sections']} | {g['n_sections']} | {p['n_references']} | {g['n_references']} | "
                         f"{p['section_split_accuracy']} | {g['section_split_accuracy']} | {r['sha256_match_input']} |")
        lines.append("")
        lines.append("\\* provisional section-split accuracy vs PDF-outline gold; `None` = paper has no PDF outline.")
    (P2 / "parser_comparison.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({k: v.get("aggregate") for k, v in table["parsers"].items()}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
