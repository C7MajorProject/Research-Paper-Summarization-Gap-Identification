# ALTERNATIVES_AND_TRADEOFFS.md

| Area | Alternative | When it would be better | Why not chosen now | Cost to switch later |
|---|---|---|---|---|
| Parser | PaperMage | Layout-aware, richer visual structure; if guide requires comparison (Q-01) | Not established in repo; added setup; GROBID is the handover decision | Low (adapter `PdfParser`) |
| Parser | Nougat/Docling (neural OCR) | Scans, equations | GPU/heavy | Low |
| Parser | pdfminer.six/pypdf | Pure Python no deps | Less layout info than PyMuPDF | Low |
| Retrieval | OpenAlex | No key, generous limits, concepts, `referenced_works` | Handover picks S2 first | Low (adapter) |
| Retrieval | arXiv API | Full OA PDFs guaranteed | CS-only, thin metadata | Low |
| Retrieval | Crossref | DOIs, refs metadata | No abstracts/PDFs | Low |
| Ranking | BM25 + dense + RRF + cross-encoder | Large candidate pools, domain queries | Handover Decision 7; adds complexity | Medium |
| Embeddings | SPECTER2 / SciNCL | Citation-informed paper-level embeddings | Sentence-level task; test via ablation | Low |
| Gap classification | Zero-shot NLI (`bart-large-mnli`) | Better semantics of taxonomy labels | Slower; needs eval | Low |
| Gap classification | Fine-tuned classifier (SciBERT) | If ≥ 1–2k labelled sentences exist | Labelled data scarce | Medium |
| Gap generation | LLM-generated gaps | Fluent synthesis | Hallucination, non-reproducible, evidence break | — (explicit non-goal; could be OPT w/ citations) |
| Cross-paper | BERTopic | Topic labels | Extra dependency, instability on small n | Low |
| Summarisation | Long-input models (LED, PEGASUS-X) | Long papers without chunking | Not in required trio | Medium |
| Summarisation | LLM API | Quality | Cost/reproducibility; out of required scope | — |
| Summarisation | Fine-tuning on arXiv | Domain fit | Compute (A-05); OPT if Q-06 yes (use Colab, LoRA) | High |
| DB | PostgreSQL + pgvector | Multi-user, vector search | Overkill now | Medium |
| Queue | Celery+Redis | Long jobs, retries | Infrastructure | Medium |
| Vector index | FAISS | >100k vectors | Scale small | Low |
| UI | Streamlit | Fastest demo | Less custom; decide per Q-04 | Medium |
| UI | React/Next.js | Matches backend author's stack | More work | — |
| Metrics | LLM-as-judge | Cheap scale | Bias; needs API; human eval preferred | Low |
| Metrics | SummaC/QAFactEval | Factuality | Heavy | Low (OPT) |
