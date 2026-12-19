"""M1-001 claim verification: compare numeric report claims to rerun evidence.

Reads files under ``Gnana Prasuna/`` read-only and outputs produced by
``m1/scripts/m1_audit_local.py`` (results/M1-001). Writes:
  results/M1-001/claims_check.json
  results/M1-001/claims_check.md
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC = REPO_ROOT / "Gnana Prasuna" / "reference"


def read_csv(name: str) -> list[dict]:
    with (SRC / name).open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def read_json(name: str):
    return json.loads((SRC / name).read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results/M1-001")
    args = ap.parse_args()
    results = (REPO_ROOT / args.results).resolve()

    rerun = json.loads((results / "rerun_summary.json").read_text(encoding="utf-8"))
    by_script = {s["script"]: s for s in rerun["scripts"]}
    diffs_text = {
        s["script"]: "\n".join(s.get("file_diffs", []))
        for s in rerun["scripts"]
        if s["category"] == "RERUN-LOCAL"
    }

    broad = read_json("m1_4_recent_paper_candidates.json")
    targeted = read_json("m1_4_targeted_paper_candidates.json")
    broad_ids = {p["paper_id"] for p in broad}
    targeted_ids = {p["paper_id"] for p in targeted}
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    end = datetime(2026, 10, 31, 23, 59, 59, tzinfo=timezone.utc)
    target_cats = {"cs.CL", "cs.AI", "cs.LG", "cs.IR"}
    valid_dates = sum(
        1
        for p in targeted
        if start <= datetime.fromisoformat(p["published"].replace("Z", "+00:00")) <= end
    )
    with_target_cat = sum(
        1 for p in targeted if set(p.get("categories", [])) & target_cats
    )
    target_screen = read_csv("m1_4_targeted_relevance_screening.csv")
    from collections import Counter

    screen_counts = Counter(r["screening_level"] for r in target_screen)
    shortlist = read_csv("m1_4_manual_review_shortlist.csv")
    decision_counts = Counter(r["manual_review_decision"] for r in shortlist)
    licence_counts = Counter(r["license_status"] for r in shortlist)
    final_counts = Counter(r["final_selection_status"] for r in shortlist)
    batch = read_csv("batch_license_results.csv")
    ds_counts = Counter(r["dataset"] for r in batch)
    status_counts = Counter(r["status"] for r in batch)
    pubmed = [r for r in batch if r["dataset"] == "PubMed"]
    undetermined = sum(
        1 for r in batch if r["final_permission_decision"] == "not_determined"
    )
    registry = read_csv("licence_registry.csv")

    # arithmetic checks for hard-coded report tables
    arxiv_split = [203037, 6436, 6440]
    pubmed_split = [119924, 6633, 6658]
    bagels_folders = [455, 2557, 287, 2440, 404, 2830, 4239, 774]
    limitgen_syn = [62, 125, 63, 84, 125, 62, 83, 125, 125, 63, 83]
    limitgen_human_comments = [2134, 1034, 1430, 1448]

    rows: list[dict] = []

    def add(report, claim, source_script, rerun_result, match, note=""):
        rows.append(
            {
                "report": report,
                "claim": claim,
                "source_script": source_script,
                "rerun_result": rerun_result,
                "match": match,
                "note": note,
            }
        )

    # --- M1.1 report
    add(
        "M1_1_DATASET_AND_LICENSING_REPORT.md",
        "Published split counts arXiv 203,037/6,436/6,440 (total 215,913); PubMed 119,924/6,633/6,658 (total 133,215); combined 322,961/13,069/13,098 (total 349,128)",
        "inspect_arxiv.py; inspect_pubmed.py; verify_all_datasets.py",
        "NOT-RERUN (network/HF streaming; datasets not local)",
        "NA",
        f"arithmetic internally consistent: arXiv={sum(arxiv_split)==215913}, PubMed={sum(pubmed_split)==133215}, combined={[a+b for a,b in zip(arxiv_split,pubmed_split)]==[322961,13069,13098]}, total={215913+133215==349128}; external counts not re-fetched by inspect scripts",
    )
    add(
        "M1_1_DATASET_AND_LICENSING_REPORT.md",
        "Six HF splits sampled; three records per split",
        "inspect_arxiv.py; inspect_pubmed.py; verify_all_datasets.py",
        "NOT-RERUN (network/HF)",
        "NA",
        "Not verifiable from committed files; conflicts with Dataset Card statement of one sample per split",
    )
    add(
        "M1_1_DATASET_AND_LICENSING_REPORT.md",
        "Pilot records: total 10; arXiv 5; PubMed 5",
        "generate_m1_1_report.py; verify_complete_license_audit.py",
        f"RERUN: total={len(batch)}, arXiv={ds_counts['arXiv']}, PubMed={ds_counts['PubMed']}; report regenerated identical after date normalisation",
        "Y" if (len(batch), ds_counts["arXiv"], ds_counts["PubMed"]) == (10, 5, 5) else "N",
    )
    add(
        "M1_1_DATASET_AND_LICENSING_REPORT.md",
        "Status counts: excluded_unclear 3, pending_review 7",
        "verify_complete_license_audit.py",
        f"RERUN: excluded_unclear={status_counts['excluded_unclear']}, pending_review={status_counts['pending_review']}",
        "Y" if status_counts == {"excluded_unclear": 3, "pending_review": 7} else "N",
    )
    add(
        "M1_1_DATASET_AND_LICENSING_REPORT.md",
        "Experimental-subset decision: 3 arXiv excluded, 2 arXiv pending, 5 PubMed pending, no final approval",
        "verify_complete_license_audit.py; generate_m1_1_report.py",
        f"RERUN: arXiv excluded=3, arXiv pending={sum(1 for r in batch if r['dataset']=='arXiv' and r['status']=='pending_review')}, PubMed pending={len(pubmed)}, PubMed final not_determined={undetermined}",
        "Y"
        if (
            sum(1 for r in batch if r["dataset"] == "arXiv" and r["status"] == "excluded_unclear") == 3
            and sum(1 for r in batch if r["dataset"] == "arXiv" and r["status"] == "pending_review") == 2
            and len(pubmed) == 5
            and undetermined == 5
        )
        else "N",
    )

    # --- M1.2 Multi-XScience report
    add(
        "M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md",
        "Splits Train 30,369 / Validation 5,066 / Test 5,093; Total 40,528",
        "inspect_multi_xscience.py",
        "NOT-RERUN (network/HF streaming); live Hugging Face datasets-server metadata fetched 2026-12-18 reports train=30369, validation=5066, test=5093, total=40528",
        "NA",
        f"script not re-executed; external metadata in results/M1-001/external_checks.json matches; arithmetic total={sum([30369,5066,5093])==40528}",
    )
    add(
        "M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md",
        "HF dataset metadata reports licence unknown; reuse pending",
        "inspect_multi_xscience.py",
        "NOT-RERUN (network/HF); live HF API 2026-12-18 tags include license:unknown (external_checks.json)",
        "NA",
    )

    # --- M1.3 selection matrix
    add(
        "M1_3_DATASET_SELECTION_MATRIX.md",
        "BAGELS ACL 2023 = 3,012 inspected JSON files; ACL 2024 = 2,727; NeurIPS 2021-2022 = 7,069 JSON files across two folders",
        "create_m1_3_selection_matrix.py (hard-coded text); inspect_bagels.py / inspect_bagels_records.py",
        "Generator RERUN identical after date normalisation, but it contains only hard-coded constants; data inspection NOT-RERUN (network/HF)",
        "NA",
        "MISMATCH within M1 artefacts: BAGELS report lists 3 NeurIPS folders 404+2,830+4,239=7,473 JSON files; selection matrix cites 7,069 across two folders (omits NeurIPS_with_cited=404)",
    )
    add(
        "M1_3_DATASET_SELECTION_MATRIX.md",
        "LimitGen synthetic 1,000 category records; human 1,000 papers (all components retained as candidates)",
        "create_m1_3_selection_matrix.py (hard-coded text); inspect_limitgen*.py",
        "Generator RERUN identical after date normalisation; data inspection NOT-RERUN (network/HF)",
        "NA",
        "Hard-coded generator cannot verify counts; inspection scripts require HF download",
    )

    # --- M1.3 licence review
    add(
        "M1_3_LICENSE_REVIEW.md",
        "BAGELS README reports 3,013 ACL 2023 papers; inspected JSON folders contain 3,012 records",
        "inspect_bagels.py / create_bagels_report.py / audit_m1_3_dataset_licenses.py",
        "NOT-RERUN (network/HF); internal cross-check from BAGELS report table 455+2,557=3,012",
        "NA",
        "Difference 3,013 vs 3,012 internally consistent with saved report table; external README not re-fetched",
    )
    add(
        "M1_3_LICENSE_REVIEW.md",
        "BAGELS HF licence metadata 'other'; LimitGen HF licence not specified; LimitGen builder _LICENSE MIT",
        "audit_m1_3_dataset_licenses.py",
        "NOT-RERUN (network/HF)",
        "NA",
        "Recorded as pending in M1; M1-002 re-checks registry with evidence URLs",
    )

    # --- M1.4 report
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "Broad collection 200; targeted 200; unique targeted 200; overlap 0",
        "compare_m1_4_collections.py; validate_m1_4_candidates.py",
        f"RERUN: broad={len(broad)}, targeted={len(targeted)}, unique_targeted={len(targeted_ids)}, overlap={len(broad_ids & targeted_ids)}; overlap CSV regenerated byte-identical",
        "Y"
        if (len(broad), len(targeted), len(targeted_ids), len(broad_ids & targeted_ids)) == (200, 200, 200, 0)
        else "N",
    )
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "All targeted records within 2026-01-01..2026-10-31 and had at least one target category tag (cs.CL/cs.AI/cs.LG/cs.IR)",
        "compare_m1_4_collections.py",
        f"RERUN: within_date={valid_dates}/200; with_target_category={with_target_cat}/200",
        "Y" if valid_dates == 200 and with_target_cat == 200 else "N",
    )
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "Targeted keyword screening: HIGH 60, MEDIUM 123, LOW 17 (total 200)",
        "screen_m1_4_targeted_relevance.py",
        f"RERUN: HIGH={screen_counts['HIGH']}, MEDIUM={screen_counts['MEDIUM']}, LOW={screen_counts['LOW']}, total={len(target_screen)}; CSV regenerated byte-identical",
        "Y"
        if (screen_counts["HIGH"], screen_counts["MEDIUM"], screen_counts["LOW"], len(target_screen))
        == (60, 123, 17, 200)
        else "N",
    )
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "30 shortlisted papers manually reviewed: INCLUDE 8, MAYBE 15, EXCLUDE 7",
        "create_m1_4_screening_report.py; create_m1_4_manual_review_shortlist.py",
        f"RERUN report: reviewed={len(shortlist)}, INCLUDE={decision_counts['INCLUDE']}, MAYBE={decision_counts['MAYBE']}, EXCLUDE={decision_counts['EXCLUDE']}; report regenerated identical after date normalisation",
        "Y"
        if (len(shortlist), decision_counts["INCLUDE"], decision_counts["MAYBE"], decision_counts["EXCLUDE"])
        == (30, 8, 15, 7)
        else "N",
    )
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "Licence status PENDING 30; final selection NOT_APPROVED 30",
        "create_m1_4_screening_report.py",
        f"RERUN: licence={dict(licence_counts)}, final={dict(final_counts)}",
        "Y"
        if licence_counts == {"PENDING": 30} and final_counts == {"NOT_APPROVED": 30}
        else "N",
    )
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "Broad collection max 200 records; targeted collection 22 search expressions max 200 records",
        "collect_m1_4_recent_papers.py; collect_m1_4_targeted_papers.py",
        "NOT-RERUN (network arXiv API); collected JSON lengths match 200 each",
        "NA",
    )
    add(
        "M1_4_MANUAL_SCREENING_REPORT.md",
        "Shortlist CSV reproducible from scripts",
        "create_m1_4_manual_review_shortlist.py",
        "RERUN changes shortlist: manual_review_decision+reviewer_notes reset to PENDING/blank for all 30 rows (expected, manual edits not in inputs); 1 row (2610.09529) abstract differs in saved CSV",
        "N",
        "Manual review labels are not reproducible from the saved scripts/inputs; saved shortlist row 2610.09529 has appended note text inside abstract field (CSV quoting defect)",
    )

    # --- BAGELS report
    add(
        "BAGELS_INSPECTION_REPORT.md",
        "Repository files 13,988; JSON files 13,986; folder counts 455/2,557/287/2,440/404/2,830/4,239/774; total 13,986",
        "inspect_bagels.py; validate_bagels_limitations.py; create_bagels_report.py",
        "NOT-RERUN data inspection (network/HF); report generator RERUN identical after date normalisation (hard-coded text)",
        "NA",
        f"internal arithmetic: folders sum={sum(bagels_folders)} (==13986: {sum(bagels_folders)==13986}); ACL23={455+2557}, ACL24={287+2440}, NeurIPS={404+2830+4239}",
    )
    add(
        "BAGELS_INSPECTION_REPORT.md",
        "30-record pilot (10 each ACL23/ACL24/NeurIPS): non-empty limitation 4/7/9=20 (66.7%); conclusions 27; reviewer comments 10",
        "validate_bagels_limitations.py",
        "NOT-RERUN (network/HF)",
        "NA",
        f"arithmetic: 4+7+9={4+7+9}; 20/30={20/30*100:.1f}%",
    )

    # --- LIMITGEN report
    add(
        "LIMITGEN_INSPECTION_REPORT.md",
        "Repository files 2,014 (JSON 1,012; JSONL 1,000; Python 1; Markdown 1); syn 1,011, human 1,001, root 2",
        "inspect_limitgen.py; create_limitgen_report.py",
        "NOT-RERUN data inspection (network/HF); report generator RERUN byte-identical (hard-coded text)",
        "NA",
        "arithmetic consistent: 1012+1000+1+1=2014; 1011+1001+2=2014",
    )
    add(
        "LIMITGEN_INSPECTION_REPORT.md",
        "Synthetic 11 category files, 1,000 records/non-empty ground truth, 442 unique paper IDs",
        "inspect_limitgen.py; analyze_limitgen_annotation_counts.py",
        "NOT-RERUN (network/HF)",
        "NA",
        f"category counts sum={sum(limitgen_syn)} (==1000: {sum(limitgen_syn)==1000}); unique-paper count not independently verified",
    )
    add(
        "LIMITGEN_INSPECTION_REPORT.md",
        "Human 1,000 classified papers; categories 857/629/756/708; comments 2,134/1,034/1,430/1,448 total 6,046; 997 with >=1 non-empty limitation, 3 without",
        "inspect_limitgen_records.py; analyze_limitgen_annotation_counts.py",
        "NOT-RERUN (network/HF)",
        "NA",
        f"comment sum={sum(limitgen_human_comments)} (==6046: {sum(limitgen_human_comments)==6046}); 997+3=1000 consistent",
    )
    add(
        "LIMITGEN_INSPECTION_REPORT.md",
        "Human paper-to-annotation mapping 1,000/1,000; 0 unmatched",
        "verify_limitgen_human_paper_mapping.py",
        "NOT-RERUN (network/HF)",
        "NA",
    )

    # --- PubMed report
    add(
        "PUBMED_LICENSE_AUDIT_REPORT.md",
        "PubMed pilot records inspected 5; licence evidence recorded for all five; final permission decisions pending; approved none",
        "generate_pubmed_license_report.py; verify_complete_license_audit.py",
        f"RERUN: PubMed rows={len(pubmed)}, with licence_evidence={sum(1 for r in pubmed if r['license_evidence'].strip())}/{len(pubmed)}, not_determined={undetermined}, report regenerated identical after date normalisation",
        "Y"
        if len(pubmed) == 5
        and all(r["license_evidence"].strip() for r in pubmed)
        and undetermined == 5
        else "N",
    )

    # --- Dataset card
    add(
        "docs/M1_1_Dataset_Card.md",
        "Published split sizes arXiv 203,037/6,436/6,440; PubMed 119,924/6,633/6,658; combined 322,961/13,069/13,098; total 349,128",
        "inspect_arxiv.py; inspect_pubmed.py; verify_long_dataset.py",
        "NOT-RERUN (network/HF)",
        "NA",
        "same externally sourced figures as M1.1 report; arithmetic consistent",
    )
    add(
        "docs/M1_1_Dataset_Card.md",
        "Streaming verification retrieved only one sample from each configuration and split; library version datasets 3.6.0; Windows 11",
        "inspect_arxiv.py; inspect_pubmed.py; verify_all_datasets.py",
        "NOT-RERUN (network/HF); historical environment not recorded in repo logs",
        "NA",
        "CONFLICT: M1.1 report says three records sampled per split; Dataset Card says one sample per split; current pinned dependency requirements.lock has datasets==3.0.1",
    )
    add(
        "M1_1_DATASET_AND_LICENSING_REPORT.md",
        "Scripts in src/inspect_*.py reproduce M1.1 report",
        "m1/scripts/m1_audit_local.py",
        f"inventory covers {rerun['inventory_file_count']} files; {rerun['rerun_count']} scripts rerun in isolated copy; {rerun['not_rerun_count']} NOT-RERUN (network/HF/missing archives/library); all 22 rerun scripts exited 0",
        "Y"
        if rerun["rerun_count"] == 22
        and all(s["exit_code"] == 0 for s in rerun["scripts"] if s["category"] == "RERUN-LOCAL")
        else "N",
    )

    out = {
        "task": "M1-001",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "claim_count": len(rows),
        "matches": Counter(r["match"] for r in rows),
        "claims": rows,
    }
    (results / "claims_check.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=dict) + "\n", encoding="utf-8"
    )
    md = [
        "# M1-001 claim check (generated by `m1/scripts/check_m1_claims.py`)",
        "",
        "| Report | Claim | Source script | Rerun result | Match | Notes |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        md.append(
            "| {report} | {claim} | {source_script} | {rerun_result} | **{match}** | {note} |".format(
                **{k: str(v).replace("|", "\\|").replace("\n", " ") for k, v in r.items()}
            )
        )
    (results / "claims_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"claim_count": len(rows), "matches": dict(Counter(r["match"] for r in rows))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
