#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

# Termux cannot bind the standard PS5 Data Transfer ports (<1024) without root.
# Save Garage announces the alternate discovery port and advertises the command port.
: "${SAVEBENCH_DATA_DIR:=$HOME/.local/share/savebench}"
export SAVEBENCH_DATA="${SAVEBENCH_DATA:-$SAVEBENCH_DATA_DIR}"
export SAVEGARAGE_DATA="$SAVEBENCH_DATA"
export SAVEGARAGE_HTTP=python
export SAVEGARAGE_NETIFS=1
export SAVEGARAGE_DT_PORT="${SAVEGARAGE_DT_PORT:-11004}"
export SAVEGARAGE_DT_DATA_PORT="${SAVEGARAGE_DT_DATA_PORT:-11005}"
export SAVEGARAGE_DT_DISCOVERY_PORT="${SAVEGARAGE_DT_DISCOVERY_PORT:-11006}"

if ! python3 -c 'import cryptography, psutil' >/dev/null 2>&1; then
  echo "Install the Termux Python modules first: pkg install python-cryptography python-psutil" >&2
  exit 1
fi

exec python3 "$PROJECT_ROOT/SaveBench-core/engine/main.py" \
  --no-browser --host 127.0.0.1 --port 7283 --allow 127.0.0.0/8 "$@"
