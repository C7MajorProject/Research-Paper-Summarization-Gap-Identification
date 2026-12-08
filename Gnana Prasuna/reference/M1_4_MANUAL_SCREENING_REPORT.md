# M1.4 — Recent Research Paper Collection and Manual Screening Report

Report generated: 2026-11-08 19:22 UTC

## 1. Objective

M1.4 investigates recent research papers that may support the development and evaluation of the Research Paper Summarization and Gap Identification Using Transformers project. The collection focuses on scientific literature summarization, research-paper understanding, evidence retrieval, literature review generation, limitations, and research-gap identification.

## 2. Collection scope

- Source: arXiv metadata.
- Publication window: 2026-01-01 through 2026-10-31 UTC.
- Target category tags: cs.CL, cs.AI, cs.LG, cs.IR.
- Broad collection: newest-first metadata search, maximum 200 records.
- Targeted collection: 22 topic-specific search expressions, maximum 200 records.
- Collection stage: metadata and abstracts only; PDFs have not been downloaded.

## 3. Collection results

| Collection | Records |
|---|---:|
| Broad arXiv collection | 200 |
| Targeted arXiv collection | 200 |
| Unique targeted records | 200 |
| Overlap between broad and targeted collections | 0 |

The targeted collection contained 200 unique records. All were within the selected date window and had at least one target category tag. The primary category was not always one of the target categories.

The zero overlap refers only to the two collected arXiv metadata pools. It does not establish that the papers are absent from earlier datasets, the previous 28-paper project collection, or Transformer model pretraining.

## 4. Targeted relevance screening

A preliminary keyword-based screening was applied using six groups:

1. Summarization
2. Scientific literature
3. Limitations and research gaps
4. Retrieval and multi-document processing
5. Transformers and language models
6. Evaluation and benchmarking

| Preliminary relevance level | Records |
|---|---:|
| HIGH | 60 |
| MEDIUM | 123 |
| LOW | 17 |
| **Total** | **200** |

These relevance levels are keyword-screening results, not final paper acceptance decisions. Abstract-level manual review is required.

## 5. Manual abstract review

The first 30 HIGH-relevance candidates were selected for manual abstract review. Each abstract was assessed for its relevance to scientific paper summarization, scientific document understanding, evidence-grounded synthesis, limitations, and research-gap identification.

| Manual decision | Papers |
|---|---:|
| INCLUDE | 8 |
| MAYBE | 15 |
| EXCLUDE | 7 |
| **Total reviewed** | **30** |

### 5.1 Paper-level decisions

| No. | arXiv ID | Title | Decision | Reviewer notes |
|---:|---|---|---|---|
| 1 | 2609.05505 | SciLitBench: Benchmark and Design Principles for LLM-Powered Systematic Literature Reviews | INCLUDE | Relevant benchmark for scientific literature screening and structured extraction. Reports weaknesses in extracting evaluation evidence and limitations. |
| 2 | 2608.11973 | Sci-Surf: Navigating Scientific Literature Discovery through Human Feedback and Intelligent Summarization | MAYBE | Relevant to full-paper structured summarization, but research-gap extraction is not established in the abstract. |
| 3 | 2608.26150 | Leveraging Large Language Models for Systematic Literature Review of Disease Spread Models | MAYBE | Useful for evaluating LLM information extraction against human reviews, but it is a domain-specific study. |
| 4 | 2606.05494 | A Multi-Model Metric-based Selection Framework for Abstractive Text summarization | EXCLUDE | Focuses on CNN/DailyMail news summarization, not scientific research-paper summarization or gap identification. |
| 5 | 2606.05436 | Ten Headache Specialists versus Artificial Intelligence for Clinical Literature Summarization: A Critical Evaluation and Comparison | MAYBE | Useful for expert evaluation of summary correctness and completeness, but focuses on clinical literature. |
| 6 | 2606.03867 | A Training-Free Mixture-of-Agents Framework for Multi-Document Summarization using LLMs and Knowledge Graphs | MAYBE | Relevant multi-document summarization framework, but not specifically designed for scientific papers or research-gap extraction. |
| 7 | 2604.15385 | Prompt-Driven Code Summarization: A Systematic Literature Review | EXCLUDE | Focuses on source-code summarization, not scientific research-paper summarization or research-gap identification. |
| 8 | 2604.11307 | PaperScope: A Multi-Modal Multi-Document Benchmark for Agentic Deep Research Across Massive Scientific Papers | INCLUDE | Strongly relevant scientific multi-paper benchmark covering retrieval, evidence integration, summarization, and scientific reasoning. |
| 9 | 2603.23849 | VILLA: Versatile Information Retrieval From Scientific Literature Using Large LAnguage Models | MAYBE | Relevant scientific information extraction and evidence retrieval, but focused on virology rather than research-paper summarization. |
| 10 | 2602.08709 | FactSim: Fact-Checking for Opinion Summarization | EXCLUDE | Focuses on opinion summarization and fact-checking of product reviews, not scientific literature. |
| 11 | 2601.04377 | Disco-RAG: Discourse-Aware Retrieval-Augmented Generation | MAYBE | Relevant discourse-aware RAG and long-document summarization, but not specifically focused on scientific literature. |
| 12 | 2610.38267 | Cross Lingual Abstractive Summarization for Marathi | EXCLUDE | Focuses on Marathi cross-lingual summarization rather than scientific research-paper summarization or research-gap identification. |
| 13 | 2610.19003 | Evaluating Large Language Models for Multilingual Abstractive Summarization: A Comprehensive Study of English and Bengali | MAYBE | Useful multilingual summarization evaluation and factuality analysis, but uses general-language datasets rather than scientific papers. |
| 14 | 2610.09529 | A Comparative Study of Evaluation Metrics for Long-Document Financial Narrative Summarization with Transformers | MAYBE | Relevant long-document Transformer summarization and evaluation metrics, but focuses on financial reports rather than scientific literature. |
| 15 | 2609.19601 | FootprintRAG: Visual Analytics for Evidence Context Refinement in RAG-based Scientific Literature Exploration | INCLUDE | Directly relevant to scientific literature exploration, evidence retrieval, provenance-aware summaries, and evidence refinement. |
| 16 | 2609.17291 | Extracting ontology-compliant knowledge from scientific text describing irradiated materials using large language models | INCLUDE | Directly relevant to scientific document processing and ontology-based structured knowledge extraction, with a benchmark and human-validation workflow, but does not explicitly address research-gap identification. |
| 17 | 2609.22248 | Checkpoints Are Not Enough: Trust Calibration in CoSLR, a Human-AI System for Systematic Literature Reviews | INCLUDE | Highly relevant to AI-assisted systematic literature reviews, evidence-grounded synthesis, RAG, and human verification, with useful findings on the reliability of AI-generated research summaries. |
| 18 | 2609.03235 | SGD-KV: Summarization Guided KV Cache Compression | EXCLUDE | Focuses on KV cache compression and efficient long-context LLM inference rather than scientific research-paper summarization or research-gap identification. |
| 19 | 2608.26500 | Systematic Literature Review of Machine Learning Models and Applications for Text Recognition | MAYBE | Relevant systematic literature review that analyzes model strengths, limitations, unresolved challenges, and future directions, but focuses on OCR research rather than automated scientific paper summarization. |
| 20 | 2608.18988 | DeepWeaver: Bridging the Evidence Synthesis Gap in Open-Ended Question Answering | MAYBE | Relevant to multi-source evidence synthesis, citation grounding, and information integration, but focuses on open-ended question answering rather than scientific paper summarization or explicit research-gap identification. |
| 21 | 2608.14055 | HERMES: a multi-agent framework for structured knowledge extraction from ultra-long documents in geoscience | MAYBE | Relevant to scientific document processing, structured knowledge extraction, evidence tracing, and ultra-long document analysis, but does not directly address research-paper summarization or research-gap identification. |
| 22 | 2608.10047 | Physics-Informed Machine Learning in Prognostics and Health Management: A Systematic Literature Review | MAYBE | Useful systematic literature review that identifies model limitations, evidence weaknesses, unresolved challenges, and future research directions, but focuses on physics-informed machine learning in prognostics rather than automated scientific paper summarization. |
| 23 | 2608.07250 | Artificial Intelligence Can Match Domain Experts in Evidence Extraction and Critical Appraisal of Microbial Oncogenesis Research Publications | INCLUDE | Highly relevant to automated scientific evidence extraction, full-paper evaluation, critical appraisal, and systematic evidence synthesis, with useful findings on methodological appraisal and contradiction detection weaknesses. |
| 24 | 2607.28006 | MMLDSum-LLM: Multimodal Long-Document Summarization with Visual-Alignment and Keyword-Aware | MAYBE | Relevant to long-document summarization, benchmark construction, key-information coverage, and evaluation, but focuses on multimodal image-text documents rather than scientific research-paper summarization. |
| 25 | 2608.00036 | XL-DocBench: Benchmarking Evidence-Grounded Extra-Long Document Understanding | MAYBE | Relevant to evidence-grounded long-document understanding, multi-document comparison, evidence retrieval, and traceability, but focuses on general professional documents rather than scientific research-paper summarization or explicit research-gap identification. |
| 26 | 2608.14626 | LLM Safety Alignment in Low-Resource Languages: A Systematic Literature Review | EXCLUDE | Focuses on multilingual LLM safety alignment and low-resource language challenges rather than scientific research-paper summarization or automated research-gap identification. |
| 27 | 2607.15829 | Cost-efficient generative AI summarization for scalable automated essay scoring in educational assessment | EXCLUDE | Focuses on generative AI summarization for educational essay scoring rather than scientific research-paper summarization or research-gap identification. |
| 28 | 2607.13123 | AI in Cyberpsychology: A systematic literature review of Cybersecurity enhancement by using AI for analyzing psychology of Victims, Attackers, and Defenders | MAYBE | Relevant to systematic literature review methodology, research-gap identification, and analysis of emerging AI methods, but focuses on cybersecurity and cyberpsychology rather than automated scientific paper summarization. |
| 29 | 2607.24799 | Multimodal Hybrid Retrieval-Augmented Generation for Scientific Document Understanding using Open-Source SLMs | INCLUDE | Directly relevant to scientific document understanding, multimodal information extraction, evidence retrieval, and RAG-based generation, although explicit research-gap identification is not addressed. |
| 30 | 2608.26145 | LLMs for Academic Workflows: An Evaluation of Literature Reviews Generated with Short and Long Context Windows of LLMs | INCLUDE | Highly relevant to evaluating LLM-generated academic literature reviews, including context-window effects, synthesis quality, information omission, repetition, and the need for human oversight. |

## 6. Licence and final-selection status

| Status field | Status | Papers |
|---|---|---:|
| Licence verification | PENDING | 30 |
| Final selection | NOT_APPROVED | 30 |

No paper in the 30-paper shortlist has yet received final approval. All licence statuses remain PENDING, and all final selection statuses remain NOT_APPROVED. Abstract relevance does not establish permission to download, process, train on, or redistribute the full text.

## 7. Current limitations

- The manual decisions are based on abstracts, not full-text inspection.
- The INCLUDE, MAYBE, and EXCLUDE labels are preliminary screening decisions.
- No full-text PDF download or full-text quality assessment has been completed.
- Article-specific licence and reuse permissions have not been verified.
- The shortlist is limited to the first 30 HIGH-relevance candidates; the remaining HIGH candidates have not yet received manual review.
- The two arXiv collection pools having zero overlap does not prove independence from existing datasets or model pretraining.
- Recent publication dates reduce some benchmark-overlap risks but do not prove that a pretrained model has never encountered a paper.

## 8. Next steps

1. Review the remaining HIGH-relevance candidates if additional papers are needed.
2. Inspect the full text of suitable INCLUDE and MAYBE papers.
3. Verify each paper's official article-specific licence and permitted reuse.
4. Record separate permissions for downloading, text extraction, preprocessing, model training, and redistribution where applicable.
5. Compare selected paper IDs and available identifiers against the previous 28-paper collection and all training/validation datasets.
6. Document the training-data and cutoff uncertainty of each pretrained model.
7. Approve only papers that pass relevance, full-text quality, and licence checks.

## 9. Conclusion

M1.4 has completed the broad and targeted metadata collection, preliminary keyword relevance screening, and manual abstract review of 30 candidates. The reviewed shortlist contains 8 INCLUDE, 15 MAYBE, and 7 EXCLUDE decisions. This is a screening milestone, not a finalized or contamination-free test set. Full-text inspection, licence verification, and dataset/model contamination checks remain necessary before final selection.
