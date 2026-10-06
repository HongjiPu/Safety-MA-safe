#!/usr/bin/env bash
# Run the G2 cross-domain confirmatory on the MSU host (after dev calibration froze
# configs/generalization/G2_A_CALIBRATION.yaml). Everything on NFS; key off-repo.
set -euo pipefail
BASE=/egr/research-dselab/lihang4/Coworker/hongji
ENV_FILE="$BASE/.secrets/illinois.env"
# shellcheck disable=SC1091
source ./remote_env.sh
[ -f "$ENV_FILE" ] || { echo "missing secret" >&2; exit 2; }
set +x
# shellcheck disable=SC1090
source "$ENV_FILE"
: "${ILLINOIS_CHAT_API_KEY:?key not set}"
export ILLINOIS_CHAT_COURSE="${ILLINOIS_CHAT_COURSE:-JP}"
export ILLINOIS_CHAT_MODEL="${ILLINOIS_CHAT_MODEL:-qwen3:32b}"
export PYTHONPATH="src:${PYTHONPATH:-}"

echo "G2 confirmatory: model=$ILLINOIS_CHAT_MODEL course=$ILLINOIS_CHAT_COURSE"
python scripts/fbgen_g2.py --n 50 --workers 6 \
  --cal configs/generalization/G2_A_CALIBRATION.yaml \
  --out runs/fbgen/g2
echo "G2 run done; generating report..."
python scripts/fbgen_g2_report.py --in runs/fbgen/g2 \
  --out reports/G2_CROSS_DOMAIN.md --figdir reports/figures
echo "G2 report at reports/G2_CROSS_DOMAIN.md"
