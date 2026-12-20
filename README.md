<div align="center">
  <img src="savebench-logo.png" width="360" alt="SaveBench logo">
  <h1>SaveBench</h1>
  <p><strong>Local PS5 save tools</strong></p>
  <p>Material Design 3 workspace merging Save Garage v1.66.0, Astra XO v2.1.14 tools, and GarlicTransfer v0.4.30.</p>
</div>

SaveBench runs locally at `127.0.0.1:7283`. It keeps SaveBench's own branding, clean Material 3 dark/light UI, local-first transfer handoff, live free-queue countdown, and public service statistics.

> SaveBench is an unofficial modified version of Save Garage, not the official Save Garage app, and is not made, checked, or supported by NotHGM or JazzBuzz.
>
> Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
>
> Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN

## [Releases](https://github.com/BiniFn/SaveBench/releases)

Check the releases page for published launcher downloads. The launchers run the local server from the SaveBench source folder and require Python 3.9 or newer and internet access on first launch.

- **macOS Apple silicon** uses the Apple silicon launcher archive for M-series Macs.
- **macOS Intel** uses the Intel launcher archive. Check Apple menu → About This Mac to identify your processor.
- **Windows** uses the Windows launcher archive. Open `SaveBench Start Windows.cmd` with Python's `py` launcher installed. Open `SaveBench Stop Windows.cmd` to stop it.
- **Linux** uses the Linux launcher archive. Run `bash "SaveBench Start Linux.sh"` from the project folder. Run `bash "SaveBench Stop Linux.sh"` to stop it.

Download the project source as well. Extract the launcher archive into the folder containing `run-savebench.sh` and `SaveBench-core`. On macOS, open **SaveBench Start.app** and use **SaveBench Stop.app** to stop its server. The stop launchers stop servers started by their corresponding start launchers. The launchers use the installed Python and are not compiled server binaries.

## Quick start

Run commands from the SaveBench project folder. The local server requires Python 3.9 or newer. The first launch installs Python dependencies.

### macOS

Double-click **SaveBench Start.app** to start the server and open your browser. Double-click **SaveBench Stop.app** to stop the server started by the app. Keep both apps in the project folder.

Alternatively, use Terminal

```sh
./run-savebench.sh
```

### Windows

Install Python with the Python launcher, then run these commands in PowerShell from the project folder

```powershell
Set-Location .\SaveBench-core
py -3 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe engine\main.py --open
```

For later launches, run the last command from `SaveBench-core`. The Finder apps are macOS-only.

### Linux

With Python 3 and its venv support installed, run

```sh
./run-savebench.sh
```

Open [http://127.0.0.1:7283](http://127.0.0.1:7283) if the browser does not open automatically. Use `--port 7284` with the server command if the default port is busy.

For terminal launches on any platform, press **Control-C** in the terminal to stop the server. Some platform-specific features may differ across operating systems.

## What’s included

- **Save Garage v1.66.0 core:** Story-save editor, Missions, 3D Wardrobe & Garage, Eye Colour, Safehouse Restore, NPC Clothes, Velocity hardening, Kerosene custom looks, pairing NIC filter, QR codes, 3D model cache, job pipeline/alerts, and 16 languages.
- **Astra XO v2.1.14 workbench (`#tools`):** Save & Vehicle Doctor, Inspect Save, My Saves library, Whiteshark Exploration Pack, 1010 mural guard, Shooting Range gold medals, Complete More, Time Machine / NG+, Game Modes, Scene Builder, Learn a Car by Plate, Mask Wheel, NPC IDs parser, multi-code share scanner, pure-Python QR SVG, Outfit Room headroom, `AXBODY1-` body codes + CC0 offline 3D figure, and wraps/stance/geometry/wear-proof tables. *(No private Cloudflare Worker API, auto-installer, or non-GPL images are included.)*
- **GarlicTransfer v0.4.30 hub (`#transfer`):** Upgraded desktop companion preserving SaveBench's ZIP handoff (with staging-dir deletion safety and `SAVEBENCH_MANAGED=1` update guard), plus local ZIP preflight, offline PS4/PS5 title lookup, transfer readiness checks, local library browser, transfer history & retry guidance, PS5 error code explainer, LAN discovery helper, and redacted diagnostic export.
- **Material Design 3 UI:** Clean minimal botanical lime palette (`savebench-m3.css`), dark & light themes, tonal surface containers, pill buttons/chips, and zero external font dependencies.

## Project map

| Path | Purpose |
| --- | --- |
| `SaveBench-core/` | Local server (`engine/`), Material 3 UI (`ui/`), static title DB (`static_titles/`), and tests |
| `GarlicTransfer-upstream/` | GarlicTransfer v0.4.30 companion source with SaveBench handoff patches |
| `run-savebench.sh` | Starts SaveBench locally |
| `run-garlictransfer.sh` | Starts GarlicTransfer directly |
| `docs/SETUP.md` | Setup instructions |
| `docs/ARCHITECTURE.md` | Architecture and privacy boundaries |

## Development checks

```sh
cd SaveBench-core
python3 -m unittest tests/test_garlicstats_159.py tests/test_savebench_transfer.py tests/test_brand_1601.py tests/test_sb_transfer.py tests/test_sb_astraxo.py tests/test_pairingnic_166.py
```

```sh
cd GarlicTransfer-upstream
node --test tests/device_auth.test.cjs
```

Copyright, license, and attribution notices remain with their source folders; see [PROJECT-NOTICES.md](PROJECT-NOTICES.md), `SaveBench-core/NOTICE`, and `SaveBench-core/NOTICE-ASTRAXO`.
