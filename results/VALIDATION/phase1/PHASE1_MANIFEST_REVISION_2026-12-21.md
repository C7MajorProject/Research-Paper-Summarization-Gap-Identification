# Phase 1 — Revised Commit Manifest (2026-12-21)

**Mode:** preparation only. Nothing staged, committed or pushed. `.gitignore` not modified.
**Branch:** `agent/m0-m3` · **HEAD:** `c3ee96a3be2d5ca87b03cfbc5f362b7431143e65`
**Machine-readable manifest:** `PHASE1_COMMIT_MANIFEST_REVISED_2026-12-21.json`
**Supersedes:** the earlier 8-commit proposal in `PHASE1_COMMIT_MANIFEST_2026-12-21.json`.

## 1. What changed from the 8-commit proposal

| Issue in v1 | Revision |
|---|---|
| Commit 8 mixed 137 files (reports, scripts, phase1–4 evidence) | Split into 5 commits: validation reports (#31), scripts (#32), phase1 (#33), phase2 (#34), phase3/4 (#35) |
| Commit 5 mixed source, tests, scripts, docs and evidence | Split into 5 commits (#14–#18): source, tests, scripts, report, evidence |
| Commit 6 mixed 56 files across chunking/storage/pipeline/API/e2e | Split into 9 commits (#19–#29) by component and category |
| Commit 4 mixed parser source, tests, GROBID infra and evidence | Split into 5 commits (#9–#13) |
| Commit 1 mixed M1 tests, reports and evidence | Split into 3 commits (#1–#3) |
| `.gitignore` update was implicit | Prepared as a separate diff and separate commit #36 |
| Full extracted paper text (GROBID parsed JSON, 9 MB) was in commit 8 | **Held from public commit** pending owner licensing decision (30 files) |

Source, tests, docs/reports, scripts and generated evidence are now separate commits.
Every commit lists explicit paths (no directory wildcards in the actual `git add` step; the
JSON manifest expands every path).

## 2. Revised manifest — 36 commits, 232 paths included

Counts below are from the machine-readable manifest; `paths` lists are exact.

| # | Category | Files | Commit message |
|---|---|---|---|
| 1 | tests | 1 | `test(m1): update data-card tests for regenerated limitgen card` |
| 2 | docs/report | 2 | `docs(m1): regenerate limitgen data card and closure report` |
| 3 | evidence | 4 | `chore(m1): record M1-008 and M1-011 closure evidence` |
| 4 | source | 1 | `fix(ingestion): serialize concurrent store_pdf writes on Windows` |
| 5 | tests | 1 | `test(ingestion): add concurrent store_pdf regression test` |
| 6 | evidence | 1 | `chore(ingestion): record concurrency fix test log` |
| 7 | source/config | 3 | `feat(config): add retrieval/storage settings and S2 cache configuration` |
| 8 | source/contract | 2 | `feat(contract): add additive PaperLinks.errors field and schema doc` |
| 9 | source | 4 | `fix(parsing): generic PyMuPDF/GROBID/TEI remediation` |
| 10 | tests | 4 | `test(parsing): add parser remediation regression tests` |
| 11 | infra/docs | 2 | `chore(grobid): pin compose digest and document setup` |
| 12 | scripts | 1 | `chore(grobid): add version evidence collection script` |
| 13 | evidence | 2 | `chore(grobid): record GROBID version evidence` |
| 14 | source | 10 | `feat(retrieval): add Semantic Scholar client, dedup, PDF fetch and links` |
| 15 | tests | 8 | `test(retrieval): add retrieval unit tests and S2 fixture` |
| 16 | scripts | 4 | `chore(retrieval): add retrieval evaluation scripts` |
| 17 | docs/report | 1 | `docs(retrieval): add M2 retrieval report` |
| 18 | evidence | 13 | `chore(retrieval): record M2-040..M2-046 retrieval evidence` |
| 19 | source | 1 | `feat(parsing): add Papermage VILA heuristic adapter` |
| 20 | tests | 1 | `test(parsing): add Papermage adapter unit tests` |
| 21 | source | 6 | `feat(pipeline): add chunking, embeddings and SQLite storage` |
| 22 | tests | 3 | `test(pipeline): add chunking, embeddings and storage tests` |
| 23 | scripts | 1 | `chore(storage): add DB init script` |
| 24 | evidence | 8 | `chore(pipeline): record M2-047 and M2-050 evidence` |
| 25 | source | 8 | `feat(pipeline): add batch pipeline and HTTP API` |
| 26 | tests | 3 | `test(pipeline): add pipeline, API and M2 e2e tests` |
| 27 | scripts/docs | 3 | `chore(api): add demo/export scripts and OpenAPI artifact` |
| 28 | docs/report | 1 | `docs(m2): add M2 completion report` |
| 29 | evidence | 21 | `chore(pipeline): record M2-062, M2-063 and M2-070 evidence` |
| 30 | docs/status | 2 | `docs(status): update STATUS and CHANGELOG for M2 remediation` |
| 31 | docs/report | 11 | `docs(validation): add independent validation reports` |
| 32 | scripts | 16 | `chore(validation): add validation reproduction scripts` |
| 33 | evidence | 16* | `chore(validation): add phase1 readiness and audit evidence` |
| 34 | evidence | 61 | `chore(validation): add phase2 parser/GROBID/router/papermage evidence` |
| 35 | evidence | 6 | `chore(validation): add phase3 M3 readiness and phase4 review pack` |
| 36 | repo config | 1 (pending edit) | `chore(repo): ignore backup, diagnostics and local database artifacts` |

\* Phase 1 commit also includes the new audit artifacts (`PHASE1_INVENTORY_2026-12-21.md`,
`PHASE1_MANIFEST_REVISION_2026-12-21.md`, `PHASE1_COMMIT_MANIFEST_REVISED_2026-12-21.json`,
`gitignore_proposal_2026-12-21.diff`, env, logs, S2 probes).

## 3. Paths excluded from commits

### 3.1 Retain locally — backup/diagnostics (48)

| Paths | Count | Reason |
|---|---|---|
| `results/VALIDATION/phase2/baseline_backup_2026-12-21/**` | 36 | Duplicate baseline backup |
| `results/VALIDATION/phase2/diag_*.txt` | 11 | Scratch diagnostics |
| `results/VALIDATION/scripts/diag_metrics.py` | 1 | Self-described ad-hoc diagnostic |

### 3.2 Held from public commit — licensing review (30)

| Paths | Count | Reason |
|---|---|---|
| `results/VALIDATION/phase2/grobid_outputs/parsed/*.json` | 30 (~9 MB) | Contains `full_text` of 30 papers (GROBID extraction) |

These files are preserved on disk. They are **not** deleted or ignored yet. Owner decides whether they
may be published in the PUBLIC repository; if approved, add them back to commit 34.

## 4. Public repository distribution / licensing review

The remote `C7MajorProject/Research-Paper-Summarization-Gap-Identification` is **PUBLIC**.

| Concern | Paths (paths only) | Status | Recommendation |
|---|---|---|---|
| Pre-existing tracked PDFs of papers | `C7-Abstract.pdf`, `Pavan/Attention Is All You Need (Transformers).pdf`, `Pavan/BART Denoising Sequence-to-Sequence Pre-training.pdf`, `Pavan/PEGASUS Pre-training_with_Extracted_Gap-sentences_for_Abstractive_Summarization.pdf`, `Pavan/SciBERT_A_Pretrained_Language_Model_for_Scientific_Text.pdf` | Already tracked at HEAD; unchanged | Owner/guide review; do not add further PDFs (`.gitignore` already ignores `*.pdf` for new files) |
| Personal-looking file with potential member data | `Pavan/Connections with members.txt` | Already tracked at HEAD; unchanged | Owner review for removal/redaction in a separate approved change (not in this manifest) |
| Unrelated legacy code/tracked files | `Pavan/*.py`, `Pavan/README.md`, `Gnana Prasuna/` | Already tracked at HEAD; unchanged | No change proposed here |
| Extracted full text in evidence | `results/VALIDATION/phase2/grobid_outputs/parsed/*.json` (30) | Untracked; **held** | Keep out of public commit until owner confirms paper-licence coverage (the 30 corpus papers are arXiv OK-licensed per M1-003/M1-005, but redistribution of full extracted text still needs owner decision) |
| Extraction outputs with metadata only | `results/VALIDATION/phase2/realpdf_{pymupdf,grobid}.json` | Untracked; included in commit 34 | No full paper text; metrics/per-paper metadata only |
| Semantic Scholar metadata/abstracts | `results/M2-046/paper_links.json` (1.15 MB) | Untracked; included in commit 18 | Contains titles/abstracts from S2; confirm S2 terms allow redistribution, otherwise hold like above |
| No repo-level LICENSE / NOTICE | root | absent | Owner should decide on repository licence before wider distribution (distribution review, not part of this manifest) |

## 5. `.gitignore` change (prepared separately, not applied)

Diff artifact: `gitignore_proposal_2026-12-21.diff` (commit #36 when approved).

```
+results/**/baseline_backup_*/
+results/VALIDATION/phase2/diag_*.txt
+results/VALIDATION/phase2/diag_*.json
+results/VALIDATION/scripts/diag_metrics.py
+# full extracted paper text: hold from public repo pending licensing decision
+results/VALIDATION/phase2/grobid_outputs/
+*.db
+*.sqlite
+*.sqlite3
```

Adding ignore patterns does not delete any file.

## 6. Verification

- `git status --porcelain=v1 -uall` = 310 entries (26 modified + 284 untracked, including 3 new revision artifacts), 0 staged.
- Revision classification: 232 included + 48 backup/diagnostics + 30 held public-licensing = **310**, **0 unassigned**.
- `.gitignore` unchanged (marker check false); nothing staged (`git diff --cached --stat` empty).
- No existing file edited during this step.
