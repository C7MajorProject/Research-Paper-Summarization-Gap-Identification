| Script (relative to `Gnana Prasuna/`) | Category | Purpose / reason | Exit | Duration (s) | File changes vs original |
|---|---|---|---:|---:|---|
| `reference/scientific_papers.py` | NOT-RERUN | library copy of HF datasets scientific_papers loader (Apache-2.0 header); not an executable audit script | - | - | - |
| `src/analyze_limitgen_annotation_counts.py` | NOT-RERUN | requires huggingface_hub download of yale-nlp/LimitGen files (network/HF); data not stored locally | - | - | - |
| `src/audit_dataset_identifiers.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF; large remote dataset) | - | - | - |
| `src/audit_m1_3_dataset_licenses.py` | NOT-RERUN | requires Hugging Face Hub API access for BAGELS/LimitGen metadata (network/HF) | - | - | - |
| `src/batch_license_checker.py` | NOT-RERUN | fetches arXiv/PMC OAI-PMH records over network (network) | - | - | - |
| `src/check_arxiv_license.py` | NOT-RERUN | fetches arXiv OAI-PMH record over network and rewrites local XML (network) | - | - | - |
| `src/classify_pubmed_licenses.py` | RERUN-LOCAL | sets PubMed licence classification in batch_license_results.csv | 0 | 0.295 | CHANGED: reference/batch_license_results.csv (orig 11 lines, rerun 11 lines; first differe |
| `src/collect_m1_4_recent_papers.py` | NOT-RERUN | queries arXiv API over network and overwrites candidate JSON/CSV/XML (network) | - | - | - |
| `src/collect_m1_4_targeted_papers.py` | NOT-RERUN | queries arXiv API over network and overwrites candidate JSON/CSV/XML (network) | - | - | - |
| `src/compare_m1_4_collections.py` | RERUN-LOCAL | reads M1.4 candidate JSONs; writes overlap CSV | 0 | 0.352 | none |
| `src/create_bagels_report.py` | RERUN-LOCAL | renders BAGELS report from hard-coded text (no data inputs) | 0 | 0.290 | IDENTICAL after normalising dates: reference/BAGELS_INSPECTION_REPORT.md |
| `src/create_license_registry.py` | RERUN-LOCAL | writes 2-row licence_registry.csv (hard-coded examples) | 0 | 0.308 | none |
| `src/create_limitgen_report.py` | RERUN-LOCAL | renders LIMITGEN report from hard-coded text (no data inputs) | 0 | 0.297 | none |
| `src/create_m1_3_selection_matrix.py` | RERUN-LOCAL | renders M1.3 selection matrix from hard-coded text | 0 | 0.291 | IDENTICAL after normalising dates: reference/M1_3_DATASET_SELECTION_MATRIX.md |
| `src/create_m1_4_manual_review_shortlist.py` | RERUN-LOCAL | builds 30-row PENDING shortlist from targeted screening CSV | 0 | 0.310 | CHANGED: reference/m1_4_manual_review_shortlist.csv (orig 31 lines, rerun 31 lines; first  |
| `src/create_m1_4_screening_report.py` | RERUN-LOCAL | renders screening report from shortlist CSV | 0 | 0.285 | IDENTICAL after normalising dates: reference/M1_4_MANUAL_SCREENING_REPORT.md |
| `src/create_pubmed_compatibility_review.py` | RERUN-LOCAL | adds compatibility-review columns to batch CSV | 0 | 0.272 | CHANGED: reference/batch_license_results.csv (orig 11 lines, rerun 11 lines; first differe |
| `src/extract_license_sample_ids.py` | NOT-RERUN | requires reference/arxiv-dataset.zip and reference/pubmed-dataset.zip (archives not present in repo) | - | - | - |
| `src/generate_m1_1_report.py` | RERUN-LOCAL | renders M1.1 report from batch CSV + hard-coded text | 0 | 0.232 | IDENTICAL after normalising dates: reference/M1_1_DATASET_AND_LICENSING_REPORT.md |
| `src/generate_pubmed_license_report.py` | RERUN-LOCAL | renders PubMed licence report from batch CSV | 0 | 0.253 | IDENTICAL after normalising dates: reference/PUBMED_LICENSE_AUDIT_REPORT.md |
| `src/inspect_arxiv.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/inspect_arxivraw_license.py` | NOT-RERUN | fetches arXiv OAI-PMH records over network (network) | - | - | - |
| `src/inspect_arxivraw_xml.py` | RERUN-LOCAL | prints local arXiv OAI raw XML files | 0 | 0.263 | none |
| `src/inspect_bagels.py` | NOT-RERUN | requires Hugging Face Hub API access for BAGELS dataset (network/HF) | - | - | - |
| `src/inspect_bagels_records.py` | NOT-RERUN | requires huggingface_hub download of BAGELS files (network/HF) | - | - | - |
| `src/inspect_limitgen.py` | NOT-RERUN | requires Hugging Face Hub API access for yale-nlp/LimitGen (network/HF) | - | - | - |
| `src/inspect_limitgen_ground_truth.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/inspect_limitgen_records.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/inspect_limitgen_single_human_paper.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/inspect_multi_xscience.py` | NOT-RERUN | requires datasets streaming of allenai/multixscience_dense_max (network/HF) | - | - | - |
| `src/inspect_original_arxiv.py` | NOT-RERUN | requires reference/arxiv-dataset.zip (absent) or downloads ~ hundreds of MB from S3 (network/large) | - | - | - |
| `src/inspect_original_pubmed.py` | NOT-RERUN | requires reference/pubmed-dataset.zip (absent; ~880 MB) or S3 download (network/large) | - | - | - |
| `src/inspect_pubmed.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/inspect_pubmed_license_results.py` | RERUN-LOCAL | prints PubMed rows of batch_license_results.csv | 0 | 0.247 | none |
| `src/inspect_scitldr.py` | NOT-RERUN | requires datasets streaming of SciTLDR (network/HF) | - | - | - |
| `src/retry_arxiv_test.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/screen_m1_4_relevance.py` | RERUN-LOCAL | keyword screening of broad candidates JSON | 0 | 0.522 | none |
| `src/screen_m1_4_targeted_relevance.py` | RERUN-LOCAL | keyword screening of targeted candidates JSON | 0 | 0.458 | none |
| `src/update_legacy_arxiv_review.py` | RERUN-LOCAL | updates legacy arXiv rows in batch CSV | 0 | 0.397 | none |
| `src/update_pubmed_3770628_review.py` | RERUN-LOCAL | updates PMC3770628 row in batch CSV | 0 | 0.359 | none |
| `src/update_remaining_pubmed_evidence.py` | RERUN-LOCAL | updates remaining PubMed rows in batch CSV | 0 | 0.390 | none |
| `src/validate_bagels_limitations.py` | NOT-RERUN | requires huggingface_hub download of BAGELS files (network/HF) | - | - | - |
| `src/validate_m1_4_candidates.py` | RERUN-LOCAL | validates broad candidates JSON metadata | 0 | 0.443 | none |
| `src/verify_all_datasets.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `src/verify_complete_license_audit.py` | RERUN-LOCAL | summarises batch_license_results.csv | 0 | 0.397 | none |
| `src/verify_license_registry.py` | RERUN-LOCAL | prints licence_registry.csv rows | 0 | 0.406 | none |
| `src/verify_limitgen_human_paper_mapping.py` | NOT-RERUN | requires huggingface_hub download of LimitGen files (network/HF) | - | - | - |
| `src/verify_long_dataset.py` | NOT-RERUN | requires datasets streaming of armanc/scientific_papers (network/HF) | - | - | - |
| `test.py` | RERUN-LOCAL | prints greeting; no inputs | 0 | 0.364 | none |
