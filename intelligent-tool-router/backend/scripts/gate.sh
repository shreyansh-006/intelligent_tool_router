#!/usr/bin/env bash
# One-line PASS/FAIL wrapper around the master gate runner.
# Auto-activates the local venv if present so bare `python`/`pytest` resolve.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$(dirname "$HERE")"
cd "$BACKEND"

if [[ -x "$BACKEND/venv/bin/python" ]]; then
  export PATH="$BACKEND/venv/bin:$PATH"
fi

python harness/gate_runner.py
code=$?

echo
if [[ $code -eq 0 ]]; then
  echo "GATE: PASS — all five gates green (G-UNIT, G-GUARDRAIL, G-MUTATIONS, G-BM, G-CREST)"
else
  echo "GATE: FAIL — see the BLOCKED line above"
fi
exit $code
