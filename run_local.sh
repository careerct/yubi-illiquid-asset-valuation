#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -d .venv || ! -d frontend/node_modules ]]; then
  echo "Run setup first: python -m venv .venv && .venv/bin/pip install -r requirements.txt && cd frontend && npm ci"
  exit 1
fi
source .venv/bin/activate
(uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!
(cd frontend && npm run dev -- --host 127.0.0.1) &
FRONTEND_PID=$!
trap 'kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true' EXIT INT TERM
wait
