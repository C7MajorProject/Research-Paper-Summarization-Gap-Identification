

\# M1.2 - Multi-XScience Dataset Inspection Report



\## 1. Dataset Information



\- Dataset: Multi-XScience

\- Hugging Face ID: allenai/multixscience\_dense\_max

\- Task: Extreme multi-document scientific summarization

\- Language: English

\- Dataset type: Research article summarization



\## 2. Dataset Statistics



| Split | Records |

|---|---:|

| Train | 30,369 |

| Validation | 5,066 |

| Test | 5,093 |

| Total | 40,528 |



\## 3. Dataset Fields



1\. aid - Main research article identifier.

2\. mid - Microsoft Academic Graph identifier.

3\. abstract - Main research paper abstract.

4\. related\_work - Target related-work section.

5\. ref\_abstract - Metadata and abstracts of referenced papers.



\### Nested ref\_abstract fields



\- cite\_N: Citation labels.

\- mid: Referenced paper identifiers.

\- abstract: Referenced paper abstracts.



\## 4. Inspection Results



\- Train split: PASS

\- Validation split: PASS

\- Test split: PASS

\- All five fields identified.

\- Sample records successfully accessed.

\- Streaming mode used; full dataset was not downloaded.



\## 5. Project Applications



\- Multi-document scientific summarization.

\- Related-work generation.

\- Comparison of multiple research papers.

\- Transformer model evaluation using T5, PEGASUS and BART.



\## 6. Limitations



\- Dataset contains abstracts, not complete reference papers.

\- No explicit research-gap labels.

\- Related-work sections are reference targets, not verified gap annotations.

\- Citation markers require preprocessing.

\- The dense\_max version uses dense-retrieval results in its test inputs.



\## 7. Licence Status



Hugging Face dataset metadata reports the licence as unknown.

Final reuse permission is pending review.

Do not assume unrestricted redistribution or commercial use.



\## 8. Inspection Conclusion



Multi-XScience is suitable for investigating multi-document scientific summarization and related-work generation.



It can support the summarization component of the project, but additional methods are required for research-gap identification.



Status: INSPECTION COMPLETED

Licence decision: PENDING REVIEW



\## 9. References



Original paper:

https://aclanthology.org/2020.emnlp-main.648/



Original dataset repository:

https://github.com/yaolu/Multi-XScience



Hugging Face dataset:

https://huggingface.co/datasets/allenai/multixscience\_dense\_max



