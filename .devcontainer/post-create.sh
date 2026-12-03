#!/usr/bin/env bash
# Runs once after the codespace is created. Safe to re-run.
set -euo pipefail

sudo apt-get update -qq && sudo apt-get install -y -qq postgresql-client >/dev/null

python -m pip install --upgrade pip -q
if [ -f backend/pyproject.toml ]; then
  pip install -q -e "backend[dev]"
elif [ -f backend/requirements.txt ]; then
  pip install -q -r backend/requirements.txt
fi

if [ -f frontend/package-lock.json ]; then
  (cd frontend && npm ci --silent)
fi

echo "MedNexus dev container ready."
