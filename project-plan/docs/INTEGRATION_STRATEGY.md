# INTEGRATION_STRATEGY.md

## 1. Shared interfaces (frozen first)
Everything crosses module boundaries only via `schemas.py` models (DATA_AND_API_CONTRACTS.md). **M2-001 freezes v1 of schemas**; changes after that need a `CHANGELOG` entry and updates to dependent tasks.

Boundary protocols (in `src/csmc07/protocols.py`):
```python
class PdfParser(Protocol):  name: str
    def parse(self, pdf_path: str, paper_id: str) -> ParsedPaper: ...
class PaperSearchProvider(Protocol): name: str
    def search(self, query: str, limit: int = 20, **filters) -> list[PaperRecord]: ...
class Summarizer(Protocol): name: str
    def summarize(self, paper: ParsedPaper) -> Summary: ...
```
No module may import another module's internals; only protocols + schemas.

## 2. Dependency graph (mermaid-compatible)

```mermaid
graph TD
  M2-001 --> M2-002
  M2-001 --> M2-010
  M2-001 --> M2-020
  M2-010 --> M2-011
  M2-020 --> M2-021
  M2-020 --> M2-023
  M2-022 --> M2-023
  M2-021 --> M2-024
  M2-023 --> M2-024
  M2-024 --> M2-030
  M2-011 --> M2-030
  M2-001 --> M2-040 --> M2-041 --> M2-042 --> M2-044
  M2-042 --> M2-043
  M2-001 --> M2-050
  M2-002 --> M2-060
  M2-024 --> M2-060
  M2-060 --> M2-061
  M2-060 --> M2-062
  M2-050 --> M2-062
  M2-043 --> M2-062
  M2-062 --> M2-063 --> M2-070
  M2-030 --> M2-070
  M1-005 --> M2-011
  M1-006 --> BL-005
  M1-002 --> M2-043
  BL-000 --> BL-001
  BL-001 --> BL-002 & BL-003 & BL-004
  BL-005 --> BL-006
  BL-002 & BL-003 & BL-004 --> BL-006 --> BL-007 --> BL-008
  M2-060 --> BL-010 --> BL-012
  BL-011 --> BL-012
  M2-062 & BL-010 --> BL-020 --> BL-021 --> BL-022 --> BL-023
  M2-063 & BL-020 --> BL-030
  BL-022 --> BL-031
  BL-008 & BL-022 --> INT-010
  BL-030 --> INT-020
  INT-010 & INT-020 --> FIN-001
```

## 3. Parallel lanes (after M2-001/M2-002 done)
- **Lane A (Parsing):** M2-020 → 021, 022 → 023 → 024 → 030
- **Lane B (Retrieval):** M2-040 → 041 → 042 → 043/044
- **Lane C (Data/M1 closure):** M1-001…008 (independent of code lanes; feeds M2-011, BL-005)
- **Lane D (Summarisation experiments):** BL-005…008 (needs BL-000, M1-006)
- **Lane E (Annotation):** BL-011 (human work; start early)
- Join points: M2-060 (A+gap engine), M2-062 (A+B+storage), BL-020 (M2 + BL-010).

## 4. Integration checkpoints

| CP | After tasks | Check | Evidence |
|---|---|---|---|
| CP0 | M2-001, M2-002 | Repo installs; characterisation tests pass on legacy output | `results/M2-002/` |
| CP1 | M2-024, M2-030 | ≥10 PDFs parse through router; evaluation table exists | `results/M2-030/` |
| CP2 | M2-044 | Query returns dedup'd set; recorded fixtures | `results/M2-044/` |
| CP3 | M2-070 | upload/search → parse → gap engine → legacy JSON, per-paper errors visible | `results/M2-070/` |
| CP4 | BL-008, BL-012 | Model + engine experiments complete | `results/M3-*/` |
| CP5 | BL-023, BL-030 | Cross-paper output rendered in UI with evidence | screenshots + export |
| CP6 | FIN-001..005 | Full end-to-end on fresh machine via Docker | `results/FIN/` |

## 5. Preventing duplication/incompatibility
- One taxonomy file (`analysis/taxonomy.py`), imported by engine, evaluation script and synthesis.
- One heading normaliser, one text cleaner (`parsing/text_clean.py`).
- One embedding service (`analysis/embeddings.py`, lazy singleton, model name from config).
- One HTTP client wrapper with retry/cache for all external APIs.
- Contract tests (`tests/contracts/`) that validate real outputs of each stage against Pydantic models.
- The legacy `Pavan/*` scripts stay read-only; new code is the only code evolved.

## 6. Merge/branch policy
Branch per task `task/<ID>`; PR must include evidence path and ticked DoD. Latest team branch must be confirmed first (Q-03).


## 7. Official-scope override (2026-12-18)
The graph above was drafted before the official plan arrived; `BL-xxx` nodes are the old (now backlog) assumptions. **Authoritative dependencies for M0–M3:**
```
INT-000 → M2-001 → M2-002, M2-010, M2-020, M2-040, M2-050
M0-001 → M0-002, M0-004, M0-005 ; M0-001 → M3-104
M1-001 → 002 → 003 → 004 → 005 → 006 → 010 → 009 → 011 → 008
M1-005 → M2-011 ;  M1-006, M1-010 → M3-102 → M3-104 → {M3-105, M3-106, M3-107, M3-109}
M2-020 → M2-021 ; M2-022 → M2-023 ; {M2-021, M2-023} → M2-024 → M2-030 ; M2-024 → M2-031 → M2-030
M2-040 → 041 → 042 → {043, 044, 045} ; {M2-023, M2-045, M2-050} → M2-046 ; {M2-043, M2-050} → M2-062 → M2-063 → M2-070 ; {M2-030, M2-046} → M2-070
M3-101 → M3-111 → M3-103 ; M3-101 → M3-102
{M2-024, M3-105..107} → M3-108 ; {M1-009, M2-024, M3-105..110} → M3-112
M3-102 → M3-110 ; {M3-103..112} → M3-113 → M3-114 → M3-115
{M2-070, M3-115} → INT-010 → FIN-001
```
Checkpoints: CP0 (M2-001/002) · CP1 (M2-024/030/031 parser comparison) · CP2 (M2-044/045/046 retrieval + links) · CP3 (M2-070) · **G1** (M1-010 protocol frozen) · **CP4** (M3-104 protocol frozen → runs) · **CP5** (M3-113 comparison table) · CP6 (FIN).
Shared interface additions: `PaperLinks`/`LinkedPaper` (contracts §1b), `RunSummary` (M3-104).


## 8. Future-compat checkpoints (2026-12-18)
INT-040 after M1-011 · INT-041 after M2-046 · INT-042 after M2-047/062 · INT-043 continuous (import-lint in CI) · INT-044 after M3-113/114 · INT-045/046 at the end. Details in `tasks/INTEGRATION_TASKS.md`; requirements from `docs/FUTURE_MODULE_ALIGNMENT.md`.
