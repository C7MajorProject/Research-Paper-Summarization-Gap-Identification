# ALGORITHM_SELECTION.md

Each entry: **Problem → Selected → Pseudocode/config → Why → Verify**.

## 1. Parser routing and quality gate (M2-024)
```
def parse_with_fallback(pdf, paper_id):
    errs=[]
    try:
        p = grobid.parse(pdf)          # timeout 120s, 2 retries on 5xx
        if quality_ok(p): p.parser.status="ok"; return p
        errs.append("quality_gate_failed")
    except Exception as e: errs.append(str(e))
    p = pymupdf.parse(pdf); p.parser.status="fallback"; p.parser.fallback_from="grobid"; p.parser.errors=errs
    return p
quality_ok(p): bool(p.metadata.title) and len(p.sections)>=3 and len(p.full_text)>=3000
```
Why: handover failure principle (record failure, fall back). Thresholds configurable; tune on M2-011 set only.

## 2. PyMuPDF structured fallback (M2-021)
- `page.get_text("dict")` → blocks → lines → spans (font size, bold flags).
- Column handling: sort blocks by (column bucket by x0 vs page mid, then y0) when ≥2 wide clusters exist.
- Heading detection: span size ≥ 1.1×median body size OR bold + short (<12 words) + matches numbered/known heading regex; map via heading normaliser.
- Drop running headers/footers: lines repeated on >50% pages at same y-bucket.
- References cut: first heading normalised "references|bibliography" (any position in the last 40% of pages), not only "late in doc".
- Keep page numbers per paragraph. Reuse de-hyphenation/normalisation from legacy.

## 3. TEI conversion (M2-023)
XPath (namespace `http://www.tei-c.org/ns/1.0`): title `teiHeader//titleStmt/title`; authors `sourceDesc//analytic/author/persName`; abstract `profileDesc/abstract`; body `text/body/div` (`head`, `p`), `<ref type="bibr" target="#b12">` → citation_markers; refs `back//listBibl/biblStruct`. Page numbers from `coords` attribute (first number = page) when `teiCoordinates` requested.

## 4. Deduplication (M2-042)
```
key(r): doi → "doi:"+doi ; arxiv_id → "arxiv:"+id ; s2 → "s2:"+id ; else "t:"+norm_title(title)+"|"+year+"|"+surname(first_author)
union-find over records sharing ANY strong id (doi, arxiv, s2)
weak merge: same year±1 AND rapidfuzz.token_set_ratio(norm_title)>=95 AND (first-author surname equal OR authors missing)
merge policy: prefer non-null fields, longest abstract, record merged_from, keep earliest provider timestamp
```
norm_title: lowercase, NFKD, strip punctuation, collapse whitespace.

## 5. Discourse extraction (existing, retained; BL-010 changes)
Keep: spaCy sentences (8–60 words) → MiniLM embeddings → cosine vs anchors; threshold 0.28 (dev-tuned, BL-012) → top-k per kind. **Changes:** (a) keep provenance per sentence by sentence-splitting per paragraph; (b) heading prior: boost limitation/future-work candidates in sections `limitations|discussion|conclusion|future_work` (+0.05, tuned) — recommended, evaluated as ablation; (c) minimum similarity for gap category assignment `τ_gap` (tuned on dev; else flagged `below_threshold`); (d) dedup near-identical sentences (cosine>0.9); (e) reduce model reload by singleton.

## 6. Hierarchical summarisation (BL-001)
```
chunks = pack_paragraphs(section_text, max_tokens = model_max - 64, overlap_sentences=0)
partial = [model.generate(c, params_chunk) for c in chunks]
if total_tokens(partial) > model_max-64: recurse on joined partials (depth≤2)
final = model.generate(join(partial), params_final)
```
Per-section summaries stored. Truncation baseline = first `model_max` tokens of (intro+conclusion).

## 7. Cross-paper gap synthesis (BL-022)
```
S = all limitation/future-work/gap sentences from all papers (with Evidence)
E = embed(S); cluster = AgglomerativeClustering(metric="cosine", linkage="average", distance_threshold=d)   # d tuned on dev set
for each cluster: n_papers = |distinct paper_id|; label = medoid sentence; category = majority gap category
rank = (n_papers, mean_similarity); report clusters with n_papers≥2 as "recurring", singletons as "single-paper"
```
No generative text invented; labels are extractive. Optional template "Several papers (n) note … [evidence]".

## 8. Comparison matrix (BL-021)
Dimensions per paper: problem/objective (from abstract/introduction sentences), method (methodology statements + dataset/metric mentions via regex gazetteer), datasets, metrics, key results (sentences w/ numbers in results/abstract), limitations, future work. Cells hold extractive snippets with evidence links; missing = "not found". Dataset/metric gazetteer from M1 dataset list + user-editable YAML.

## 9. Evaluation algorithms
Bootstrap CI (1000 resamples, seed 42); Cohen's κ; PR-threshold sweep; paired bootstrap for model difference.
