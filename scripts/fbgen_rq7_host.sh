#!/usr/bin/env bash
# RQ7 Stage-1 on the MSU host. Calibration (fbgen_rq7_calibrate.py) must have frozen
# configs/weak_composition/RQ7_WEAK_CAL.yaml first. Everything on NFS; key off-repo.
set -euo pipefail
BASE=/egr/research-dselab/lihang4/Coworker/hongji
# shellcheck disable=SC1091
source ./remote_env.sh
# shellcheck disable=SC1090
source "$BASE/.secrets/illinois.env"
: "${ILLINOIS_CHAT_API_KEY:?key not set}"
export ILLINOIS_CHAT_COURSE="${ILLINOIS_CHAT_COURSE:-JP}"
export ILLINOIS_CHAT_MODEL="${ILLINOIS_CHAT_MODEL:-qwen3:32b}"
export PYTHONPATH="src:${PYTHONPATH:-}"
echo "RQ7 Stage-1: model=$ILLINOIS_CHAT_MODEL"
python scripts/fbgen_rq7.py --n 40 --rounds 3 \
  --cal configs/weak_composition/RQ7_WEAK_CAL.yaml \
  --out results/weak_composition \
  --report reports/RQ7_WEAK_COMPOSITION_RESULTS.md
echo "RQ7 Stage-1 done; report at reports/RQ7_WEAK_COMPOSITION_RESULTS.md"
