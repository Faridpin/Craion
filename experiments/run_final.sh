#!/usr/bin/env bash
# Final comparative evaluation: v1.0 vs v2.0 on the unseen V1-V7 suite (Linux/macOS).
# Usage: experiments/run_final.sh [repetitions] [platform-name]
set -euo pipefail
cd "$(dirname "$0")/.."
REPS="${1:-5}"; PLAT="${2:-linux}"; SEED=7919
PY=${PY:-python3}
export PYTHONPATH=src
for ENGINE in v1 v2; do
  $PY -m craion.cli experiment final --engine "$ENGINE" --seed "$SEED" --reps "$REPS" --out "results/final/$PLAT/$ENGINE"
  $PY -m craion.cli analyze --results "results/final/$PLAT/$ENGINE"
done
echo "Done: results/final/$PLAT/{v1,v2}"
