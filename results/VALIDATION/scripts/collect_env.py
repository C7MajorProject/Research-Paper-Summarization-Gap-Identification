"""Phase 1 environment / hardware / dependency snapshot for independent M2/M3 validation.

Writes results/VALIDATION/phase1/env.json and prints a concise summary.
Read-only except for the output file. No secrets are recorded.
"""
from __future__ import annotations

import json
import platform
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "VALIDATION" / "phase1"


def _cmd(args: list[str], timeout: int = 30) -> dict:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return {"cmd": args, "returncode": p.returncode,
                "stdout": p.stdout.strip()[:4000], "stderr": p.stderr.strip()[:2000]}
    except Exception as exc:
        return {"cmd": args, "error": str(exc)}


def _pkg(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    packages = [
        "csmc07", "pydantic", "pydantic-settings", "PyYAML", "httpx", "SQLAlchemy",
        "fastapi", "uvicorn", "PyMuPDF", "lxml", "rapidfuzz", "numpy", "scipy",
        "pandas", "torch", "transformers", "peft", "accelerate", "datasets",
        "sentencepiece", "rouge-score", "bert-score", "papermage", "semanticscholar",
        "spacy", "sentence-transformers", "scikit-learn", "pytest", "respx",
        "huggingface-hub", "tokenizers", "safetensors",
    ]
    env = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count": __import__("os").cpu_count(),
        "packages": {p: _pkg(p) for p in packages},
        "env_keys_present": {
            "SEMANTIC_SCHOLAR_API_KEY": bool(__import__("os").environ.get("SEMANTIC_SCHOLAR_API_KEY")),
            "HF_TOKEN": bool(__import__("os").environ.get("HF_TOKEN")),
            "CSMC07_GROBID_URL": bool(__import__("os").environ.get("CSMC07_GROBID_URL")),
        },
        "commands": {
            "git_head": _cmd(["git", "rev-parse", "HEAD"]),
            "git_branch": _cmd(["git", "branch", "--show-current"]),
            "git_status": _cmd(["git", "status", "--short"]),
            "tags": _cmd(["git", "tag", "--list"]),
            "nvidia_smi": _cmd(["nvidia-smi"]),
            "docker_version": _cmd(["docker", "version", "--format", "{{.Server.Version}}"]),
            "ollama_version": _cmd(["ollama", "--version"]),
            "ollama_list": _cmd(["ollama", "list"]),
            "docker_ps": _cmd(["docker", "ps", "--format", "{{.Names}} {{.Image}} {{.Status}}"]),
            "docker_images": _cmd(["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"]),
        },
    }
    # hardware via PowerShell CIM if available
    ps = shutil.which("powershell")
    if ps:
        env["commands"]["memory_cpu"] = _cmd([
            ps, "-NoProfile", "-Command",
            "$cs=Get-CimInstance Win32_ComputerSystem; "
            "$cpu=Get-CimInstance Win32_Processor; "
            "@{ram_bytes=$cs.TotalPhysicalMemory; cpu_name=($cpu.Name -join ','); "
            "cores=($cpu.NumberOfCores -join ','); logical=($cpu.NumberOfLogicalProcessors -join ',')} | ConvertTo-Json -Compress",
        ])
    # torch GPU check
    try:
        env["torch_cuda_available"] = subprocess.run(
            [sys.executable, "-c", "import torch; print(torch.cuda.is_available())"],
            capture_output=True, text=True, timeout=60,
        ).stdout.strip()
    except Exception as exc:
        env["torch_cuda_available"] = f"error: {exc}"

    (OUT / "env.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in env.items() if k != "commands"}, indent=2))
    for k, v in env["commands"].items():
        print(f"{k}: rc={v.get('returncode')} out={str(v.get('stdout', v.get('error', '')))[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
