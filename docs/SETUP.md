# Setup

## Requirements

- macOS
- Python 3.9+ (Python 3.10+ for GarlicTransfer)
- Node.js 18+ and npm (for GarlicTransfer companion)

## Launch SaveBench

```sh
./run-savebench.sh
```

Open `http://127.0.0.1:7283`. Pass `--port 7284` to bind to a different local port.

## Launch GarlicTransfer v0.4.30

1. Open **Transfer** (`#transfer`) inside SaveBench.
2. Check **Readiness check** to verify Python, Node, ports (`1004`, `1005`, `1006`), writable storage, pairing, and worker auth.
3. Optionally drag a save `.zip` into **ZIP preflight** to inspect detected `PPSA`/`CUSA` title IDs, files, and missing `.bin` companions.
4. Click **Open in GarlicTransfer Upload** or **Open GarlicTransfer** (`SAVEBENCH_MANAGED=1` prevents upstream auto-updates from overwriting SaveBench's handoff patches).

## Data locations

- SaveBench local data & snapshots: `SaveBench-core/data/` (or `SAVEBENCH_DATA` env var), including `mysaves/` and `garlic-transfer-inbox/`.
- GarlicTransfer settings & history: `~/Library/Application Support/garlic-transfer/` on macOS.
