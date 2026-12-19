"""Numeric sanity checks for m0/MATH_NOTES.md (M0-003).

Run from repo root: python m0/scripts/check_math.py
Only standard-library math is used so the checks run in any Python 3.10+ env.
"""
from __future__ import annotations

import math
import random


def softmax(xs: list[float]) -> list[float]:
    m = max(xs)
    es = [math.exp(x - m) for x in xs]
    s = sum(es)
    return [e / s for e in es]


def cross_entropy(probs: list[float], target: int, label_smoothing: float = 0.0) -> float:
    k = len(probs)
    q = [label_smoothing / k + (1.0 - label_smoothing if i == target else 0.0) for i in range(k)]
    return -sum(qi * math.log(pi) for qi, pi in zip(q, probs))


def attention_scores(n: int, window: int, global_tokens: int = 1) -> dict[str, int]:
    dense = n * n
    local = n * window
    with_global = local + n * global_tokens
    return {"dense": dense, "local": local, "local_plus_global": with_global}


def ngram_counts(tokens: list[str], n: int) -> dict[tuple[str, ...], int]:
    out: dict[tuple[str, ...], int] = {}
    for i in range(n - 1, len(tokens)):
        g = tuple(tokens[i - n + 1 : i + 1])
        out[g] = out.get(g, 0) + 1
    return out


def rouge_n(cand: list[str], ref: list[str], n: int) -> tuple[float, float, float]:
    c, r = ngram_counts(cand, n), ngram_counts(ref, n)
    overlap = sum(min(v, r.get(k, 0)) for k, v in c.items())
    p = overlap / sum(c.values()) if c else 0.0
    rec = overlap / sum(r.values()) if r else 0.0
    f1 = 2 * p * rec / (p + rec) if p + rec else 0.0
    return p, rec, f1


def lcs_len(a: list[str], b: list[str]) -> int:
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, x in enumerate(a, 1):
        for j, y in enumerate(b, 1):
            dp[i][j] = dp[i - 1][j - 1] + 1 if x == y else max(dp[i - 1][j], dp[i][j - 1])
    return dp[-1][-1]


def rouge_l(cand: list[str], ref: list[str]) -> tuple[float, float, float]:
    lcs = lcs_len(cand, ref)
    p = lcs / len(cand) if cand else 0.0
    rec = lcs / len(ref) if ref else 0.0
    f1 = 2 * p * rec / (p + rec) if p + rec else 0.0
    return p, rec, f1


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def bertscore_toy(cand: list[list[float]], ref: list[list[float]], threshold: float = 0.0) -> dict[str, float]:
    sims = [[cosine(c, r) for r in ref] for c in cand]
    p = sum(max(row) for row in sims) / len(sims)
    r = sum(max(sims[i][j] for i in range(len(cand))) for j in range(len(ref))) / len(ref)
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1}


def percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        raise ValueError("empty")
    pos = (len(sorted_vals) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def bootstrap_ci(values: list[float], n_boot: int = 1000, seed: int = 42, alpha: float = 0.05) -> tuple[float, float, float]:
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        sample = [values[rng.randrange(len(values))] for _ in values]
        means.append(sum(sample) / len(sample))
    means.sort()
    return sum(values) / len(values), percentile(means, alpha / 2), percentile(means, 1 - alpha / 2)


def main() -> None:
    print("=== 1. Seq2seq cross-entropy (teacher forcing) ===")
    # One decoder step, K=2 classes: target class 0 has probability 0.7, other 0.2;
    # probs need not sum to 1 if unnormalised logits are passed through softmax first.
    logits = [1.0, -0.5]
    probs = softmax(logits)
    ce = -math.log(probs[0])
    ce_ls = cross_entropy(probs, target=0, label_smoothing=0.1)
    print(f"logits={logits} -> softmax probs={[round(p, 6) for p in probs]}")
    print(f"CE(target=0) = -ln(p0) = {ce:.6f}")
    print(f"CE with label_smoothing=0.1, K=2 = {ce_ls:.6f}")

    print("\n=== 2. Attention score counts (not including d or heads) ===")
    for n in (1024, 16384):
        for w in (512,):
            s = attention_scores(n, w)
            print(f"n={n}, w={w}: dense n^2={s['dense']:,}; local n*w={s['local']:,}; "
                  f"local+global(g=1)={s['local_plus_global']:,}; "
                  f"dense/local={s['dense']/s['local']:.1f}x")
            bytes_dense = s["dense"] * 4
            bytes_local = s["local"] * 4
            print(f"  float32 score-matrix bytes: dense={bytes_dense:,} ({bytes_dense/1e6:.2f} MB), "
                  f"local={bytes_local:,} ({bytes_local/1e6:.2f} MB)")

    print("\n=== 3. ROUGE-N / ROUGE-L toy example ===")
    ref = "the cat sat on the mat".split()
    cand = "the cat sat".split()
    p1, r1, f1_1 = rouge_n(cand, ref, 1)
    p2, r2, f1_2 = rouge_n(cand, ref, 2)
    pl, rl, f1_l = rouge_l(cand, ref)
    print(f"candidate={cand}")
    print(f"reference={ref}")
    print(f"ROUGE-1 P={p1:.4f} R={r1:.4f} F1={f1_1:.4f}")
    print(f"ROUGE-2 P={p2:.4f} R={r2:.4f} F1={f1_2:.4f}")
    print(f"ROUGE-L (LCS={lcs_len(cand, ref)}) P={pl:.4f} R={rl:.4f} F1={f1_l:.4f}")

    print("\n=== 4. BERTScore-style greedy token matching (toy 2-D embeddings) ===")
    cand_emb = [[1.0, 0.0], [0.0, 1.0]]
    ref_emb = [[0.8, 0.6], [1.0, 0.0], [0.0, 1.0]]
    scores = bertscore_toy(cand_emb, ref_emb)
    sims = [[round(cosine(c, r), 4) for r in ref_emb] for c in cand_emb]
    print(f"cosine matrix={sims}")
    print(f"precision={scores['precision']:.4f} recall={scores['recall']:.4f} F1={scores['f1']:.4f}")

    print("\n=== 5. Bootstrap CI for a mean (1000 resamples, seed=42, percentile) ===")
    values = [0.31, 0.35, 0.33, 0.29, 0.38, 0.34, 0.32, 0.36]
    mean, lo, hi = bootstrap_ci(values, n_boot=1000, seed=42, alpha=0.05)
    print(f"values={values}")
    print(f"mean={mean:.4f}; 95% percentile bootstrap CI=[{lo:.4f}, {hi:.4f}]")
    print("Paired bootstrap: resample document indices once, compute delta = metric_A - metric_B per resample,")
    print("take the alpha/2 and 1-alpha/2 quantiles of the delta distribution; CI excluding 0 is evidence of a difference.")


if __name__ == "__main__":
    main()
