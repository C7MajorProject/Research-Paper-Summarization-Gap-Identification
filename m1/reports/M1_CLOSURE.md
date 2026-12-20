# M1-008 — M1 Closure Report

**Task:** M1-008 (M1 closure report)
**Module:** M1 — Research and dataset investigation
**Closure date:** 2026-12-20
**Branch:** `agent/m0-m3`
**Status:** **TESTED** (closure verification and tests executed; evidence under `results/M1-008/`)

**No approval claim:** No team or guide approval is claimed. This closure report is
not an approval, sign-off, or validation certificate for any M1 task, requirement,
dataset, protocol, or numeric target. No "approved" status is asserted unless a
human signature and date are actually recorded in the repository, and none is
recorded for the items listed in section 6. No claim of approval of any kind is
made by this document or by `results/M1-008/closure_validation.json`.

This report uses the four status levels from
`project-plan/docs/MODULE_COMPLETION_CRITERIA.md`: `IMPLEMENTED` → `TESTED` →
`VALIDATED`; `PENDING-EXTERNAL` / `PENDING-HUMAN` (blocker stated). A level is
never skipped: no M1 task or requirement is marked `VALIDATED` here, because
no M3 evaluation has been run and full contamination validity / human approvals
remain open.

---

## 1. What was verified

### 1.1 Scope and method

- **Read-only closure audit.** All checks read tracked files or saved evidence
  under `results/`; the closure verifier makes **no network requests** and
  runs **no model training or dataset download**.
- **Legacy directories untouched.** Nothing in `Pavan/` or `Gnana Prasuna/` was
  modified. M1 closure evidence is in `m1/` and `results/M1-001` … `results/M1-011`.
- **Working-tree hygiene.** No datasets, PDFs, model weights, or secrets are
  committed; `data/` and `models/` are ignored; `m1/data/` contains only the
  small tracked manifests/CSV/JSONL/YAML listed in section 7. The closure
  verifier itself only writes `results/M1-008/closure_validation.json`.
- **Line-ending canonicalisation.** Some tracked evidence files are checked out
  with CRLF on Windows; the closure verifier hashes canonical LF bytes
  (CRLF→LF) when comparing SHA-256 values against recorded evidence, matching
  the M1-011 data-card convention and `.gitattributes` LF rules.
- **Automated verifier.** `m1/scripts/check_m1_closure.py` performs 15 named
  checks covering report tokens and artefact index, licence fail-closed
  consistency, M1-006 decision checks, seed corpus manifest, M1-003/M1-004
  shortlist state, LimitGen and BAGELS evidence, M1-009 validation/final audit
  and contamination gate, M1-010 frozen protocol/tag/approval blanks, M1-011
  card hashes, no fabricated approval, and M1-001 claim-audit counts. It writes
  `results/M1-008/closure_validation.json`; console output is saved to
  `results/M1-008/verification_console.txt`; the full pytest log is saved to
  `results/M1-008/test_log.txt` (313 passed, 5 skipped, including 8 M1-008
  closure tests in `tests/unit/test_m1_closure.py`).

### 1.2 Task-by-task verification summary

| Task | Recorded state | What the closure verification confirmed | Primary evidence |
|---|---|---|---|
| M1-001 | TESTED | 80 legacy files / 49 scripts inventoried; 22 local scripts re-run in isolated copies exit 0, 27 `NOT-RERUN` with stated reasons; 28 claims audited = 10 `Y`, 1 `N`, 17 `NA`; legacy mismatches recorded (section 5). | `m1/reports/M1_AUDIT.md`; `results/M1-001/{inventory.csv,rerun_summary.json,claims_check.json,claims_check.md,external_checks.json}` |
| M1-002 | TESTED | Registry has 6 dataset entries and 8 paper entries; 5 datasets `UNKNOWN` (`arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels`), only `limitgen` known `CC-BY-4.0`; fail-closed permits for unknown datasets; `evaluation_datasets = ["limitgen"]`; no guessed licence. | `m1/data/licence_registry.yaml`; `src/csmc07/licences.py`; `results/M1-002/registry_check.json` |
| M1-003 | TESTED | 30 shortlist arXiv abs pages checked; `OK 19` (17 `CC BY 4.0`, 2 `CC BY-SA 4.0`), `RESTRICTED 11` (6 arXiv non-exclusive distribution 1.0, 3 `CC BY-NC-SA 4.0`, 2 `CC BY-NC-ND 4.0`), `UNKNOWN 0`; no empty status. | `m1/data/shortlist_licence_check.csv`; `results/M1-003/summary.json` |
| M1-004 | TESTED (approval PENDING-HUMAN) | 30/30 rows full-text inspected (all text layers > 3000 chars, English heuristic pass); 30 rows × 26 columns, 0 empty cells; prefill `Y 6 / N 24`; every `approved_by` and `approval_date` cell is `PENDING-HUMAN`; 11 restricted PDFs kept only in ignored local cache. | `m1/data/shortlist_final.csv`; `m1/reports/M1_SHORTLIST_APPROVAL.md`; `results/M1-004/{summary.json,fulltext_checks.json}` |
| M1-005 | TESTED | Frozen seed corpus manifest: 26 rows (19 from shortlist + 7 targeted extras), all per-paper `licence_status=OK`, all PDF SHA-256 present; deterministic seed-42 hash splits: parser test 16, gap dev/test 13/13 disjoint (overlap 0), synthesis 21 (limitations_and_gaps 8, summarization_evaluation 8, scientific_literature 5). | `m1/data/corpus_manifest.csv`; `src/csmc07/manifest.py`; `results/M1-005/manifest_summary.json` |
| M1-006 | TESTED (human sign-off PENDING-HUMAN) | Decision consistency check passes with 0 errors; `limitgen → gap-eval`; `arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels → none`; `recent_test` and `own_corpus` are per-paper `summarisation-eval` only; settings list only `limitgen` as dataset-level evaluation dataset; human sign-off blank/PENDING-HUMAN. | `m1/reports/DATASET_DECISIONS.md`; `results/M1-006/decisions_check.json` |
| M1-007 | TESTED (LimitGen) / PENDING-EXTERNAL (BAGELS content) | LimitGen (`CC-BY-4.0`): 7,046 items = 1,000 synthetic + 6,046 human; 1,442 paper splits (syn 221/221, human 500/500; seed 42); 4,662 mapped labels (syn 750/1,000; human 3,912/6,046), 2,384 null; only Dataset/Evaluation/Methodological Gap (no Application Gap, no Future Scope Gap). BAGELS: `UNKNOWN/PENDING-EXTERNAL`, `content_downloaded=false`, ID-only manifest 13,986 rows (dev 6,993 / test 6,993), no text/abstract columns, loader raises `DatasetLicenceError`. | `m1/reports/M1_007_GAP_EVAL_DECISION.md`; `m1/LABEL_MAPPING.md`; `m1/data/{external_limitations_eval.jsonl,limitgen_split_manifest.csv,bagels_split_manifest.csv}`; `results/M1-007/{external_eval_summary.json,bagels_split_summary.json}` |
| M1-009 | TESTED (full contamination validity PENDING-EXTERNAL Q-07) | 50 accepted recent papers (minimum 30 and target 50 met), all split `test`, all per-paper licence `OK`, all have abstracts; cutoff `2026-10-30T04:34:32Z` (`2026-10-30`) = latest dataset publication `2026-10-28T04:34:32Z` + 48 h margin; minimum accepted submission `2026-10-31T08:31:09Z`; 131 candidates checked (63 OK / 68 restricted, 63 PDFs verified), 13 rejected by substantive reference 8-gram overlap, 0 accepted identity/8-gram overlap vs 37 reference PDFs, 25 accepted pairwise overlaps max 4; validator 45/45 and final audit 6/6 pass; gate `PARTIAL`, `valid_for_all_evaluated_models=false`, `m3_112_full_claim_permitted=false`, `closed_model_caveat_required=true`, `require_full_contamination_validity` raises `ContaminationGateError`. | `m1/data/recent_test_set.csv`; `m1/reports/CONTAMINATION_CONTROL.md`; `results/M1-009/{summary.json,validation_report.json,final_audit.json,contamination_check.json,model_cutoffs.json}` |
| M1-010 | TESTED / FROZEN (approval PENDING-EXTERNAL Q-09) | `protocol-m1-v1` status `FROZEN`, frozen 2026-12-20; `config/m3/targets.yaml` SHA-256 `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`; protocol report SHA-256 `514b52fe941b000ab89eedee675ede4595f549963555ae62544d130e21f48c1e`; annotated tag `protocol-m1-v1` resolves to commit `392afd99e5691a83207c9e6475e9c986dd0c2cba` (subject `M1-010: frozen evaluation protocol and targets (protocol-m1-v1)`), local and remote; validator 13/13 pass; 8 dataset rows with 5 blocked at active 0/0/0, active `limitgen` 0/3485/3561, `recent_test` 0/0/50, `own_corpus` 0/13/13; H1–H5 all `PROPOSED_PENDING_APPROVAL` / `NOT_RUN`; approval `approved=false` and all approval fields null; proposed GPU cap 61.0 GPU-h, active 0.0; no pilot (`pilot_run_exists=false`, `empirical_half_width=null`). | `config/m3/targets.yaml`; `m1/reports/PROTOCOL.md`; `src/csmc07/targets.py`; `m1/scripts/validate_protocol.py`; `results/M1-010/{protocol_validation.json,validation_console.txt}` |
| M1-011 | TESTED | 6 deterministic script-generated data cards + summary; 27/27 source invariants true; no timestamps in cards; `--check` regenerates and compares card/summary bytes; all cards state "No team or guide approval is claimed."; generator SHA-256 `8e2ed9adb1f6357b23003c11593ce0962aa07a1fe2a2f94e317837b5b7c41440`; summary SHA-256 `8d60fcd47f95967ddf31fcb3c7269fe6915aa62c2f32630fad75eb13cad7e621`. | `m1/data_cards/*.md`; `m1/scripts/make_data_cards.py`; `results/M1-011/{cards_summary.json,check_console.txt,generate_console.txt}` |
| M1-008 | TESTED (this task) | Closure report exists and contains all required sections, M1-R1…M1-R6 traceability tokens, all required artefact paths, and no-approval statement; closure verifier checks 15/15 pass; closure tests execute successfully; machine-readable closure payload records requirements, artefact index and blockers. | `m1/reports/M1_CLOSURE.md`; `m1/scripts/check_m1_closure.py`; `tests/unit/test_m1_closure.py`; `results/M1-008/{closure_validation.json,verification_console.txt,test_log.txt}` |

### 1.3 Key hashes and counts verified at closure

- **Frozen targets:** `config/m3/targets.yaml` SHA-256
  `42b95bcbcc06a466816fc90df3d76c2857b8498f08177d4da2581da5e32850ad`
  (41,975 bytes canonical LF); protocol report SHA-256
  `514b52fe941b000ab89eedee675ede4595f549963555ae62544d130e21f48c1e`.
- **Recent test CSV:** `m1/data/recent_test_set.csv` SHA-256
  `f7df5529506efb13417f5b2b4e5a3b1a8379c8ed6146851ec093a5fa9b759cc5`
  (28,460 bytes), 50 rows.
- **LimitGen:** JSONL SHA-256
  `5c53b0701f1b01cf69bd80611e69827ec73fb679b435861fa2e4b4ff03f17e70`
  (6,253,632 bytes; 7,046 items); split manifest SHA-256
  `c41b4f3360f4f6f8267aaa6025a1aad6e98469110a5eba42427975d8fddf4a75`
  (1,442 papers).
- **BAGELS:** ID-only manifest SHA-256
  `358b21e5174292c2950ff2d6b25fba535095f05fde93d442c5123961e5719358`
  (13,986 rows: dev 6,993 / test 6,993; fields `item_id`, `folder`, `split`,
  `seed`, `source_revision`; no content).
- **Seed corpus:** 26 OK-licensed papers; parser test 16; gap dev/test 13/13
  with overlap 0; synthesis 21.
- **Data cards:** all 6 cards and summary are generated by
  `m1/scripts/make_data_cards.py` from tracked sources; hashes are recorded in
  section 4.1 and `results/M1-011/cards_summary.json`.

---

## 2. Official M1 requirement traceability (M1-R1…M1-R6)

**Mapping note (source interpretation).**
`project-plan/docs/OFFICIAL_REQUIREMENTS.md` §2 (revised 2026-12-18) lists M1 as
`1.1` arXiv/PubMed long-summarisation subset · `1.2` SciTLDR, Multi-XScience ·
`1.3` BAGELS and LimitGen splits · `1.4` Recent-paper test set with
**contamination control** · `1.5` **Numeric targets**; **Deliverable: protocol
+ data cards**. It does not define literal identifiers `M1-R1`…`M1-R6`. The
addendum to `project-plan/tasks/M1_EXECUTION_TASKS.md` maps M1-005/006 → 1.1–1.2
decisions, M1-007 → 1.3, M1-009 → 1.4, M1-010 → 1.5, M1-011 → data cards. For
this closure report, **M1-R1 = 1.1, M1-R2 = 1.2, M1-R3 = 1.3, M1-R4 = 1.4,
M1-R5 = 1.5, M1-R6 = Deliverable: protocol + data cards**. The task-file
reference to `M1-R1…R6 (OFFICIAL_REQUIREMENTS §2)` is stale wording; the
read-only `project-plan/` source was not edited. Each row below states status
and evidence links; statuses use only the approved vocabulary.

| Req | Official wording (§2) | Completion criterion (`MODULE_COMPLETION_CRITERIA` M1) | Status at closure | Evidence links | Remaining blocker / gap |
|---|---|---|---|---|---|
| **M1-R1** | 1.1 arXiv/PubMed long-summarisation subset | loaders + frozen subsets + stats for arXiv/PubMed subset (TESTED; leakage test) | **PENDING-EXTERNAL** — decision/card/registry complete; dataset content blocked by UNKNOWN licence | `m1/reports/DATASET_DECISIONS.md`; `m1/data_cards/arxiv_pubmed_subset.md`; `results/M1-002/registry_check.json`; `results/M1-011/cards_summary.json`; `m1/data/licence_registry.yaml` | Dataset-level licence is `UNKNOWN` for `arxiv` and `pubmed`; registry permits are false; `use=none`; active sizes 0/0/0; no dataset content downloaded; no leakage test on dataset content because content is blocked. Published split totals are recorded in the card (`322,961 / 13,069 / 13,098` combined; HF revision `ebf46851f7c2d994773a7076a472deeeb434361c`), not active data. |
| **M1-R2** | 1.2 SciTLDR, Multi-XScience | loaders + frozen subsets + stats for SciTLDR and Multi-XScience (TESTED; leakage test) | **PENDING-EXTERNAL** — decision/cards complete; dataset content blocked by UNKNOWN licence | `m1/reports/DATASET_DECISIONS.md`; `m1/data_cards/scitldr.md`; `m1/data_cards/multixscience.md`; `results/M1-001/external_checks.json`; `results/M1-002/registry_check.json` | Dataset-level licence is `UNKNOWN` for both `scitldr` and `multixscience`; `use=none`; active sizes 0/0/0; no content downloaded. Multi-XScience published split metadata (30,369 / 5,066 / 5,093; total 40,528) and `license: unknown` were independently confirmed via live HF metadata on 2026-12-18 (`results/M1-001/external_checks.json`); SciTLDR legacy inspection report is absent on this branch and only metadata/licence decision is recorded. No dataset content leakage test is possible while blocked. |
| **M1-R3** | 1.3 BAGELS and LimitGen splits | loaders + split manifests + label mapping, or documented PENDING-EXTERNAL blocker | **TESTED (LimitGen) / PENDING-EXTERNAL (BAGELS content)** | `m1/reports/M1_007_GAP_EVAL_DECISION.md`; `m1/LABEL_MAPPING.md`; `m1/data_cards/limitgen.md`; `m1/data_cards/bagels.md`; `results/M1-007/external_eval_summary.json`; `results/M1-007/bagels_split_summary.json`; `m1/data/{limitgen_split_manifest.csv,external_limitations_eval.jsonl,bagels_split_manifest.csv}` | LimitGen (`CC-BY-4.0`) loader/splits/label mapping TESTED: 1,442 papers (syn 221/221, human 500/500), 7,046 items, 4,662 mapped / 2,384 null, labels Dataset/Evaluation/Methodological only. BAGELS is blocked by `UNKNOWN/PENDING-EXTERNAL` licence: fail-closed loader raises `DatasetLicenceError`, `content_downloaded=false`, only ID-only manifest (13,986 IDs, dev/test 6,993/6,993) exists; no text/abstract content and no label mapping on content. Documented blocker satisfies the "or documented PENDING-EXTERNAL blocker" alternative for BAGELS, not a content clearance. |
| **M1-R4** | 1.4 Recent-paper test set with **contamination control** | CSV + contamination report + automated date/overlap tests (**VALIDATED**) | **TESTED** (local validation complete; **VALIDATED not claimed**; full contamination validity **PENDING-EXTERNAL**, Q-07) | `m1/reports/CONTAMINATION_CONTROL.md`; `m1/data_cards/recent_test.md`; `m1/data/recent_test_set.csv`; `results/M1-009/{summary.json,validation_report.json,final_audit.json,contamination_check.json,model_cutoffs.json}` | 50 accepted papers (CSV SHA-256 `f7df55…`), 45/45 validator checks and 6/6 final audit checks pass; cutoff `2026-10-30T04:34:32Z`; local overlap tests pass. **Gap to VALIDATED:** Q-07 Ollama tag/cutoff unresolved → `valid_for_all_evaluated_models=false`, gate `PARTIAL`, `m3_112_full_claim_permitted=false`; `require_full_contamination_validity` raises `ContaminationGateError`. Local checks cannot exclude closed-model/closed-corpus contamination; caveat remains required. Re-run identity + substantive 8-gram overlap checks against every future M3 train/val manifest before training. |
| **M1-R5** | 1.5 **Numeric targets** | `PROTOCOL.md` + `targets.yaml` frozen and tagged before M3 training; approval PENDING-EXTERNAL if unsigned | **FROZEN and TESTED; approval PENDING-EXTERNAL (Q-09)** | `m1/reports/PROTOCOL.md`; `config/m3/targets.yaml`; `results/M1-010/{protocol_validation.json,validation_console.txt}`; tag `protocol-m1-v1` → commit `392afd99e5691a83207c9e6475e9c986dd0c2cba` | `protocol-m1-v1` frozen/tagged and validator 13/13 pass (targets SHA `42b95b…`). Q-09 approval fields blank/null and `approved=false`; H1–H5 `PROPOSED_PENDING_APPROVAL` / `NOT_RUN`; no hypothesis is an achieved result. Q-10 proposed 61.0 GPU-h cap unapproved (active 0.0; no local GPU); Q-06b fine-tune mode/checkpoints unresolved; no pilot CI (`pilot_run_exists=false`, `empirical_half_width=null`); M3-104 must later freeze equal-budget recipe in `config/m3/protocol.yaml` and tag `protocol-v1`. |
| **M1-R6** | **Deliverable: protocol + data cards** | script-generated cards; licence registry complete | **TESTED**; five dataset licences still `UNKNOWN` (registry review PENDING-EXTERNAL/PENDING-HUMAN) | `m1/reports/PROTOCOL.md`; `m1/data_cards/{arxiv_pubmed_subset,scitldr,multixscience,bagels,limitgen,recent_test}.md`; `m1/scripts/make_data_cards.py`; `m1/data/licence_registry.yaml`; `results/M1-011/{cards_summary.json,check_console.txt,generate_console.txt}`; `results/M1-002/registry_check.json` | Six cards are script-generated (27/27 source invariants, `--check` passes, deterministic LF hashes); no card claims approval. Registry contains 6 datasets + 8 papers but `arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels` are `UNKNOWN` and not human-cleared; only `limitgen` is dataset-level `CC-BY-4.0`; `recent_test` and `own_corpus` are per-paper OK only. Registry is complete as a fail-closed record, not as human-approved clearances. |

**Status vocabulary separation:** no M1 requirement is claimed `VALIDATED`;
`M1-R1`, `M1-R2` and the BAGELS part of `M1-R3` remain `PENDING-EXTERNAL`;
`M1-R4` remains `TESTED` pending Q-07 full contamination validity; `M1-R5`
remains `TESTED`/frozen with Q-09 approval `PENDING-EXTERNAL`; `M1-R6` remains
`TESTED` with licence reviews `PENDING-EXTERNAL`/`PENDING-HUMAN`. No signature
or date exists for any approval, so no item is reported as approved.

---

## 3. Status separation: completed, tested, validated, pending-external

### 3.1 Completed (deliverable artefacts exist and are recorded)

- M1-001 legacy audit report and evidence (`m1/reports/M1_AUDIT.md`,
  `results/M1-001/`).
- M1-002 licence registry/gate (`m1/data/licence_registry.yaml`,
  `src/csmc07/licences.py`).
- M1-003/M1-004 shortlist licence check and full-text inspection
  (`m1/data/{shortlist_licence_check.csv,shortlist_final.csv}`,
  `m1/reports/M1_SHORTLIST_APPROVAL.md`).
- M1-005 frozen seed corpus manifest (`m1/data/corpus_manifest.csv`,
  `src/csmc07/manifest.py`).
- M1-006 dataset decision record (`m1/reports/DATASET_DECISIONS.md`,
  `results/M1-006/decisions_check.json`).
- M1-007 LimitGen eval set/splits/mapping and fail-closed BAGELS ID-only
  manifest (`m1/LABEL_MAPPING.md`, `m1/reports/M1_007_GAP_EVAL_DECISION.md`,
  `m1/data/{external_limitations_eval.jsonl,limitgen_split_manifest.csv,bagels_split_manifest.csv}`,
  `src/csmc07/data/`).
- M1-009 frozen recent-paper test set, contamination report, model cutoff
  config, validator and final audit (`m1/data/{recent_test_set.csv,model_cutoff_sources.yaml}`,
  `m1/reports/CONTAMINATION_CONTROL.md`, `results/M1-009/`).
- M1-010 frozen protocol and machine-readable targets (`config/m3/targets.yaml`,
  `m1/reports/PROTOCOL.md`, `results/M1-010/`).
- M1-011 deterministic data cards and generator (`m1/data_cards/*.md`,
  `m1/scripts/make_data_cards.py`, `results/M1-011/`).
- M1-008 this closure report, closure verifier, closure tests, and
  `results/M1-008/` evidence.

"Completed" here means the task deliverable exists and is linked below; it does
not mean a human approved it or that the official requirement reached
`VALIDATED`.

### 3.2 Tested (automated tests/checks with saved evidence)

- M1-001 … M1-011 are each recorded `TESTED` (or `TESTED` with stated
  `PENDING-EXTERNAL` sub-status) in `STATUS.md` and have saved evidence under
  `results/<task>/`.
- M1-008 closure verification: **15/15** checks pass in
  `results/M1-008/closure_validation.json`; 8 closure tests in
  `tests/unit/test_m1_closure.py`; full suite **313 passed, 5 skipped** logged
  in `results/M1-008/test_log.txt`.
- Other executed evidence checks: M1-006 decisions check 0 errors; M1-009
  validator 45/45 and final audit 6/6; M1-010 protocol validator 13/13;
  M1-011 data-card generator 27/27 source invariants and `--check` byte match;
  M1-007 LimitGen/BAGELS summary evidence matches tracked files.

### 3.3 Validated

- **None claimed for M1.** No M1 task has `VALIDATED` in `STATUS.md`; no M3
  experiment/evaluation has been run and no M3 metric or hypothesis outcome
  exists (`H1–H5` are `NOT_RUN`). In particular, the M1-R4 completion criterion
  says `VALIDATED`, but closure deliberately stays at `TESTED` because full
  contamination validity is blocked by Q-07 and local overlap checks cannot
  exclude closed-model/closed-corpus contamination.

### 3.4 Pending-external / pending-human

- **PENDING-EXTERNAL / PENDING-HUMAN:** five dataset licences `UNKNOWN`
  (`arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels`); M1-004 shortlist
  approval `PENDING-HUMAN` (30/30 rows, 6 provisional `Y`); M1-006 dataset
  decision human sign-off `PENDING-HUMAN`; Q-09 numeric-target approval
  `PENDING-EXTERNAL` (blank/null); Q-07 Ollama cutoff `PENDING-EXTERNAL`;
  Q-10 GPU budget unresolved; Q-06b fine-tune mode/checkpoints unresolved; Q-05
  BAGELS base-paper guide confirmation `PENDING-HUMAN`; Q-03 PR #1/branch
  handling unresolved; no pilot CI (`PENDING-EXTERNAL`). Cross-module M2/M3
  blockers (returned by closure verifier and detailed in section 6): live
  GROBID TEI `PENDING-EXTERNAL` (Docker daemon not running), papermage M2-031
  mandatory adapter/comparison not yet implemented/run, Semantic Scholar live
  smoke `PENDING-EXTERNAL` (HTTP 429 unauthenticated), M3 train/val overlap
  recheck required, Q-07 contamination gate `PARTIAL`.

---

## 4. Closure verifier checks and data-card evidence

### 4.1 Closure verifier (`m1/scripts/check_m1_closure.py`)

Command: `python m1/scripts/check_m1_closure.py`
Output: `results/M1-008/closure_validation.json`
Console: `results/M1-008/verification_console.txt`

| # | Check name | Expected result | What it verifies |
|---:|---|---|---|
| 1 | `required_artefacts_exist` | PASS | All paths in the closure artefact index plus this report exist on disk. |
| 2 | `closure_report_has_requirements_and_artefact_index` | PASS | This report contains M1-R1…M1-R6, 1.1…1.5, "Deliverable: protocol + data cards", required headings, all artefact paths, closure output paths, and a no-approval marker. |
| 3 | `registry_matches_fail_closed_decisions` | PASS | Registry has 6 datasets / 8 papers; 5 UNKNOWN and only LimitGen `CC-BY-4.0`; unknown evaluation permits false; settings `evaluation_datasets == ["limitgen"]`. |
| 4 | `decisions_check_m1_006_passes` | PASS | M1-006 decisions check passed with 0 errors; LimitGen `gap-eval`, five other datasets `none`. |
| 5 | `seed_corpus_manifest_consistent` | PASS | 26 OK rows, PDF SHA-256 present, 13/13 gap dev/test disjoint, parser test 16, synthesis 21, unique IDs. |
| 6 | `shortlist_licence_and_approval_pending_human` | PASS | 30 licence rows OK 19 / RESTRICTED 11 / UNKNOWN 0; 30 final rows, no empty cells, Y 6 / N 24; all approvals `PENDING-HUMAN`. |
| 7 | `limitgen_gap_eval_evidence_consistent` | PASS | 7,046 JSONL items = 4,662 mapped + 2,384 null; three allowed labels only; 1,442 split papers; recorded hashes match tracked files. |
| 8 | `bagels_id_only_blocked_consistent` | PASS | `content_downloaded=false`; `DatasetLicenceError` gate; 13,986 rows dev/test 6,993/6,993; five ID-only fields, no text/abstract; manifest hash matches. |
| 9 | `recent_test_validation_and_final_audit_pass` | PASS | 50 rows all test/OK/has abstract; min submission after cutoff; cutoff/date/margin exact; CSV hash matches; validator 45/45 and final audit 6/6 pass. |
| 10 | `recent_test_contamination_gate_blocks_full_claim` | PASS | Gate `PARTIAL`; `valid_for_all_evaluated_models=false`; `full_contamination_validity=false`; `m3_112_full_claim_permitted=false`; closed-model caveat true; `require_full_contamination_validity` raises; 25 pairwise pairs; 13 overlap rejections; 131 checked. |
| 11 | `protocol_targets_frozen_and_validation_passes` | PASS | Targets SHA `42b95b…`; validator 13/13; summary SHA matches; status FROZEN; local tag `protocol-m1-v1` exists and points to an `M1-010:` commit. |
| 12 | `protocol_no_approval_and_hypotheses_proposed` | PASS | Approval `PENDING-EXTERNAL`, `approved=false`, seven approval fields null; 5 hypotheses proposed/NOT_RUN; active GPU 0.0, proposed cap 61.0; compute status proposed. |
| 13 | `data_cards_script_generated_and_hashes_match` | PASS | 6 cards in order; summary `all_checks_passed=true`, 27/27 checks; targets SHA matches; each card's canonical SHA matches summary; all cards and this report carry the no-approval sentence. |
| 14 | `no_fabricated_approval_claim` | PASS | No `"approved": true` in key closure evidence; Q-09 `approved=false`. |
| 15 | `m1_001_claim_audit_recorded` | PASS | M1-001 claim count 28 with matches `NA 17`, `Y 10`, `N 1`. |

The machine-readable payload also embeds the M1-R1…M1-R6 requirement map,
the full artefact index, and the blocker dictionary (Q-03, Q-05, Q-06b, Q-07,
Q-09, Q-10, licences, shortlist, M1-006, recent-test handoff, CI width,
M2-022/023, M2-031, Semantic Scholar).

### 4.2 M1-011 data-card artefact hashes

Canonical LF SHA-256 values from `results/M1-011/cards_summary.json`
(regeneration verified by `python m1/scripts/make_data_cards.py --check
--summary results/M1-011/cards_summary.json`):

| Card | Path | SHA-256 | Bytes |
|---|---|---|---:|
| arXiv/PubMed subset | `m1/data_cards/arxiv_pubmed_subset.md` | `10a3073d250daf4f52a72c1946d0ce6ae3327e2cbbd5d84ef09b2fe471e89ba4` | 15,930 |
| SciTLDR | `m1/data_cards/scitldr.md` | `a93d0abfbbebbb65e1740e93dcf4d2ef6dc7e113a8f55dfb4774447bb86796df` | 11,979 |
| Multi-XScience | `m1/data_cards/multixscience.md` | `b265f10e5ff6b3a0de549e729fa96590331f185234b13f8b25ac6e86d27d31ea` | 11,400 |
| BAGELS | `m1/data_cards/bagels.md` | `a0dea691b5524e59eed3de65979a9f219c7c0b0d000820d0955aecc77b9f87fb` | 12,709 |
| LimitGen | `m1/data_cards/limitgen.md` | `3ea6ed78855d9e2b63a1d4fdd140bc6a2822959eeb9a432313fa37bc1dc3b344` | 15,729 |
| Recent test | `m1/data_cards/recent_test.md` | `4d44b379ad24c55707a89e826e82dde9aa9fb5f242020d47c4c2f97df8ff12aa` | 20,768 |

Generator: `m1/scripts/make_data_cards.py` SHA-256
`8e2ed9adb1f6357b23003c11593ce0962aa07a1fe2a2f94e317837b5b7c41440`.
Summary: `results/M1-011/cards_summary.json` SHA-256
`8d60fcd47f95967ddf31fcb3c7269fe6915aa62c2f32630fad75eb13cad7e621`.
`.gitattributes` pins LF for `m1/data_cards/*.md`,
`results/M1-011/cards_summary.json`, and `m1/scripts/make_data_cards.py`; the
generator hashes tracked text inputs as canonical LF bytes (CRLF→LF) so values
are stable across Windows/Linux checkouts.

---

## 5. Mismatches and defects found

These are the mismatches/defects discovered during the M1 audit and closure
checks. Legacy files under `Gnana Prasuna/` were left untouched; new M1
artefacts under `m1/` supersede legacy outputs where noted.

| ID | Finding / mismatch | Evidence | Closure treatment / status |
|---|---|---|---|
| D-01 | **BAGELS NeurIPS count conflict.** Legacy BAGELS report lists three NeurIPS folders 404 + 2,830 + 4,239 = **7,473** JSON files (and 13,986 total), while legacy selection matrix cites **7,069** JSON files across two folders, omitting `NeurIPS_with_cited` (404). | `m1/reports/M1_AUDIT.md` §4; `results/M1-001/claims_check.json`; `results/M1-007/bagels_split_summary.json` | **Resolved for tracked M1 artefacts:** M1-007 pinned HF revision `cf1c39780540695b86e20950fdcdc465e01fe496` and listing 13,988 files = 2 root files + 13,986 JSON items across 8 folders (455/2,557/287/2,440/404/2,830/4,239/774); dev/test 6,993/6,993 ID-only. Legacy report/matrix not edited. |
| D-02 | **Sampling-count conflict.** M1.1 legacy report says "three records sampled per split"; legacy `M1_1_Dataset_Card.md` says one sample per split; historical run logs are absent. | `m1/reports/M1_AUDIT.md` §4; `results/M1-001/claims_check.json` (claim row NA) | **Unresolved legacy documentation inconsistency**; not used in any new M1 claim. M1-011 cards record published split totals and pinned HF revisions instead of legacy sampling statements. |
| D-03 | **Environment drift.** Legacy Dataset Card records `datasets 3.6.0` / Windows 11, while current `requirements.lock` pins `datasets==3.0.1`; historical inspection runs are not reproducible from repo state alone. | `m1/reports/M1_AUDIT.md` §4; `results/M1-001/claims_check.json` | **Recorded, not rewritten.** Current environment pins are tracked; M1-011 cards cite pinned revisions/evidence rather than legacy environment claims. |
| D-04 | **Shortlist CSV quoting defect and non-reproducible manual labels.** Legacy `m1_4_manual_review_shortlist.csv` row `2610.09529` has appended note text inside its `abstract` field and an extra quote/comma (CSV quoting bug); re-running the legacy generator resets all 30 manual decisions to `PENDING`/blank. | `m1/reports/M1_AUDIT.md` §4; `results/M1-001/claims_check.json` (the single `N` match); `m1/reports/M1_SHORTLIST_APPROVAL.md` | **Superseded by clean M1 outputs:** `m1/data/shortlist_licence_check.csv` (30 rows, 0 UNKNOWN) and `m1/data/shortlist_final.csv` (30 rows, 26 columns, 0 empty cells); manual labels remain human provenance with all approvals `PENDING-HUMAN`. Legacy file untouched. |
| D-05 | **Hard-coded legacy report generators.** Legacy BAGELS, LimitGen, and selection-matrix report scripts contain hard-coded counts/text (no data inputs); rerun verifies only template reproduction, not remote dataset counts. | `m1/reports/M1_AUDIT.md` §2–§4; `results/M1-001/rerun_summary.json` | **Superseded:** M1-007 produces LimitGen items/splits from fetched revision-pinned files; M1-011 cards are generated from tracked evidence with 27 source invariants; M1-006 decision record links evidence. |
| D-06 | **Legacy licence registry minimal.** `licence_registry.csv` has only 2 rows (one PubMed pilot, one arXiv example) and is not a dataset-level registry. | `m1/reports/M1_AUDIT.md` §4; `results/M1-001/claims_check.json` | **Superseded:** M1-002 creates `m1/data/licence_registry.yaml` (6 datasets + 8 papers) with UNKNOWN never guessed and fail-closed permits; registry check passes. |
| D-07 | **Non-idempotent PubMed mutators.** Legacy `classify_pubmed_licenses.py` and `create_pubmed_compatibility_review.py` overwrite later, more cautious licence/compatibility columns if re-run; committed CSV/report reflect the later state. | `m1/reports/M1_AUDIT.md` §2, §4 | **Recorded; legacy scripts not modified or relied on.** M1-002 registry is the authority for clearance; no PubMed dataset clearance is claimed (UNKNOWN). |
| D-08 | **Legacy Multi-XScience Markdown escaping.** `M1_2_MULTIXSCIENCE_INSPECTION_REPORT.md` is committed with escaped Markdown (`\#`, `\-`, `\_`). | `m1/reports/M1_AUDIT.md` §4; `results/M1-001/external_checks.json` | **Superseded for new documentation:** M1-011 `m1/data_cards/multixscience.md` is clean Markdown; counts (30,369 / 5,066 / 5,093; total 40,528) and `license: unknown` independently confirmed live HF metadata on 2026-12-18. |
| D-09 | **SciTLDR legacy inspection report absent.** On `agent/m0-m3` there is no SciTLDR legacy inspection report, only the uninspected HF-streaming script (`NOT-RERUN`). | `m1/reports/M1_AUDIT.md` §4; `m1/reports/M1_AUDIT.md` §2; `results/M1-002/registry_check.json`; `results/M1-006/decisions_check.json` | **Recorded; fail-closed decision:** SciTLDR licence `UNKNOWN`, `use=none`, active 0/0/0; M1-006 decision and M1-011 card document this without inventing an inspection or licence. |
| D-10 | **BAGELS ACL 2023 README vs JSON count.** Legacy licence review cites BAGELS README "3,013 ACL 2023 papers" while saved JSON folder counts sum 3,012 (455 + 2,557); README not re-fetched in closure. | `m1/reports/M1_AUDIT.md` §3; `results/M1-007/bagels_split_summary.json` | **Legacy documentation difference remains recorded, not resolved as content:** pinned M1-007 listing has 3,012 ACL_23 JSON items and no content was downloaded; licence remains `UNKNOWN/PENDING-EXTERNAL`; no licence conclusion depends on this count. |
| D-11 | **Task-spec identifier mismatch.** M1-008 acceptance cites `M1-R1…R6 (OFFICIAL_REQUIREMENTS §2)`, but `OFFICIAL_REQUIREMENTS.md` §2 uses 1.1–1.5 plus "Deliverable: protocol + data cards" and contains no literal M1-R1…R6 identifiers. | `project-plan/tasks/M1_EXECUTION_TASKS.md` M1-008; `project-plan/docs/OFFICIAL_REQUIREMENTS.md` §2 | **Resolved by explicit mapping in section 2 of this report** (M1-R1=1.1, M1-R2=1.2, M1-R3=1.3, M1-R4=1.4, M1-R5=1.5, M1-R6=Deliverable). Read-only plan not edited; closure verifier checks both sets of tokens. |

---

## 6. Open human items and blockers before M2/M3 integration

Nothing in this section is approved, waived, or silently bypassed. Every item
below remains open until a human records the required evidence or the external
dependency becomes available. These are also stored in the `blockers` field of
`results/M1-008/closure_validation.json`.

### 6.1 Human approvals, sign-offs, and licence items

| Item | Status | Exact blocker / required human action | Evidence |
|---|---|---|---|
| **Q-09 numeric targets approval** | **PENDING-EXTERNAL** (approval blank/null) | `targets.yaml` has `approval_status: PENDING-EXTERNAL`, `approved: false`, and null `team_approver`, `team_signature`, `team_date`, `guide_approver`, `guide_signature`, `guide_date`, `approval_record_path`. A human with authority must review `PROTOCOL.md`/H1–H5 and record a signed, dated approval record before any target may be called approved. Until then every target is a proposed hypothesis (`PROPOSED_PENDING_APPROVAL`, `NOT_RUN`); no target is achieved. | `config/m3/targets.yaml` §approval; `m1/reports/PROTOCOL.md` §4, §9; `results/M1-010/protocol_validation.json` |
| **Q-10 GPU/Colab/Kaggle budget** | **PENDING-EXTERNAL** / unresolved | Proposed cap is 61.0 GPU-h (60 runs + 1 pilot) and is not approved; active allocation is 0.0 GPU-h. Laptop has 16 GB RAM and no GPU. Team/human must confirm budget and GPU runtime before training; unrun cells must stay `PENDING-GPU-RUN`/`PENDING-EXTERNAL` with exact commands and no fabricated metrics. | `config/m3/targets.yaml` compute_budget; `m1/reports/PROTOCOL.md` §7, §9; `results/M1-010/protocol_validation.json` summary |
| **Q-06b fine-tune mode / checkpoints** | unresolved (**PENDING-EXTERNAL** / human decision) | Exact checkpoints and equal-budget PEFT/full fine-tuning recipe are unresolved. M3-104 must later freeze the equal-budget recipe in `config/m3/protocol.yaml` and tag `protocol-v1` with guide OK; it must be distinct from M1's `protocol-m1-v1`. No M3 training may start before the pre-registration is frozen. | `m1/reports/PROTOCOL.md` §5, §9; `config/m3/targets.yaml` protocol_tags; `project-plan/docs/TECHNOLOGY_DECISIONS.md` |
| **Q-07 Ollama model tag / cutoff** | **PENDING-EXTERNAL** | "The Ollama model tag is not selected yet (Q-07). No card-stated knowledge/pretraining cutoff can be recorded until a human/team chooses the tag and verifies its model card; any selected LLM whose stated cutoff is later than the computed M1-009 cutoff requires recomputation and re-collection of the recent test set before M3-112 claims." As a result `all_evaluated_model_cutoffs_recorded=false`, `valid_for_all_evaluated_models=false`, contamination gate `PARTIAL`, `m3_112_full_claim_permitted=false`. Human/team must select the M3-110 Ollama tag, verify its model card, record cutoff/source in `m1/data/model_cutoff_sources.yaml`; if later than `2026-10-30T04:34:32Z`, recompute/re-collect/revalidate. | `results/M1-009/model_cutoffs.json` `pending_model_cutoffs`; `m1/data/model_cutoff_sources.yaml`; `m1/reports/CONTAMINATION_CONTROL.md` §9; `config/m3/targets.yaml` contamination_control |
| **UNKNOWN dataset licences** (`arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels`) | **PENDING-EXTERNAL / PENDING-HUMAN** | Registry status `UNKNOWN` for 5 datasets; permits are false; `use=none`; active sizes 0/0/0; only `limitgen` is dataset-level cleared `CC-BY-4.0` (gap-eval). A human must record a known licence with evidence in `m1/data/licence_registry.yaml` before any content download/use; never guess a licence. BAGELS loader stays fail-closed (`DatasetLicenceError`) and no BAGELS content is downloaded. `recent_test` and `own_corpus` are per-paper `OK` only. No restricted PDFs or unknown-licence dataset content may be committed. | `m1/data/licence_registry.yaml`; `results/M1-002/registry_check.json`; `results/M1-006/decisions_check.json`; `m1/reports/DATASET_DECISIONS.md` §4–§5 |
| **M1-004 shortlist approval** | **PENDING-HUMAN** | All 30 rows in `m1/data/shortlist_final.csv` have `approved_by=PENDING-HUMAN` and `approval_date=PENDING-HUMAN`; 6 provisional `Y` (2609.05505, 2609.19601, 2609.17291, 2609.22248, 2608.07250, 2608.26145) still require a human to review and sign/date `m1/reports/M1_SHORTLIST_APPROVAL.md` and replace those cells before corpus use. 11 `RESTRICTED` papers are not approved. No approval is claimed. | `m1/data/shortlist_final.csv`; `m1/reports/M1_SHORTLIST_APPROVAL.md`; `results/M1-004/summary.json` |
| **M1-006 dataset decision sign-off** | **PENDING-HUMAN** | Human sign-off block in `m1/reports/DATASET_DECISIONS.md` §5 is blank (`PENDING-HUMAN`). Any change to `use` for UNKNOWN-licensed datasets requires a human-recorded licence in `m1/data/licence_registry.yaml` first, then a human decision/sign-off. | `m1/reports/DATASET_DECISIONS.md` §5; `results/M1-006/decisions_check.json` |
| **Q-05 BAGELS base-paper guide confirmation** | **PENDING-HUMAN** | M0-005 recommends BAGELS as base paper but guide confirmation is not recorded (`PENDING-HUMAN`); BAGELS dataset content/licence is separately blocked (UNKNOWN). | `STATUS.md` M0-005; `m0/BASE_PAPER_DECISION.md` |
| **Q-03 PR #1 / branch handling** | unresolved (**PENDING-EXTERNAL** / team decision) | Open PR #1 (`gnana/m1-m5-update` → `main`) contains partial M1 drafts and an M5 starter; `docs/PLAN_DELTAS.md` D-01 says do not merge PR #1 or copy M5 code without team direction. Team must decide how to reconcile branches before integration. | `docs/PLAN_DELTAS.md` §1, D-01; `STATUS.md` INT-000 |
| **Human review of M1 deliverables (Review I)** | **PENDING-HUMAN** | No team/guide approval signature/date is recorded for M1 protocol, data cards, shortlist, dataset decisions, or numeric targets. This closure report and every data card explicitly make no approval claim. | `m1/reports/PROTOCOL.md` §9; `m1/data_cards/*.md`; this report |

### 6.2 Technical and integration blockers before M2/M3 integration

| Item | Status | Exact blocker / required action before integration |
|---|---|---|
| **M3 cannot start training** | **PENDING-EXTERNAL / PENDING-GPU-RUN** | No GPU locally (16 GB RAM, no GPU); Q-09/Q-10/Q-06b unresolved; frozen datasets blocked; M3-104 `protocol-v1` tag does not exist yet. Any M3 run without GPU access must be marked `PENDING-GPU-RUN`/`PENDING-EXTERNAL` with exact command; never fabricate metrics. M3-102/M3-104 must read sizes from frozen `config/m3/targets.yaml` and record its SHA-256. |
| **Recent-test handoff to M3-112 / full contamination validity** | **PENDING-EXTERNAL** (gate `PARTIAL`) | Q-07 blocks full validity; `require_full_contamination_validity` raises `ContaminationGateError`. Before any M3 fine-tuning, re-run identity (arXiv ID/title/DOI) and normalised substantive 8-gram overlap checks against **every** M3 train/val manifest and reject any match. M1 local checks used 37 reference PDFs; local overlap checks cannot exclude closed-model/closed-corpus contamination (e.g. C4/BooksCorpus/undisclosed corpora); the closed-model caveat remains required even if the code gate later opens. M3-112 must report n attempted/evaluated, per-parser success, metrics with 95% CI, and contamination-validity status; never claim full contamination-controlled validity until Q-07 resolved. |
| **CI width / no pilot** | **PENDING-EXTERNAL** | `pilot_run_exists=false`, `empirical_half_width=null`, `pilot_run=null`; only analytic sensitivity grid exists. Before any full M3 training/evaluation claim, run a pilot with the M3-111 metric/bootstrap harness on validation data, save per-document scores, compute empirical 95% bootstrap CI half-width (1000 resamples, seed 42) under `results/M3-111/` (or relevant `results/M3-*/`). If unacceptable, log protocol deviation and issue a new protocol version; never silently change sizes/targets. |
| **M2-022 / M2-023 live GROBID TEI** | **PENDING-EXTERNAL** | Docker daemon is not running; live TEI for the 4 reference PDFs has not been generated. Exact commands: `bash scripts/start_grobid.sh` then `python scripts/run_grobid_fixtures.py`. Mocked client tests (10) and synthetic TEI converter tests (18) pass, but official 2.1 section-split accuracy / live TEI remains pending until Docker/GPU-class environment runs it. |
| **M2-031 papermage (MANDATORY — official 2.2)** | **PENDING-EXTERNAL / not yet implemented-run** | `parsing/papermage_parser.py` adapter and M2-030 harness extension are not implemented/run yet. Papermage must appear as a third parser column in `docs/M2_PARSER_COMPARISON_REPORT.md` with the same metrics including section-split accuracy and failure notes; if it cannot be installed within the 1-day time-box, record exact install errors/versions tried, run whatever subset works, and flag the gap to the team — do not silently drop it. |
| **Semantic Scholar live access (M2-040/045/046)** | **PENDING-EXTERNAL** | Live S2 API returned HTTP 429 unauthenticated on 2026-12-18 (`docs/PLAN_DELTAS.md` D-04). Live smoke run / ≥10-paper citation-reference retrieval and `PaperLinks` cross-check against GROBID references remain pending an API key (`SEMANTIC_SCHOLAR_API_KEY` env var per conventions) or rate-limit availability. Client/mock tests are not a live validation. |
| **M2 deliverable / M1→M2 integration** | **PENDING-EXTERNAL** | Official M2 deliverable "parsed papers with related-paper links" requires live GROBID TEI + papermage comparison + Semantic Scholar links and M2-030 parser evaluation; none of those integration runs exists yet. M1 seed corpus manifest (26 OK-licensed papers, 16 parser-test IDs) is frozen and ready for INT-041-style integration, but blocked items above must close or be explicitly preserved as pending before claiming M2 completion. |
| **M2 → M3 integration dependency** | **PENDING-EXTERNAL** | M3 uses M1 splits/targets and M2 parsed sections; M1 targets are frozen, but parsed sections from live GROBID/papermage and any M3 train/val manifests do not yet exist. Before M3 training, verify every manifest against `m1/data/recent_test_set.csv` (50 papers) with identity + substantive 8-gram overlap checks, and keep all blocked datasets at active zero. |
| **Repository / licence hygiene** | ongoing guard | Do not edit or delete `Pavan/` or `Gnana Prasuna/`; do not rewrite `gap_engine.py`; no PDFs/datasets/weights/secrets committed (`data/`, `models/` ignored; only `tests/fixtures/tei/*.tei.xml` allowlisted); no restricted PDF redistribution; unknown licences stay `UNKNOWN`/`PENDING-EXTERNAL`; recent-test and own-corpus papers remain per-paper OK only. |

### 6.3 Checklist of every remaining blocker before M2/M3 integration

- [ ] Q-03: team decision on PR #1 / branch handling (`docs/PLAN_DELTAS.md` D-01).
- [ ] Q-05: guide confirmation of BAGELS base-paper choice (`PENDING-HUMAN`).
- [ ] Q-06b: decide fine-tune mode/checkpoints; M3-104 freeze `config/m3/protocol.yaml` + tag `protocol-v1` with guide OK.
- [ ] Q-07: select Ollama tag (M3-110), verify model card cutoff/source, update `m1/data/model_cutoff_sources.yaml`; recompute/re-collect recent test if cutoff later than `2026-10-30T04:34:32Z`.
- [ ] Q-09: human review/signature/date approval of protocol targets (currently blank/null, `approved=false`).
- [ ] Q-10: approve GPU/Colab/Kaggle budget (proposed 61.0 GPU-h cap unapproved; active 0.0).
- [ ] Licences: human-record known licences with evidence for `arxiv`, `pubmed`, `scitldr`, `multixscience`, `bagels` in `m1/data/licence_registry.yaml`; only `limitgen` currently cleared; never guess.
- [ ] M1-004: human sign-off/date for shortlist rows (all 30 `PENDING-HUMAN`; 6 provisional Y; 11 restricted not approved).
- [ ] M1-006: human sign-off of dataset decision record (`PENDING-HUMAN`).
- [ ] Recent-test handoff: M3 train/val manifests identity + substantive 8-gram overlap check against all 50 recent-test rows; keep closed-model caveat even after gate opens.
- [ ] Pilot CI: run M3-111 pilot on validation, save per-document scores + empirical 95% bootstrap CI half-width; no pilot currently (`empirical_half_width=null`).
- [ ] M2-022/023: start Docker GROBID and generate live TEI fixtures (`bash scripts/start_grobid.sh`, `python scripts/run_grobid_fixtures.py`).
- [ ] M2-031: implement/run mandatory papermage adapter + third parser column (or document exact install errors/versions in 1-day time-box).
- [ ] M2-040/045/046: resolve Semantic Scholar HTTP 429 (API key/rate limit) and run live retrieval/links smoke tests.
- [ ] M2-030 / M1→M2 / M2→M3: produce parser evaluation report (including papermage column), parsed papers with related-paper links, and verify M3 manifests/sections against frozen M1 targets and recent-test contamination rules.

### 6.4 Reproduction commands recorded by M1 evidence

These commands are recorded for traceability; they were used or documented by the
underlying M1 tasks. Closure verification itself needs no network.

```bash
python m1/scripts/check_m1_closure.py
python -m pytest
python m1/scripts/validate_protocol.py
python m1/scripts/make_data_cards.py --check --summary results/M1-011/cards_summary.json
python m1/scripts/validate_recent_test_set.py
python m1/scripts/audit_m1_009.py --live-sources
bash scripts/start_grobid.sh && python scripts/run_grobid_fixtures.py   # M2-022/023, needs Docker
```

---

## 7. Artefact index

All paths below are repository-relative, tracked (or generated evidence from
this closure run), and exist at closure. Paths marked "supporting evidence"
point to directories/files that back the counts summarised above.

### 7.1 Closure report, verifier, and evidence

| Path | Role |
|---|---|
| `m1/reports/M1_CLOSURE.md` | This M1-008 closure report; includes what was verified, mismatches, open human items/blockers, and artefact index. |
| `m1/scripts/check_m1_closure.py` | M1-008 closure verification script (15 named checks; writes JSON; exits non-zero on failure). |
| `tests/unit/test_m1_closure.py` | Automated M1-008 closure tests. |
| `results/M1-008/closure_validation.json` | Machine-readable closure output: 15 checks, requirement traceability map M1-R1…M1-R6, artefact index, blocker dictionary. |
| `results/M1-008/verification_console.txt` | Saved stdout/stderr console of `python m1/scripts/check_m1_closure.py`. |
| `results/M1-008/test_log.txt` | Saved full-suite `python -m pytest` execution log for M1-008. |
| `STATUS.md` | Task status ledger updated for M1-008 in the same commit. |
| `CHANGELOG.md` | Change log entry for M1-008 in the same commit. |

### 7.2 M1 reports and data artefacts

| Path | Role |
|---|---|
| `m1/reports/M1_AUDIT.md` | M1-001 re-audit report (legacy inventory, script reruns, claim audit, mismatches). |
| `m1/reports/DATASET_DECISIONS.md` | M1-006 dataset selection decision record (use/splits/sample/seed/licence/preprocessing, BL-005 recipe, human sign-off PENDING-HUMAN). |
| `m1/reports/M1_007_GAP_EVAL_DECISION.md` | M1-007 LimitGen/BAGELS gap-eval decision. |
| `m1/reports/CONTAMINATION_CONTROL.md` | M1-009 recent-paper test set and contamination-control report. |
| `m1/reports/PROTOCOL.md` | M1-010 frozen evaluation protocol and pre-registered targets (`protocol-m1-v1`). |
| `m1/reports/M1_SHORTLIST_APPROVAL.md` | M1-004 shortlist full-text inspection and approval record (approval `PENDING-HUMAN`). |
| `m1/LABEL_MAPPING.md` | M1-007 canonical gap-label mapping (ambiguous labels → null). |
| `m1/data_cards/arxiv_pubmed_subset.md` | M1-011 data card: arXiv/PubMed subset (blocked, UNKNOWN licence). |
| `m1/data_cards/scitldr.md` | M1-011 data card: SciTLDR (blocked, UNKNOWN licence). |
| `m1/data_cards/multixscience.md` | M1-011 data card: Multi-XScience (blocked, UNKNOWN licence). |
| `m1/data_cards/bagels.md` | M1-011 data card: BAGELS (ID-only manifest, fail-closed). |
| `m1/data_cards/limitgen.md` | M1-011 data card: LimitGen gap-eval (`CC-BY-4.0`). |
| `m1/data_cards/recent_test.md` | M1-011 data card: recent-paper test set (50 rows, contamination gate PARTIAL). |
| `m1/data/licence_registry.yaml` | M1-002 dataset/paper licence registry (6 datasets + 8 papers; 5 UNKNOWN, only LimitGen CC-BY-4.0). |
| `m1/data/shortlist_licence_check.csv` | M1-003 30-row shortlist licence check (OK 19 / RESTRICTED 11 / UNKNOWN 0). |
| `m1/data/shortlist_final.csv` | M1-004 30-row full-text inspection (26 cols, 0 empty, approvals PENDING-HUMAN). |
| `m1/data/corpus_manifest.csv` | M1-005 frozen seed corpus manifest (26 OK-licensed papers; parser/gap/synthesis flags). |
| `m1/data/limitgen_source_manifest.json` | M1-007 LimitGen source manifest (pinned revision, 12 fetched annotation files). |
| `m1/data/limitgen_split_manifest.csv` | M1-007 LimitGen paper-level split manifest (1,442 papers). |
| `m1/data/external_limitations_eval.jsonl` | M1-007 LimitGen eval items (7,046 items, mapped/null labels). |
| `m1/data/bagels_split_manifest.csv` | M1-007 BAGELS ID-only split manifest (13,986 IDs, dev/test 6,993/6,993; no text/abstract). |
| `m1/data/model_cutoff_sources.yaml` | M1-009 model/dataset cutoff sources and 48-hour margin rationale. |
| `m1/data/recent_test_set.csv` | M1-009 accepted recent-paper test set (50 rows, test only, per-paper OK). |
| `config/m3/targets.yaml` | M1-010 frozen protocol targets (SHA-256 `42b95b…`; tag `protocol-m1-v1`). |

### 7.3 M1 source modules and scripts

| Path | Role |
|---|---|
| `src/csmc07/licences.py` | M1-002 programme licence gate and registry loader. |
| `src/csmc07/manifest.py` | M1-005 manifest validator. |
| `src/csmc07/targets.py` | M1-010 targets loader/structural validator. |
| `src/csmc07/data/bagels.py` | M1-007 BAGELS fail-closed loader (`DatasetLicenceError`). |
| `src/csmc07/data/limitgen.py` | M1-007 LimitGen loader/eval helpers. |
| `src/csmc07/data/recent.py` | M1-009 recent-test helpers and contamination gate. |
| `src/csmc07/data/mapping.py` | M1-007 label mapping helpers. |
| `m1/scripts/make_data_cards.py` | M1-011 deterministic data-card generator (`--check` verification). |
| `m1/scripts/validate_protocol.py` | M1-010 protocol validator. |
| `m1/scripts/audit_m1_009.py` | M1-009 final audit script (six checks; live-source mode). |

Supporting M1 scripts/evidence also exist under `m1/scripts/` and
`results/M1-001/` … `results/M1-011/` (for example
`results/M1-001/inventory.csv`, `results/M1-001/rerun_summary.json`,
`results/M1-001/rerun/`, `results/M1-003/arxiv_abs_check.json`,
`results/M1-004/fulltext_checks.json`, `results/M1-005/extra_licence_check.csv`,
`results/M1-007/fetch_limitgen_console.txt`,
`results/M1-009/model_cutoffs.json`, `results/M1-009/screening_log.json`,
`results/M1-009/licence_checks.json`, `results/M1-009/pdf_checks.json`,
`results/M1-009/final_audit_console.txt`, `results/M1-009/test_log.txt`,
`results/M1-010/validation_console.txt`, `results/M1-010/test_log.txt`,
`results/M1-011/cards_summary.json`, `results/M1-011/check_console.txt`,
`results/M1-011/generate_console.txt`, `results/M1-011/test_log.txt`).

### 7.4 Results and tests explicitly referenced by the closure verifier

| Path | Role |
|---|---|
| `results/M1-001/claims_check.json` | M1-001 claim check (28 claims: 10 Y / 1 N / 17 NA). |
| `results/M1-001/external_checks.json` | M1-001 live HF metadata check (Multi-XScience counts/licence). |
| `results/M1-002/registry_check.json` | M1-002 registry check evidence (6 datasets, 8 papers, fail-closed permits). |
| `results/M1-003/summary.json` | M1-003 licence check summary (OK 19 / RESTRICTED 11 / UNKNOWN 0). |
| `results/M1-004/summary.json` | M1-004 full-text summary (30 rows, Y 6 / N 24, pending human approval). |
| `results/M1-005/manifest_summary.json` | M1-005 manifest summary (26 rows, parser 16, gap 13/13, synthesis 21). |
| `results/M1-006/decisions_check.json` | M1-006 decision consistency check (0 errors). |
| `results/M1-007/external_eval_summary.json` | M1-007 LimitGen eval summary (7,046 items, labels, hashes). |
| `results/M1-007/bagels_split_summary.json` | M1-007 BAGELS summary (ID-only 13,986 rows, fail-closed gate). |
| `results/M1-009/summary.json` | M1-009 recent-test summary (50 accepted, cutoff, overlap stats, caveats). |
| `results/M1-009/validation_report.json` | M1-009 independent validator report (45 checks). |
| `results/M1-009/final_audit.json` | M1-009 final audit (6 checks, live-source verification). |
| `results/M1-009/contamination_check.json` | M1-009 contamination evidence (37 reference PDFs, overlap results, caveat). |
| `results/M1-010/protocol_validation.json` | M1-010 protocol validation (13 checks, summary, blockers). |
| `results/M1-011/cards_summary.json` | M1-011 generated cards summary (hashes, facts, 27 source invariants). |
| `results/M1-011/check_console.txt` | M1-011 `--check` console log. |
| `results/M1-011/generate_console.txt` | M1-011 generation console log. |
| `tests/unit/test_licences.py` | M1-002 tests. |
| `tests/unit/test_manifest.py` | M1-005 tests. |
| `tests/unit/test_data_limitgen.py` | M1-007 LimitGen tests. |
| `tests/unit/test_data_bagels.py` | M1-007 BAGELS tests. |
| `tests/unit/test_data_recent.py` | M1-009 recent-test tests. |
| `tests/unit/test_targets.py` | M1-010 targets tests. |
| `tests/unit/test_data_cards.py` | M1-011 data-card tests. |

### 7.5 Plan and reference documents used for closure interpretation

| Path | Role |
|---|---|
| `project-plan/docs/OFFICIAL_REQUIREMENTS.md` | Official M1 requirements 1.1–1.5 + Deliverable: protocol + data cards (read-only source; §2 wording used for M1-R1…M1-R6 mapping). |
| `project-plan/docs/MODULE_COMPLETION_CRITERIA.md` | M1 completion criteria and status levels. |
| `project-plan/tasks/M1_EXECUTION_TASKS.md` | M1 task specifications including M1-008 acceptance and addendum mapping. |
| `docs/PLAN_DELTAS.md` | INT-000 plan-vs-reality deltas (Q-03/PR #1 D-01, S2 HTTP 429 D-04, environment facts). |

End of M1-008 closure report. No approval or validation is claimed.
