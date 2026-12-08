\# M1.3 DATASET LICENSING REVIEW



\## 1. BAGELS



Dataset:

IbrahimAlAzhar/limitation-generation-dataset-bagels



Hugging Face licence metadata: other



Separate licence file: Not found



Dataset card findings:

\- Contains ACL 2023 and 2024 research papers.

\- Contains NeurIPS 2021-2022 papers.

\- Contains PeerJ papers.

\- Contains author-mentioned limitations.

\- Contains OpenReview-derived reviewer signals.



Licensing concerns:

\- Source-paper licences may vary.

\- Reviewer comments may have separate usage conditions.

\- Dataset card does not provide a clear licence grant.

\- Permission for model training and redistribution is unconfirmed.



Additional count discrepancy:

\- README reports 3,013 ACL 2023 papers.

\- Inspected JSON folders contain 3,012 records.



Decision: PENDING LICENCE REVIEW.



\## 2. LIMITGEN



Dataset:

yale-nlp/LimitGen



Hugging Face licence metadata: Not specified



Separate licence file: Not found



Dataset builder:

Contains \_LICENSE = "MIT License".



Important:

This does not establish that the underlying research papers

and reviewer comments are MIT-licensed.



Dataset components:

\- LimitGen-Syn: synthetic limitation examples.

\- LimitGen-Human: 1,000 ICLR 2025 papers.

\- Human-written limitation comments from official reviews.



Licensing concerns:

\- Confirm rights for source-paper text.

\- Confirm rights for reviewer-derived comments.

\- Confirm whether synthetic examples can be used for training.

\- Confirm redistribution conditions.



Decision: PENDING LICENCE REVIEW.



\## 3. PROJECT USAGE DECISION



| Dataset component | Evaluation | Training | Redistribution |

|---|---|---|---|

| BAGELS paper text | Pending | Pending | Pending |

| BAGELS reviewer comments | Pending | Pending | Pending |

| LimitGen synthetic records | Pending confirmation | Pending confirmation | Pending confirmation |

| LimitGen human paper text | Pending | Pending | Pending |

| LimitGen reviewer comments | Pending | Pending | Pending |



\## 4. Required Actions



1\. Review source-paper licences individually or by verified source collection.

2\. Verify OpenReview and reviewer-comment reuse terms.

3\. Request written clarification from dataset authors where necessary.

4\. Keep unclear records out of the approved experimental subset.

5\. Maintain a record of permission evidence and verification dates.



\## 5. Conclusion



BAGELS and LimitGen are relevant candidate datasets for

limitation identification and analysis.



Neither dataset is currently approved for unrestricted

training or redistribution.



Final experimental use depends on source-specific licence

verification and any necessary permissions.

