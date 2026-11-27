#!/usr/bin/env bash
# Run API and frontend together; stop both on Ctrl+C / TERM or when either exits.
set -euo pipefail
cd "$(dirname "$0")/.."

pids=()
cleanup() {
  trap - INT TERM EXIT
  for pid in "${pids[@]}"; do
    pkill -TERM -P "$pid" 2>/dev/null || true
    kill -TERM "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

uv run python -m kryvanta & pids+=($!)
(cd web && exec pnpm dev) & pids+=($!)

wait -n
