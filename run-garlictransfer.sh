#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
GT_ROOT="$PROJECT_ROOT/GarlicTransfer-upstream"
PYTHON=$(command -v python3 || true)
NPM=$(command -v npm || true)

if [ -z "$PYTHON" ] || [ -z "$NPM" ]; then
  echo "GarlicTransfer needs Python 3.10+ and Node.js/npm. Install them, then launch it again." >&2
  exit 1
fi
if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "GarlicTransfer needs Python 3.10 or newer." >&2
  exit 1
fi

cd "$GT_ROOT"
if [ ! -x "$GT_ROOT/.venv/bin/python" ]; then
  "$PYTHON" -m venv "$GT_ROOT/.venv"
fi
if [ ! -f "$GT_ROOT/.venv/.requirements-installed" ]; then
  "$GT_ROOT/.venv/bin/python" -m pip install -r "$GT_ROOT/requirements.txt"
  touch "$GT_ROOT/.venv/.requirements-installed"
fi
if [ ! -x "$GT_ROOT/node_modules/.bin/electron" ]; then
  "$NPM" ci --no-audit --no-fund
fi

PATH="$GT_ROOT/.venv/bin:$PATH"
export PATH
exec "$NPM" start
