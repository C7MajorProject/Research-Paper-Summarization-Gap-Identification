# M1.1 - DATASET AND LICENSING AUDIT REPORT

**Report date:** 2026-11-07

## 1. Project information

**Project:** Research Paper Summarization and Gap Identification Using Transformers

**Planned models:** T5, PEGASUS and BART

## 2. Dataset sources

### arXiv

- Hugging Face dataset: `armanc/scientific_papers`
- Configuration: `arxiv`
- Original source repository: `armancohan/long-summarization`
- Original archive: `reference/arxiv-dataset.zip`
- Archive integrity check: passed
- Original fields: article_id, article_text, abstract_text, labels, section_names, sections

### PubMed

- Hugging Face dataset: `armanc/scientific_papers`
- Configuration: `pubmed`
- Original archive: `reference/pubmed-dataset.zip`
- Original archive size: approximately 880 MB
- Original fields: article_id, article_text, abstract_text, labels, section_names, sections

## 3. Published dataset split counts

| Dataset | Train | Validation | Test | Total |
|---|---:|---:|---:|---:|
| arXiv | 203,037 | 6,436 | 6,440 | 215,913 |
| PubMed | 119,924 | 6,633 | 6,658 | 133,215 |
| **Total** | **322,961** | **13,069** | **13,098** | **349,128** |

Note: These are published split counts, not a count of individually licence-verified records.

## 4. Dataset verification

- Six Hugging Face splits sampled and schema-checked successfully.
- Three records sampled per split.
- Original article identifiers recovered from original archives.
- Original arXiv and PubMed archives inspected.
- No identifier field exposed in the converted Hugging Face records.

## 5. Pilot licence audit

- Total pilot records: 10
- arXiv records: 5
- PubMed records: 5

| Status | Records |
|---|---:|
| excluded_unclear | 3 |
| pending_review | 7 |

### Article-wise results

| Article ID | Dataset | Licence classification | Status |
|---|---|---|---|
| 1405.3379 | arXiv |  | excluded_unclear |
| 0901.1147 | arXiv |  | excluded_unclear |
| nlin0608019 | arXiv |  | pending_review |
| 0903.5449 | arXiv |  | excluded_unclear |
| hep-ph0605279 | arXiv |  | pending_review |
| PMC3872579 | PubMed | CC BY-NC-SA 3.0 | pending_review |
| PMC3770628 | PubMed | Dove non-commercial open-access terms (exact CC version not specified) | pending_review |
| PMC5330001 | PubMed | CC BY-NC-SA 3.0 | pending_review |
| PMC4386667 | PubMed | CC BY 3.0 | pending_review |
| PMC4307954 | PubMed | CC BY-NC-ND 3.0 | pending_review |

## 6. Licensing limitations

- The Hugging Face dataset card reports an unknown licence.
- The repository code licence does not automatically license the research-paper contents.
- arXiv articles may have different article-specific licences.
- PubMed Central articles have article-specific copyright and reuse conditions.
- Open access does not automatically mean unrestricted redistribution.
- Model training and text mining permissions require separate assessment.
- The pilot audit covers only ten articles, not the entire dataset.

## 7. Current experimental-subset decision

- Three arXiv records: excluded from the proposed subset pending clarification of reuse permissions.
- Two arXiv records: pending review.
- Five PubMed records: pending project-use compatibility review.
- No article has been finally approved for the experimental subset by this pilot audit.

## 8. Next activities

1. Complete article-specific licence and permission checks.
2. Decide which records can be used for the intended research activities.
3. Build a separate permission-verified experimental subset.
4. Inspect Multi-XScience, BAGELS and LimitGen.
5. Prepare the recent-paper test set and contamination-control procedure.
6. Establish numeric evaluation targets for T5, PEGASUS and BART.

## 9. Conclusion

The initial M1.1 dataset inspection and ten-record pilot licensing audit have been completed. Dataset structures, original identifiers, archive integrity and article-specific licence evidence have been investigated. Final experimental-subset selection remains subject to permission and compatibility review.