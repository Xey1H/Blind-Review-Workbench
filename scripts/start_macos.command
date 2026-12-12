#!/bin/bash
# Source checkout launcher for macOS. Installation is scoped to this checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ] || [ ! -f frontend/dist/index.html ] || [ "${1:-}" = "--setup" ]; then
    PYTHON="${PYTHON:-python3.11}"
    command -v "$PYTHON" >/dev/null || { echo "Install Python 3.11 or set PYTHON to its path."; exit 1; }
    command -v npm >/dev/null || { echo "Install Node.js 22 or 24 and npm."; exit 1; }
    "$PYTHON" -m venv .venv
    .venv/bin/python -m pip install -r backend/requirements.txt
    npm --prefix frontend ci
    npm --prefix frontend run build
    .venv/bin/python scripts/install_translation.py || echo "Offline translation is unavailable. Other features are ready."
fi
export BIOREVIEW_DATA="${BIOREVIEW_DATA:-$HOME/Library/Application Support/BioReview/data}"
export PYTHONPATH="$PWD"
exec .venv/bin/python scripts/desktop.py
