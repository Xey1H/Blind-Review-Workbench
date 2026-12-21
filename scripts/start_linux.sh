#!/bin/bash
# Source checkout launcher for Linux. Installation is scoped to this checkout.
set -euo pipefail
cd "$(dirname "$0")/.."

pick_python() {
    if [ -n "${PYTHON:-}" ] && command -v "$PYTHON" >/dev/null 2>&1; then
        echo "$PYTHON"; return
    fi
    for cand in python3.11 python3.12 python3.13 python3; do
        if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" 2>/dev/null; then
            echo "$cand"; return
        fi
    done
    echo "Install Python 3.11+ (with python3-venv) or set PYTHON to its path." >&2
    exit 1
}

if [ ! -x .venv/bin/python ] || [ ! -f frontend/dist/index.html ] || [ "${1:-}" = "--setup" ]; then
    PY="$(pick_python)"
    command -v npm >/dev/null 2>&1 || { echo "Install Node.js 20+ and npm."; exit 1; }
    "$PY" -m venv .venv
    .venv/bin/python -m pip install -r backend/requirements.txt
    npm --prefix frontend ci
    npm --prefix frontend run build
    if [ "${2:-}" != "--skip-translation" ] && [ "${1:-}" != "--skip-translation" ]; then
        .venv/bin/python scripts/install_translation.py || echo "Offline translation is unavailable. Other features are ready."
    fi
fi
export BIOREVIEW_DATA="${BIOREVIEW_DATA:-$HOME/.local/share/BioReview/data}"
export PYTHONPATH="$PWD"
exec .venv/bin/python scripts/desktop.py
