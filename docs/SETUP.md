# Setup

## Requirements

- macOS, Windows, or Linux for the local server
- Python 3.9+ (Python 3.10+ for GarlicTransfer)
- Node.js and npm only when rebuilding the SaveBench UI or running GarlicTransfer

## Launch SaveBench

On macOS, double-click **SaveBench Start.app** in the project folder to launch SaveBench and open it in your browser. Double-click **SaveBench Stop.app** to stop the server started by the app. Keep both apps in the project folder alongside `run-savebench.sh` and `savebench_launcher.py`.

For Windows and Linux startup commands, see the [README quick start](../README.md#quick-start).

If you started SaveBench in Terminal, stop it there with Control-C. Launcher output is saved to `~/Library/Logs/SaveBench/server.log`.

```sh
./run-savebench.sh
```

Open `http://127.0.0.1:7283`. Pass `--port 7284` to bind to a different local port.

The checked-in React production files are served by the same Python process. To rebuild them from source during development, install Node.js and npm, then run `npm ci && npm run build` from `SaveBench-core/ui/`. A normal SaveBench launch does not need a Vite server.

## Launch GarlicTransfer v0.4.30

1. Open **Transfer** (`#transfer`) inside SaveBench.
2. Check **Readiness check** to verify Python, Node, ports (`1004`, `1005`, `1006`), writable storage, pairing, and worker auth.
3. Optionally drag a save `.zip` into **ZIP preflight** to inspect detected `PPSA`/`CUSA` title IDs, files, and missing `.bin` companions.
4. Click **Open in GarlicTransfer Upload** or **Open GarlicTransfer** (`SAVEBENCH_MANAGED=1` prevents upstream auto-updates from overwriting SaveBench's handoff patches).

## Velocity dashboard display

The dashboard can display available sections when another section fails to load. A warning lists unavailable sections. Reload the page to retry loading them. A dash in an overview metric indicates that no value was returned.

For an offline rendering check, run `node --test tests/test_velocity_dashboard_render.cjs` from `SaveBench-core/`.

## Data locations

- SaveBench local data & snapshots: `SaveBench-core/data/` (or `SAVEBENCH_DATA` env var), including `mysaves/` and `garlic-transfer-inbox/`.
- GarlicTransfer settings & history: `~/Library/Application Support/garlic-transfer/` on macOS.
