#!/usr/bin/env bash
# Run the AutoFix Agent backend locally with autoreload.
set -euo pipefail

cd "$(dirname "$0")/../backend"

if [ ! -d ".venv" ]; then
  echo "Creating virtualenv..."
  python3.12 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

pip install -q --upgrade pip
pip install -q -e ".[dev]"

export PYTHONPATH="$(pwd)"
uvicorn app.main:app --reload --host "${APP_HOST:-0.0.0.0}" --port "${APP_PORT:-8000}"
