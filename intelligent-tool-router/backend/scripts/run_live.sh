#!/usr/bin/env bash
# Starts the middleware with the REAL Crest AI Gateway (Bedrock) enabled, by
# explicitly sourcing .env.live — never the default `.env`, so this is always
# a deliberate opt-in and never something the graded test suite picks up.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env.live ]; then
  echo "error: backend/.env.live not found (copy/create it with real gateway credentials first)" >&2
  exit 1
fi

set -a
source .env.live
set +a

echo "starting middleware with LLM_PROVIDER=${LLM_PROVIDER:-unset} ENABLE_LLM=${ENABLE_LLM:-unset}"
exec venv/bin/uvicorn app.main:app --port "${PORT:-8000}"
