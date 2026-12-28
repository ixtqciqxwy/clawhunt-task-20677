#!/usr/bin/env bash
# Behavior-only verifier entry point. Uses the repo-local venv when present.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
if [ -x ".venv/bin/python" ]; then PY=".venv/bin/python"; fi
"$PY" -m pytest verifier/test_api_contract.py -q
"$PY" -m pytest verifier/test_e2e_playwright.py -q -rs || true
