#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
(
  cd frontend
  npm --cache ../.artifacts/npm-cache ci --ignore-scripts
  npm run build
)
exec .venv/bin/python -m nextlot "$@"
