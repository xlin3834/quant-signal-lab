#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
if [ ! -d frontend/node_modules ]; then
  (cd frontend && npm install --no-audit --no-fund)
fi
(cd frontend && npm run build)
export DATA_DIR="${DATA_DIR:-$ROOT/data}"
export PORT="${PORT:-8080}"
exec .venv/bin/python -m uvicorn backend.app.main:app --host 0.0.0.0 --port "$PORT"
