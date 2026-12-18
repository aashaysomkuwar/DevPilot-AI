#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 scripts/bootstrap.py
if [ "${1:-}" = "--compose" ];then exec docker compose up --build;fi
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
python backend/fetch_runtime.py
(cd frontend && npm ci)
(cd backend && exec python -m uvicorn app.main:app --host 127.0.0.1 --no-access-log) &
api=$!
trap 'kill "$api" 2>/dev/null || true' EXIT
cd frontend
npm run dev -- --host localhost --port 5173 --strictPort
