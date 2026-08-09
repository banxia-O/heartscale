#!/usr/bin/env bash
# heartscale daily: native daily orchestration with safe env loading
# Runs at 00:05 daily, after the diary writer has finished.

set -euo pipefail

HEARTSCALE="${HEARTSCALE_BIN:-/usr/local/bin/heartscale}"
CONFIG="${HEARTSCALE_CONFIG:-/tmp/heartscale/config.yaml}"
ENV_FILE="${HEARTSCALE_ENV_FILE:-/root/.hermes/.env}"

echo "[heartscale-daily] $(date -Iseconds) starting"

# Do not `source` a general .env file: values containing spaces or shell syntax
# can be interpreted as commands. HeartScale parses assignments as data.
"$HEARTSCALE" --env-file "$ENV_FILE" --config "$CONFIG" compress --daily

echo "[heartscale-daily] $(date -Iseconds) done"
