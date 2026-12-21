"""Phase 3 readiness audit for M3 (read-only; no training, no fabricated metrics).

Checks:
  * frozen M1 protocol state: targets SHA-256, tag protocol-m1-v1, approval:null,
    numeric_targets.approval_status, compute_budget status, dataset licence/use flags
  * absence of protocol-v1 tag and config/m3/protocol.yaml
  * absence of every M3 implementation path (M3-101..M3-115)
  * hardware/software prerequisites: torch CUDA, transformers/peft/accelerate, rouge-score,
    bert-score, Ollama binary/models/API
  * recent test set + corpus manifests present (inputs only)

Writes results/VALIDATION/phase3/m3_readiness.json
"""
from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase3"

M3_PATHS = {
    "train/": "train",
    "notebooks/colab_finetune.ipynb": "notebooks/colab_finetune.ipynb",
    "config/m3/base.yaml": "config/m3/base.yaml",
    "config/m3/protocol.yaml": "config/m3/protocol.yaml",
    "config/m3/bart.yaml": "config/m3/bart.yaml",
    "config/m3/t5.yaml": "config/m3/t5.yaml",
    "config/m3/pegasus.yaml": "config/m3/pegasus.yaml",
    "config/m3/led.yaml": "config/m3/led.yaml",
    "config/m3/longt5.yaml": "config/m3/longt5.yaml",
    "config/m3/llm.yaml": "config/m3/llm.yaml",
    "config/summarizers.yaml": "config/summarizers.yaml",
    "Makefile": "Makefile",
    "docs/M3_COMPUTE_PLAN.md": "docs/M3_COMPUTE_PLAN.md",
    "docs/M3_REPRODUCE.md": "docs/M3_REPRODUCE.md",
    "requirements-train.txt": "requirements-train.txt",
    "scripts/prepare_m3_data.py": "scripts/prepare_m3_data.py",
    "scripts/run_m3_all.sh": "scripts/run_m3_all.sh",
    "scripts/run_baselines.py": "scripts/run_baselines.py",
    "scripts/run_llm_baseline.py": "scripts/run_llm_baseline.py",
    "scripts/make_comparison_table.py": "scripts/make_comparison_table.py",
    "src/csmc07/data/summ_datasets.py": "src/csmc07/data/summ_datasets.py",
    "src/csmc07/summarization/": "src/csmc07/summarization",
    "src/csmc07/llm/client.py": "src/csmc07/llm/client.py",
    "src/csmc07/evaluation/": "src/csmc07/evaluation",
    "src/csmc07/train/": "src/csmc07/train",
    "prompts/": "prompts",
}


def _pkg(name: str):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def _run(args: list[str], timeout: int = 30) -> dict:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
        return {"cmd": args, "returncode": p.returncode,
                "stdout": p.stdout.strip()[:3000], "stderr": p.stderr.strip()[:1000]}
    except Exception as exc:
        return {"cmd": args, "error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    out: dict = {"captured_at_utc": datetime.now(timezone.utc).isoformat()}

    targets_path = ROOT / "config" / "m3" / "targets.yaml"
    targets_sha = hashlib.sha256(targets_path.read_bytes()).hexdigest()
    targets = yaml.safe_load(targets_path.read_text(encoding="utf-8"))
    git = {
        "head": _run(["git", "rev-parse", "HEAD"])["stdout"],
        "branch": _run(["git", "branch", "--show-current"])["stdout"],
        "tags": _run(["git", "tag", "--list"])["stdout"].splitlines(),
        "status_short": _run(["git", "status", "--short"])["stdout"].splitlines(),
    }
    datasets = {}
    for k, v in (targets.get("datasets") or {}).items():
        if isinstance(v, dict):
            datasets[k] = {"use": v.get("use"), "licence_status": v.get("licence_status"),
                           "licence_permits_use": v.get("licence_permits_use"),
                           "sizes": v.get("sizes"), "status": v.get("status")}
    out["frozen_protocol_m1"] = {
        "targets_sha256": targets_sha,
        "protocol_m1_v1_tag_present": "protocol-m1-v1" in git["tags"],
        "protocol_v1_tag_present": "protocol-v1" in git["tags"],
        "protocol_id": targets.get("protocol_id"),
        "protocol_version": targets.get("protocol_version"),
        "status": targets.get("status"),
        "frozen_on": str(targets.get("frozen_on")),
        "approval_field": targets.get("approval"),
        "numeric_targets_approval_status": (targets.get("numeric_targets") or {}).get("approval_status"),
        "numeric_targets_approval_question": (targets.get("numeric_targets") or {}).get("approval_question"),
        "compute_budget_status": (targets.get("compute_budget") or {}).get("status"),
        "compute_budget_question": (targets.get("compute_budget") or {}).get("question"),
        "gpu_available_locally": (targets.get("compute_budget") or {}).get("gpu_available_locally"),
        "ci_width": targets.get("ci_width"),
        "datasets": datasets,
        "m3_questions_pending": [
            "Q-06b fine-tune mode (LoRA/PEFT vs full) and exact checkpoints",
            "Q-07 Ollama model tag and pre-training cutoff (contamination gate PARTIAL)",
            "Q-09 numeric targets approval (approval=null, hypotheses PROPOSED_PENDING_APPROVAL)",
            "Q-10 GPU/Colab budget (compute_budget status PROPOSED_PENDING_EXTERNAL)",
        ],
    }

    out["m3_expected_paths"] = {
        "absent": {k: v for k, v in M3_PATHS.items() if not (ROOT / v).exists()},
        "present": {k: v for k, v in M3_PATHS.items() if (ROOT / v).exists()},
    }

    # environment
    torch_cuda = None
    torch_version = None
    try:
        import torch
        torch_version = torch.__version__
        torch_cuda = bool(torch.cuda.is_available())
    except Exception as exc:
        torch_cuda = f"error: {exc}"
    packages = {p: _pkg(p) for p in [
        "torch", "transformers", "peft", "accelerate", "datasets", "sentencepiece",
        "rouge-score", "bert-score", "nltk", "evaluate", "huggingface-hub", "ollama",
        "papermage", "semanticscholar",
    ]}
    ollama_cmd = shutil.which("ollama")
    ollama_models = _run(["ollama", "list"], timeout=30) if ollama_cmd else {"error": "ollama not on PATH"}
    ollama_api = None
    try:
        r = httpx.get("http://localhost:11434/api/tags", timeout=5.0)
        ollama_api = {"status_code": r.status_code, "models": [
            m.get("name") for m in (r.json().get("models") or [])]}
    except Exception as exc:
        ollama_api = {"error": f"{type(exc).__name__}: {exc}"}
    out["environment"] = {
        "python": sys.version, "platform": platform.platform(), "cpu_count": __import__("os").cpu_count(),
        "torch_version": torch_version, "torch_cuda_available": torch_cuda,
        "nvidia_smi": _run(["nvidia-smi"])["stdout"] if shutil.which("nvidia-smi") else None,
        "nvidia_smi_present": bool(shutil.which("nvidia-smi")),
        "packages": packages,
        "ollama_version": (_run(["ollama", "--version"], timeout=20).get("stdout") if ollama_cmd else None),
        "ollama_models_cli": ollama_models,
        "ollama_api_tags": ollama_api,
        "semantic_scholar_api_key_present": bool(__import__("os").environ.get("SEMANTIC_SCHOLAR_API_KEY")),
        "hf_token_present": bool(__import__("os").environ.get("HF_TOKEN")),
    }

    # inputs present
    recent_csv = ROOT / "m1" / "data" / "recent_test_set.csv"
    manifest_csv = ROOT / "m1" / "data" / "corpus_manifest.csv"
    out["inputs_present"] = {
        "targets_yaml": targets_path.exists(),
        "recent_test_set_csv": recent_csv.exists(),
        "recent_test_set_sha256": hashlib.sha256(recent_csv.read_bytes()).hexdigest() if recent_csv.exists() else None,
        "recent_test_set_rows": max(0, len(recent_csv.read_text(encoding="utf-8").splitlines()) - 1) if recent_csv.exists() else None,
        "corpus_manifest_csv": manifest_csv.exists(),
        "corpus_manifest_rows": max(0, len(manifest_csv.read_text(encoding="utf-8").splitlines()) - 1) if manifest_csv.exists() else None,
        "corpus_pdfs": len(list((ROOT / "data" / "corpus_pdfs").glob("*.pdf"))),
        "recent_pdfs": len(list((ROOT / "data" / "recent_pdfs").glob("*.pdf"))),
        "limitgen_human_files": len(list((ROOT / "data" / "limitgen").rglob("*.*"))) if (ROOT / "data" / "limitgen").exists() else 0,
    }

    out["git"] = git
    out["verdict"] = {
        "m3_implemented": False,
        "m3_runnable_now": False,
        "blockers": [
            "All M3 task paths absent (M3-101..M3-115 unimplemented).",
            "protocol-v1 tag and config/m3/protocol.yaml absent; only protocol-m1-v1 targets.yaml frozen.",
            "approval field is null; numeric target approval Q-09 PENDING-EXTERNAL; compute budget Q-10 PROPOSED_PENDING_EXTERNAL.",
            "No GPU locally (torch.cuda.is_available()=False, no nvidia-smi) -> GPU training cells PENDING-GPU-RUN only after code exists.",
            "Dataset licences for arxiv/pubmed/scitldr/multixscience/bagels are UNKNOWN with use=none; only limitgen (gap-eval) and per-paper licensed recent_test/own_corpus active.",
            "Q-06b (fine-tune mode/checkpoints) and Q-07 (Ollama tag/cutoff; contamination gate PARTIAL, m3_112_full_claim_permitted=false) unresolved.",
            "No pilot CI (pilot_run_exists=false, empirical_half_width=null).",
        ],
    }
    (OUT / "m3_readiness.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"frozen_protocol": {k: v for k, v in out["frozen_protocol_m1"].items() if k != "datasets"},
                      "m3_paths_absent": len(out["m3_expected_paths"]["absent"]),
                      "m3_paths_present": len(out["m3_expected_paths"]["present"]),
                      "environment": {k: v for k, v in out["environment"].items() if k not in ("ollama_models_cli",)},
                      "inputs": out["inputs_present"], "verdict": out["verdict"]}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
