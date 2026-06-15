#!/usr/bin/env bash
# Run the AutoFix Agent dashboard locally.
set -euo pipefail

cd "$(dirname "$0")/../frontend"

if [ ! -f ".env.local" ]; then
  cp .env.local.example .env.local
fi

if [ ! -d "node_modules" ]; then
  npm install
fi

npm run dev
