#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r requirements.txt
(cd frontend && npm ci && npm run build)
cd backend
exec ../.venv/bin/waitress-serve --host=127.0.0.1 --port="${PORT:-5001}" --call app:create_app
