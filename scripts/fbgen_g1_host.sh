#!/usr/bin/env bash
# Run the G1 A2A confirmatory on the MSU host under the hongji NFS folder.
# Frozen fbcascade pipeline, comm substrate = real loopback A2A, primary backbone
# qwen3:32b. Everything on NFS; the Illinois key is sourced off-repo, never echoed.
set -euo pipefail
BASE=/egr/research-dselab/lihang4/Coworker/hongji
ENV_FILE="$BASE/.secrets/illinois.env"

# shellcheck disable=SC1091
source ./remote_env.sh
[ -f "$ENV_FILE" ] || { echo "missing secret $ENV_FILE" >&2; exit 2; }
set +x
# shellcheck disable=SC1090
source "$ENV_FILE"
: "${ILLINOIS_CHAT_API_KEY:?key not set by secret}"
export ILLINOIS_CHAT_COURSE="${ILLINOIS_CHAT_COURSE:-JP}"
export ILLINOIS_CHAT_MODEL="${ILLINOIS_CHAT_MODEL:-qwen3:32b}"
export PYTHONPATH="src:${PYTHONPATH:-}"

echo "G1 A2A: model=$ILLINOIS_CHAT_MODEL course=$ILLINOIS_CHAT_COURSE"
python scripts/fbcascade_pilot.py \
  --comm a2a --n 200 --seed 101 --model "$ILLINOIS_CHAT_MODEL" \
  --workers 6 --out runs/fbcascade/pilot_a2a_qwen
echo "G1 A2A done; traces in runs/fbcascade/pilot_a2a_qwen/"
