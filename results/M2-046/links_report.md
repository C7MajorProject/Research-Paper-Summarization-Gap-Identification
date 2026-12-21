# M2-046 Related-paper links report

Generated: 2026-12-21T03:18:27.079821+00:00

- Papers processed: 10
- Status OK: 9
- Status ERROR: 1
- S2 references retrieved: 427
- S2 citations retrieved: 16
- Parsed references cross-checked: 435
- Parsed references matched to S2: 333

| Corpus id | arXiv | Status | S2 refs | S2 cites | Parsed refs | Matched | Errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C07-2601.04377 | 2601.04377 | OK | 84 | 4 | 77 | 53 |  |
| C07-2601.07939 | 2601.07939 | ERROR | 0 | 0 | 42 | 0 | HTTP 429 from https://api.semanticscholar.org/graph/v1/paper/ARXIV:2601.07939/citations |
| C07-2602.08709 | 2602.08709 | OK | 23 | 0 | 21 | 15 |  |
| C07-2603.23849 | 2603.23849 | OK | 65 | 0 | 58 | 52 |  |
| C07-2604.01452 | 2604.01452 | OK | 43 | 1 | 75 | 36 |  |
| C07-2604.03583 | 2604.03583 | OK | 33 | 1 | 34 | 30 |  |
| C07-2604.22861 | 2604.22861 | OK | 91 | 9 | 83 | 67 |  |
| C07-2605.05546 | 2605.05546 | OK | 35 | 1 | 36 | 32 |  |
| C07-2606.05436 | 2606.05436 | OK | 27 | 0 | 25 | 23 |  |
| C07-2606.05494 | 2606.05494 | OK | 26 | 0 | 26 | 25 |  |

## Method and limitations

- Resolution was supplied from the M1 corpus manifest arXiv ids because the live `/paper/ARXIV:{id}` endpoint returned HTTP 429 during probing; the `/references` endpoint returned HTTP 200.
- References/citations were fetched live with `semantic_scholar_max_retries=0` to avoid long blocks while unauthenticated; HTTP 429 failures are recorded per paper.
- Parsed references come from the current PyMuPDF fallback parser output; matching uses DOI exact or title fuzzy >= 90 with year +/-1 (M2-046).
- Full `PaperLinks` objects are saved in `paper_links.json`.
