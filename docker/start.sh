#!/usr/bin/env bash
# Start de verwerker (poort 8000, alleen intern) en de studio (poort 3000).
set -euo pipefail

mkdir -p "${STORAGE_DIR:-/data}"

cd /app
export BACKEND_URL="http://127.0.0.1:8000"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 &
backend=$!

cd /app/frontend
node node_modules/next/dist/bin/next start -H 0.0.0.0 -p "${PORT:-3000}" &
frontend=$!

cleanup() {
  kill "$frontend" "$backend" 2>/dev/null || true
}
trap cleanup INT TERM

code=0
wait -n "$backend" "$frontend" || code=$?
cleanup
exit "$code"
