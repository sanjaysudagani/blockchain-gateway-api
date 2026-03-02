#!/usr/bin/env bash
set -euo pipefail

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is not installed. Install Python 3.10+ and try again."
  exit 1
fi

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

VENV_PYTHON=".venv/bin/python"
VENV_PIP3=".venv/bin/pip3"

if [ ! -x "$VENV_PYTHON" ] || [ ! -x "$VENV_PIP3" ]; then
  echo "Virtual environment setup failed. Please install Python venv support and try again."
  exit 1
fi

"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PIP3" install -r requirements-dev.txt

if [ ! -f ".env" ]; then
  cp .env.example .env
fi

exec "$VENV_PYTHON" -m app.main "$@"
