"""Characterisation tests for the preserved legacy gap engine (M2-002).

The legacy engine (Pavan/gap_engine.py) is copied verbatim to legacy/gap_engine.py.
These tests freeze its behaviour on local fixture PDFs (golden JSON in
tests/fixtures/golden/) and assert the snapshot is byte-identical to Pavan/.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEGACY_DIR = ROOT / "legacy"
GOLDEN_DIR = ROOT / "tests" / "fixtures" / "golden"
FIXTURE_GEN = ROOT / "tests" / "fixtures" / "make_test_pdfs.py"

FIXTURE_SPECS = {
    "synthetic_paper": "generated",  # generated via make_test_pdfs.py
    "bart_paper": ROOT / "Pavan" / "BART Denoising Sequence-to-Sequence Pre-training.pdf",
    "scibert_paper": ROOT / "Pavan" / "SciBERT A Pretrained Language Model for Scientific Text.pdf",
}


def test_legacy_snapshot_is_verbatim_copy():
    orig = ROOT / "Pavan" / "gap_engine.py"
    copy = LEGACY_DIR / "gap_engine.py"
    assert orig.exists() and copy.exists()
    assert hashlib.sha256(orig.read_bytes()).hexdigest() == hashlib.sha256(copy.read_bytes()).hexdigest()


def test_legacy_copy_has_no_scibert_or_hardcoded_patch():
    text = (LEGACY_DIR / "gap_engine.py").read_text(encoding="utf-8")
    assert 'SentenceTransformer("all-MiniLM-L6-v2")' in text
    assert "SciBERT/SBERT" in text  # misleading print only; no SciBERT import
    assert "import transformers" not in text


@pytest.fixture(scope="module")
def legacy_engine():
    random.seed(42)
    try:
        import numpy as np
        import torch

        np.random.seed(42)
        torch.manual_seed(42)
    except Exception:
        pass
    spec = importlib.util.spec_from_file_location("legacy_gap_engine_under_test", LEGACY_DIR / "gap_engine.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _ensure_generated_fixtures(tmp_path: Path) -> dict[str, Path]:
    out = tmp_path / "pdfs"
    out.mkdir(parents=True, exist_ok=True)
    ns: dict = {"__name__": "make_test_pdfs"}
    exec(compile(FIXTURE_GEN.read_text(encoding="utf-8"), str(FIXTURE_GEN), "exec"), ns)
    ns["main"].__globals__["sys"].argv = ["make_test_pdfs.py", str(out)]
    # call helpers directly to avoid argv side effects
    ns["make_synthetic"](out)
    return {"synthetic_paper": out / "synthetic_paper.pdf"}


def _paths(tmp_path: Path) -> dict[str, Path]:
    generated = _ensure_generated_fixtures(tmp_path)
    out = {}
    for name, spec in FIXTURE_SPECS.items():
        out[name] = generated[name] if spec == "generated" else Path(spec)
    return out


def _assert_same(actual: dict, expected: dict, tol: float = 1e-4) -> None:
    assert set(actual) == set(expected)
    for key in ("contributions", "methodology", "limitations", "future_work"):
        assert actual[key] == expected[key], f"{key} changed"
        assert len(actual[key]) <= 3  # documented top-3 cap (may be exceeded only via legacy bug)
    assert len(actual["identified_gaps"]) == len(expected["identified_gaps"]) <= 4
    for a, e in zip(actual["identified_gaps"], expected["identified_gaps"], strict=False):
        assert a["statement"] == e["statement"]
        assert a["gap_category"] == e["gap_category"]
        assert a["recommendation"] == e["recommendation"]
        assert abs(a["confidence_score"] - e["confidence_score"]) <= tol


@pytest.mark.parametrize("name", sorted(FIXTURE_SPECS))
def test_legacy_output_matches_golden(legacy_engine, tmp_path, name):
    pdf = _paths(tmp_path)[name]
    golden_path = GOLDEN_DIR / f"legacy_{name}.json"
    if not pdf.exists() or not golden_path.exists():
        pytest.skip(f"fixture or golden missing for {name}")
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    actual = legacy_engine.identify_research_gaps(str(pdf))
    for key in ("contributions", "methodology", "limitations", "future_work"):
        assert isinstance(actual[key], list)
        assert actual[key] == golden[key], f"{name}: {key} differs from golden"
    assert len(actual["identified_gaps"]) == len(golden["identified_gaps"])
    for a, e in zip(actual["identified_gaps"], golden["identified_gaps"], strict=False):
        assert a["statement"] == e["statement"]
        assert a["gap_category"] == e["gap_category"]
        assert a["recommendation"] == e["recommendation"]
        assert abs(a["confidence_score"] - e["confidence_score"]) <= 1e-4
        assert set(a) == {"gap_category", "confidence_score", "statement", "recommendation"}


def test_legacy_output_differs_from_frontend_sample_keys():
    """Documents the verified contract mismatch (PLAN_DELTAS D-03)."""
    sample = (ROOT / "Pavan" / "Connections with members.txt").read_text(encoding="utf-8")
    assert '"category":' in sample and '"confidence":' in sample
    assert '"gap_category"' not in sample and '"confidence_score"' not in sample
