<div align="center">
  <img src="savebench-mark.svg" width="84" height="84" alt="SaveBench mark">
  <h1>SaveBench</h1>
  <p><strong>Local PS5 save tools for macOS</strong></p>
  <p>Prepare saves locally, see the published free-queue estimate, and open supported ZIPs in the transfer app.</p>
</div>

[![Checks](https://github.com/BiniFn/SaveBench/actions/workflows/quality.yml/badge.svg)](https://github.com/BiniFn/SaveBench/actions/workflows/quality.yml)

SaveBench runs on your Mac. Its web interface is served locally; the general PS5 transfer workflow opens the included GarlicTransfer companion. SaveBench also includes an editor for supported GTA VI story saves.

The bundled editor core now follows the open-source Save Garage **1.63.1** release. This includes the Missions progress view, local VODKA save support, expanded character looks, a live 3D body preview, and the upstream fixes through the 1.63.1 hotfix. SaveBench keeps its own local-first branding, Mac setup, transfer handoff, queue countdown, and public service statistics.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage). SaveBench is an unofficial modified version of Save Garage, not the official Save Garage app, and is not made or supported by NotHGM.

## Quick start

Requirements:

- macOS
- Python 3.9 or newer
- For PS5 transfers: Node.js 18 or newer, npm, and Python 3.10 or newer
- An internet connection for first-run dependencies and any remote worker operations

Clone the repository and start SaveBench:

```sh
git clone https://github.com/BiniFn/SaveBench.git
cd SaveBench
./run-savebench.sh
```

Open [http://127.0.0.1:7283](http://127.0.0.1:7283). The first start creates a private Python environment and installs the editor dependencies. Keep Terminal open while you use the app; press **Control-C** there to stop it.

If port 7283 is already in use, start SaveBench on another local port:

```sh
./run-savebench.sh --port 7284
```

Then open `http://127.0.0.1:7284`.

## PS5 transfer setup

1. Open **PS5 transfer** in SaveBench and choose **Open a save ZIP in GarlicTransfer**.
2. The first launch installs GarlicTransfer’s locked dependencies. Allow a few minutes for this step.
3. In GarlicTransfer **Settings**, choose a save-storage folder and authorize its remote volunteer worker.
4. Keep the Mac and PS5 on the same home network. Start pairing in the app, then select **SaveBench Pairing** in the PS5’s Data Transfer screen.
5. Check the game ID and destination PSN user shown by GarlicTransfer before confirming an upload.

A jailbroken console is not required when the remote worker is available. Worker access and GarlicSaves free-tier limits still apply. Keep a backup before replacing console data.

The ZIP examples contain `sdimg_SAVEDATASARC0001` but no CUSA/PPSA title ID. Enter the ID for the exact game version; do not guess it. See [the full setup guide](docs/SETUP.md) for first-run steps and troubleshooting.

## What’s included

- **Free queue status:** shows GarlicSaves’ published reopening estimate, refreshed while the page is open. It does not change queue access or bypass service limits.
- **ZIP handoff:** opens a selected save archive in GarlicTransfer’s Upload page and prepares it locally for review.
- **PS5 transfer companion:** GarlicTransfer provides console discovery, downloads, a local save library, and uploads.
- **Local story-save editor:** supports the GTA VI story-save workflows included in this source tree.

## Project map

| Path | Purpose |
| --- | --- |
| `SaveBench-core/` | Local web server, browser interface, save editor, and Python tests |
| `GarlicTransfer-upstream/` | GarlicTransfer v0.4.26 source, Electron app, and Node tests |
| `run-savebench.sh` | Starts the local SaveBench server |
| `run-garlictransfer.sh` | Starts the transfer companion directly |
| `docs/SETUP.md` | Detailed Mac and PS5 setup instructions |
| `docs/ARCHITECTURE.md` | Local and remote processing boundaries |
| `docs/ROADMAP.md` | Planned usability work |

## Development checks

The repository’s checks workflow runs the focused Python regressions and the GarlicTransfer checks. To run them locally:

```sh
cd SaveBench-core
.venv/bin/python tests/test_garlicstats_159.py
.venv/bin/python tests/test_savebench_transfer.py
.venv/bin/python tests/test_pairing_156.py PairingSearch.test_the_search_arrived_and_was_answered
```

```sh
cd GarlicTransfer-upstream
npm ci
npm run check
node --test tests/*.test.cjs
```

See [Contributing](CONTRIBUTING.md) before changing the bundled upstream components. Copyright, license, and attribution notices remain with their source folders; see [Project notices](PROJECT-NOTICES.md).

## Data and network use

The local server binds to `127.0.0.1` by default. Save archives and editor data remain on the Mac unless you choose a remote worker operation. When used, remote processing sends the data needed for that operation to the configured service; queue availability and service limits are outside SaveBench’s control. Do not expose the local server to the public internet or share worker credentials.

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md) for the next usability priorities. They focus on making setup, save identification, transfer readiness, and support diagnostics easier to understand.
