#!/usr/bin/env bash
# Start de FastAPI-backend en de Next.js-frontend naast elkaar.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "Maak eerst een virtualenv: python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt"
  exit 1
fi

if [ ! -d frontend/node_modules ]; then
  echo "Installeer eerst de frontend: cd frontend && npm install"
  exit 1
fi

.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT

cd frontend
npm run dev -- --hostname 0.0.0.0 --port 3000
