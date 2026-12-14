#!/usr/bin/env bash
# Start de verwerker en de studio als ze nog niet lopen. Draait bij elke start van de codespace.
set -u

cd "$(dirname "$0")/.."
mkdir -p logs

if ! curl -sf http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
  nohup python3 -m uvicorn app.main:app --app-dir backend \
    --host 127.0.0.1 --port 8000 > logs/backend.log 2>&1 &
  echo "Verwerker gestart op poort 8000."
fi

if ! curl -sf http://127.0.0.1:3000/ >/dev/null 2>&1; then
  (
    cd frontend || exit 1
    BACKEND_URL=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 \
      nohup npm run dev -- -H 0.0.0.0 -p 3000 > ../logs/frontend.log 2>&1 &
  )
  echo "Studio gestart op poort 3000."
fi

exit 0
