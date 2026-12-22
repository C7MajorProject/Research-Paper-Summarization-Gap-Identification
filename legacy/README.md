# legacy/ — preserved prototype snapshot

`legacy/gap_engine.py` is a **byte-for-byte copy** of `Pavan/gap_engine.py` at source commit
`139309808346f52d661237a646c4593afa79d2c3` (main, 2026-12-18), created by task M2-002.
The header-comment requirement is met by this README instead of editing the file, so that
the SHA-256 of the copy equals the original (checked by INT-045 and the characterisation test).

- Source: `Pavan/gap_engine.py` (untouched; never edit `Pavan/` or `Gnana Prasuna/`).
- SHA-256: `acfb3fd9780f…` (full hash in `legacy/SHA256SUMS`).
- Behaviour: loads `spacy` `en_core_web_sm` + `SentenceTransformer("all-MiniLM-L6-v2")` at import
  (lines 15–16); banner at line 14 says "SciBERT/SBERT" but **no SciBERT is used**.
- This module is a candidate seed for M5/M6 only. Nothing under `src/csmc07/` may import it
  (except the optional bridge M2-060, which is not built in the M0–M3 critical path).

`legacy/gap_pipeline.py` and `legacy/evaluate_pipeline.py` are likewise verbatim copies
(kept for reference; not imported anywhere).
