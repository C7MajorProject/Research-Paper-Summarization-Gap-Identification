#!/usr/bin/env bash
# M1-001: re-run local-only M1 inspection scripts in isolated copies.
# Nothing under "Gnana Prasuna/" is modified (copies live in a temp dir).
# Network/HF-dependent scripts are recorded as NOT-RERUN with a reason.
#
# Usage (from repo root):
#   bash m1/scripts/rerun_all.sh
set -euo pipefail

cd "$(dirname "$0")/../.."
PY="${PYTHON:-python}"
if [ -x "venv/Scripts/python.exe" ]; then
  PY="venv/Scripts/python.exe"
elif [ -x "venv/bin/python" ]; then
  PY="venv/bin/python"
fi

mkdir -p results/M1-001
"$PY" m1/scripts/m1_audit_local.py --results results/M1-001 | tee results/M1-001/rerun_console.log
