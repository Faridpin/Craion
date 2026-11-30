#!/usr/bin/env bash
# Reproduce the CRAION v1.0 baseline experiments (Linux/macOS).
# Usage: experiments/run_baseline.sh [repetitions]
set -euo pipefail
cd "$(dirname "$0")/.."
REPS="${1:-5}"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  .venv/bin/pip install -e .
fi
PY=.venv/bin/python
$PY -m pytest -q
$PY -m craion.cli sysinfo > results/baseline/sysinfo.json
$PY -m craion.cli experiment all --engine v1 --reps "$REPS"
$PY -m craion.cli report
echo "Done. See reports/baseline_report.md"
