#!/usr/bin/env bash
# heartscale daily: native daily orchestration with safe env loading
# Schedule at 00:10 Asia/Shanghai. The optional bridge checks yesterday’s diary.

set -euo pipefail

if [[ -f "${HERMES_HOME:-$HOME/.hermes}/diary-bridge.json" ]]; then
    exec python3 "$(dirname "$0")/diary_bridge.py" --daily
fi

HEARTSCALE="${HEARTSCALE_BIN:-/usr/local/bin/heartscale}"
CONFIG="${HEARTSCALE_CONFIG:-/tmp/heartscale/config.yaml}"
ENV_FILE="${HEARTSCALE_ENV_FILE:-${HERMES_HOME:-$HOME/.hermes}/.env}"

echo "[heartscale-daily] $(date -Iseconds) starting"

# Do not `source` a general .env file: values containing spaces or shell syntax
# can be interpreted as commands. HeartScale parses assignments as data.
"$HEARTSCALE" --env-file "$ENV_FILE" --config "$CONFIG" compress --daily

echo "[heartscale-daily] $(date -Iseconds) done"