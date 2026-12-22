# Math notes for Review II (M0-003)

All numeric examples below are produced by `m0/scripts/check_math.py` and saved verbatim in `results/M0-003/check_math.txt`. They are deliberately small sanity checks, not experimental results.

## 1. Sequence-to-sequence cross-entropy (teacher forcing, optional label smoothing)

**Formula.**

For an input sequence \(x\), target summary \(y=(y_1,\dots,y_T)\), decoder logits \(z_t\in\mathbb{R}^{K}\) at step \(t\), and \(p_\theta(y_t=c\mid y_{<t},x)=\operatorname{softmax}(z_t)_c\):

\[
\mathcal{L}_{\mathrm{CE}}(\theta) = -\sum_{t=1}^{T} \log p_\theta(y_t \mid y_{<t}, x)
\]

With label smoothing \(\varepsilon\in[0,1)\) over \(K\) classes, the target distribution is
\(q_t(c)=(1-\varepsilon)\mathbf{1}[c=y_t]+\varepsilon/K\), and
\[
\mathcal{L}_{\mathrm{LS}}(\theta) = -\sum_{t=1}^{T}\sum_{c=1}^{K} q_t(c)\log p_\theta(y_t=c\mid y_{<t},x).
\]
In teacher forcing, the decoder input at step \(t\) is the ground-truth prefix \(y_{<t}\) (not its own previous prediction); at inference the model feeds back its own predictions.

**Symbol table.**
| Symbol | Meaning |
|---|---|
| \(\theta\) | model parameters (encoder+decoder) |
| \(x\) | source document/tokens |
| \(y_t\) | ground-truth target token at step \(t\) |
| \(y_{<t}\) | ground-truth target prefix before step \(t\) |
| \(K\) | vocabulary size (number of classes) |
| \(z_t\) | decoder logits at step \(t\) |
| \(p_\theta\) | model probability after softmax |
| \(\varepsilon\) | label-smoothing weight; \(\varepsilon=0\) recovers CE |

**Small numeric example (check_math.py §1).** One step, \(K=2\), logits \([1.0,-0.5]\) → softmax \([0.817574, 0.182426]\). Target class 0: CE \(=-\ln(0.817574)=0.201413\). With \(\varepsilon=0.1\), \(q=(0.95,0.05)\): CE \(=-(0.95\ln 0.817574 + 0.05\ln 0.182426)=0.276413\). Training objectives in M3 use this loss (with the model's standard cross-entropy, teacher forcing and optional label smoothing; deviations recorded in the protocol).

## 2. Attention cost: dense vs local + global / sparse

**Formula (dense scaled dot-product self-attention).** With sequence length \(n\), per-head dimension \(d\), \(h\) heads (and ignoring constants/layers):
\[
\mathrm{scores}=QK^\top\in\mathbb{R}^{n\times n},\qquad
\mathrm{Attention}(Q,K,V)=\operatorname{softmax}\!\left(\frac{QK^\top}{\sqrt{d}}\right)V .
\]
Time and score-memory scale as \(O(n^2 d)\) per head (score matrix \(O(n^2)\)), hence \(O(n^2)\) in sequence length.

**Local-window + global approximation (Longformer/LED).** Each token attends to at most \(w\) neighbours in a sliding window; \(g\) selected global tokens attend to/are attended by all tokens:
\[
\text{local scores}=O(n\cdot w),\qquad \text{global contribution}=O(n\cdot g),\qquad
\text{time}=O\bigl(n(w+g)d\bigr).
\]
With fixed \(w,g\), this is linear in \(n\): \(O(n d)\). LED uses a local window in the encoder plus global attention on selected tokens (e.g., first token), with full attention in the decoder (paper §7, p. 9).

**LongT5 TGlobal.** TGlobal combines a local attention window with transient global tokens (which attend locally and share information globally) inside the T5 architecture, avoiding full \(O(n^2)\) self-attention and ETC-style side inputs (LongT5 paper §1, §3). The local component is \(O(n\cdot w)\) scores; with a constant number of transient global tokens the attention cost remains linear in \(n\) up to constants. Exact implementation constants are in the LongT5 code/paper; the numeric check below counts only the local/dense score entries so it is an order-of-magnitude illustration.

**Symbol table.**
| Symbol | Meaning |
|---|---|
| \(n\) | sequence length (tokens) |
| \(d\) | per-head dimension (often \(d_k\)) |
| \(w\) | local sliding-window size (tokens) |
| \(g\) | number of global tokens |
| \(Q,K,V\) | query, key, value matrices |
| \(O(\cdot)\) | asymptotic time/memory order (constants ignored) |

**Worked numeric example (check_math.py §2; \(w=512, g=1\)).**
| \(n\) | dense \(n^2\) scores | local \(n\cdot w\) | local+global \(n w+n g\) | ratio dense/local | float32 dense scores | float32 local scores |
|---:|---:|---:|---:|---:|---:|---:|
| 1,024 | 1,048,576 | 524,288 | 525,312 | 2.0× | 4.19 MB | 2.10 MB |
| 16,384 | 268,435,456 | 8,388,608 | 8,404,992 | 32.0× | 1,073.74 MB | 33.55 MB |

(The byte figures count one float32 score per score entry only; real training also stores Q/K/V and activations. The ratios show why full attention at 16K is impractical on a 16 GB laptop while sparse/local attention is the motivation for LED/LongT5.)

## 3. ROUGE-N and ROUGE-L

**ROUGE-N.** For candidate summary \(c\) and reference \(r\), let \(G_n(c)\) be the multiset of \(n\)-grams of \(c\) (size \(N_c\)), \(G_n(r)\) the reference multiset (size \(N_r\)), and match count
\[
M_n=\sum_{g}\min\bigl(\operatorname{count}_{c}(g),\operatorname{count}_{r}(g)\bigr).
\]
Then
\[
P_n=\frac{M_n}{N_c},\qquad R_n=\frac{M_n}{N_r},\qquad
F1_n=\frac{2P_nR_n}{P_n+R_n}\quad(\text{0 if }P_n+R_n=0).
\]
ROUGE-N is usually the F1 over \(n\)-grams (\(n=1,2\) in M3); reporting precision/recall separately is optional.

**ROUGE-L.** Let \(\mathrm{LCS}(c,r)\) be the length of a longest common subsequence of token sequences \(c,r\). With \(|c|,|r|\) token counts:
\[
P_L=\frac{\mathrm{LCS}(c,r)}{|c|},\qquad R_L=\frac{\mathrm{LCS}(c,r)}{|r|},\qquad
F1_L=\frac{2P_LR_L}{P_L+R_L}.
\]
ROUGE-L is not normalized by summary length beyond precision/recall and rewards sentence-level structure without requiring consecutive tokens.

**Symbol table.**
| Symbol | Meaning |
|---|---|
| \(c,r\) | candidate and reference token sequences |
| \(n\) | n-gram length (1 = unigram, 2 = bigram) |
| \(G_n(\cdot)\) | multiset of n-grams |
| \(M_n\) | clipped n-gram overlap count |
| \(P_n,R_n,F1_n\) | precision, recall, F1 |
| \(\mathrm{LCS}\) | longest common subsequence length |

**Toy example (check_math.py §3).** Candidate `the cat sat`; reference `the cat sat on the mat`.
- ROUGE-1: P=1.0000, R=0.5000, F1=0.6667.
- ROUGE-2: P=1.0000, R=0.4000, F1=0.5714.
- ROUGE-L (LCS length 3): P=1.0000, R=0.5000, F1=0.6667.

## 4. BERTScore (token cosine matching)

**Formula.** Embed candidate tokens \(c_1,\dots,c_m\) and reference tokens \(r_1,\dots,r_n\) with a contextual encoder (typically BERT/RoBERTa); let
\(\hat{e}(x)=\frac{e(x)}{\lVert e(x)\rVert_2}\) be L2-normalized embeddings and
\(s_{ij}=\cos(e(c_i),e(r_j))=\langle \hat{e}(c_i),\hat{e}(r_j)\rangle\).
Greedy token matching gives
\[
P_{\mathrm{BERT}}=\frac{1}{m}\sum_{i=1}^{m}\max_{j}s_{ij},\qquad
R_{\mathrm{BERT}}=\frac{1}{n}\sum_{j=1}^{n}\max_{i}s_{ij},\qquad
F1_{\mathrm{BERT}}=\frac{2P_{\mathrm{BERT}}R_{\mathrm{BERT}}}{P_{\mathrm{BERT}}+R_{\mathrm{BERT}}}.
\]
Some implementations apply an optional threshold/importance weighting or baseline rescaling; M3 records the exact `bert_score` package version/settings and does not silently compare differently scaled scores.

**Symbol table.**
| Symbol | Meaning |
|---|---|
| \(m,n\) | number of candidate/reference tokens |
| \(e(\cdot)\) | contextual embedding |
| \(s_{ij}\) | cosine similarity between candidate token \(i\) and reference token \(j\) |
| \(P_{\mathrm{BERT}},R_{\mathrm{BERT}},F1_{\mathrm{BERT}}\) | BERTScore precision, recall, F1 |

**Toy example (check_math.py §4).** Candidate embeddings \((1,0),(0,1)\); reference embeddings \((0.8,0.6),(1,0),(0,1)\). Cosine matrix \([[0.8,1.0,0.0],[0.6,0.0,1.0]]\) → precision 1.0000, recall 0.9333 (max per reference column: 0.8, 1.0, 1.0; mean 0.9333), F1 0.9655.

## 5. Bootstrap confidence interval and paired bootstrap

**Formula (percentile bootstrap, nonparametric).** Given \(n\) evaluation items with metric values \(x_1,\dots,x_n\) (or a statistic \(\hat\theta=f(x_1,\dots,x_n)\)):

1. For \(b=1,\dots,B\), draw \(n\) indices uniformly with replacement, form resample \(x^{(b)}\), and compute \(\hat\theta^{(b)}\).
2. Sort \(\{\hat\theta^{(b)}\}_{b=1}^{B}\).
3. The \(100(1-\alpha)\%\) percentile CI is \([q_{\alpha/2},\,q_{1-\alpha/2}]\), where \(q_p\) is the \(p\)-quantile of the bootstrap distribution (linear interpolation).

For a paired comparison on the same documents, resample **document indices once per bootstrap replicate**, compute \(\Delta^{(b)}=\hat\theta_A^{(b)}-\hat\theta_B^{(b)}\), and take the interval of \(\Delta^{(b)}\). A 95% CI excluding 0 indicates a difference under the resampling model; it is not a guarantee and does not by itself correct for multiple comparisons. M3 uses \(B=1000\), seed 42 (configurable), and reports CIs rather than only point estimates.

**Symbol table.**
| Symbol | Meaning |
|---|---|
| \(B\) | number of bootstrap replicates |
| \(x^{(b)}\) | resample \(b\) |
| \(\hat\theta^{(b)}\) | statistic on resample \(b\) |
| \(q_p\) | empirical \(p\)-quantile |
| \(\alpha\) | significance level (0.05 for 95% CI) |
| \(\Delta^{(b)}\) | paired difference of statistics |

**Numeric example (check_math.py §5).** Values \([0.31,0.35,0.33,0.29,0.38,0.34,0.32,0.36]\): mean 0.3350; 1000-resample percentile 95% CI \([0.3162,0.3525]\) with seed 42.
