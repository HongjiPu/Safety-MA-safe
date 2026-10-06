#!/usr/bin/env bash
# Run the Phase-A live canary ON THE MSU HOST, under the hongji NFS folder.
# Invoked via:  ssh msu-gr 'bash -lc "cd <repo> && bash scripts/fbgen_canary_host.sh"'
#
# Everything stays on NFS (remote_env.sh sets TMPDIR/caches there). The Illinois
# key is sourced from the off-repo secret and never echoed. Hard ceiling 250 calls.
set -euo pipefail
BASE=/egr/research-dselab/lihang4/Coworker/hongji
ENV_FILE="$BASE/.secrets/illinois.env"

# env: conda ssma, NFS TMPDIR/caches, cd to the repo
# shellcheck disable=SC1091
source ./remote_env.sh

# credential (chmod 600, off-repo) — sourced, never printed
if [ ! -f "$ENV_FILE" ]; then
  echo "missing secret $ENV_FILE" >&2; exit 2
fi
set +x
# shellcheck disable=SC1090
source "$ENV_FILE"
: "${ILLINOIS_CHAT_API_KEY:?key not set by secret}"

# primary backbone = course JP / qwen3:32b (dev/pilot backbone), unless overridden
export ILLINOIS_CHAT_COURSE="${ILLINOIS_CHAT_COURSE:-JP}"
export ILLINOIS_CHAT_MODEL="${ILLINOIS_CHAT_MODEL:-qwen3:32b}"

export PYTHONPATH="src:${PYTHONPATH:-}"
echo "running canary: model=$ILLINOIS_CHAT_MODEL course=$ILLINOIS_CHAT_COURSE ceiling=250"
python scripts/fbgen_canary.py \
  --max-calls 250 \
  --n-a2a 10 \
  --n-domain-each 10 \
  --out reports/LIVE_CANARY_GENERALIZATION.md \
  --log runs/fbgen/canary_events.jsonl
echo "canary done; report at reports/LIVE_CANARY_GENERALIZATION.md"
