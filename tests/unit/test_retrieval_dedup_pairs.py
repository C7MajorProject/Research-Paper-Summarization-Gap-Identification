"""M2-042 50-pair evaluation assertions."""
from __future__ import annotations

from csmc07.retrieval.dedup_eval import build_eval_pairs, evaluate_pairs


def test_50_pair_set_has_expected_balance():
    pairs = build_eval_pairs()
    assert len(pairs) == 50
    assert sum(1 for p in pairs if p["expected_merge"]) == 25
    assert sum(1 for p in pairs if not p["expected_merge"]) == 25


def test_evaluation_metrics_and_no_part_i_ii_false_merge():
    result = evaluate_pairs()
    assert result["n_pairs"] == 50
    assert result["tp"] + result["fp"] + result["fn"] + result["tn"] == 50
    assert result["part_i_ii_false_merges"] == 0
    assert result["precision"] >= 0.95
    assert result["recall"] >= 0.95
