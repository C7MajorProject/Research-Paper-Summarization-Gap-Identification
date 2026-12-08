# LimitGen Benchmark

While LLMs show promise in various scientific tasks, their potential to assist with peer review, particularly in identifying paper limitations, remains understudied. **LimitGen**, the first comprehensive benchmark for evaluating LLMs' capability to support early-stage feedback and complement human peer review. Our benchmark consists of two subsets: **LimitGen-Syn**, a synthetic dataset carefully created through controlled perturbations of papers, and **LimitGen-Human**, a collection of real human-written limitations.

## LimitGen-Syn

The **LimitGen-Syn** subset includes 11 human-designed limitation subtypes that simulate common issues found in real-world papers.
1. **Low Data Quality (data)**  
   The data collection method is unreliable, potentially introducing bias and lacking adequate preprocessing.
2. **Inappropriate Method (inappropriate)**  
   Some methods in the paper are unsuitable for addressing this research question and may lead to errors or oversimplifications.
3. **Insufficient Baselines (baseline)**  
   Fail to evaluate the proposed approach against a broad range of well-established methods.
4. **Limited Datasets (dataset)**  
   Rely on limited datasets, which may hinder the generalizability and robustness of the proposed approach.
5. **Inappropriate Datasets (replace)**  
   Use of inappropriate datasets, which may not accurately reflect the target task or real-world scenarios.
6. **Lack of Ablation Studies (ablation)**  
   Fail to perform an ablation study, leaving the contribution of a certain component to the model’s performance unclear.
7. **Limited Analysis (analysis)**  
   Rely on insufficient evaluation metrics, which may provide an incomplete assessment of the model’s overall performance.
8. **Insufficient Metrics (metric)**  
   Offer insufficient insights into the model’s behavior and failure cases.
9. **Limited Scope (review)**  
   The review may focus on a very specific subset of literature or methods, leaving out important studies or novel perspectives.
10. **Irrelevant Citations (citation)**  
   Include irrelevant references or outdated methods, which distract from the main points and undermine the strength of conclusions.
11. **Inaccurate Description (description)**  
   Provide an inaccurate description of existing methods, which can hinder readers’ understanding of the context and relevance of the proposed approach.

In the `syn/annotated` folder, each file contains a paper's title, abstract, and full body text extracted from the parsed PDF.  
The `syn/sections` folder contains the ground-truth limitation corresponding to each paper.

## LimitGen-Human

The **LimitGen-Human** subset contains 1,000 papers from ICLR 2025 submissions, along with human-written limitation comments derived from their official reviews.

In the `human/paper` directory, each file includes the full text of a paper extracted from its parsed PDF.  
The file `human/classified_limitations.json` stores the corresponding limitations for each paper, organized by predefined categories including `methodology`, `experimental design`, `result analysis`, and `literature review`.

Each entry includes the paper’s ID, title, abstract, and a dictionary of categorized limitation comments. For example:
```json
"rpR9fDZw3D": {
  "title": "Don’t Throw Away Data: Better Sequence Knowledge Distillation",
  "abstract": "...",
  "limitations": {
    "methodology": ["..."],
    "experimental design": ["..."],
    "result analysis": ["..."],
    "literature review": ["..."]
  }
}

