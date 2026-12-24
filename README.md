<div align="center">
  <img src="savebench-logo.png" width="360" alt="SaveBench logo">
  <h1>SaveBench v2.0</h1>
  <p><strong>Local PS5 save tools</strong></p>
  <p>Save workspace combining Save Garage v1.67.0, Astra XO v2.1.14 tools, GarlicTransfer v0.4.30, and the new React v2.0 workspace UI.</p>
</div>

SaveBench runs locally at `127.0.0.1:7292`. Its dark desktop workspace uses a React, TypeScript, Tailwind CSS, and shadcn/ui interface with purpose-built pages for the overview, PS5 workflow, providers, queue, transfer hub, workbench, help, credits, and other top-level tabs. The existing Python server serves the built frontend and same-origin APIs. Detailed Save Garage edit controls remain available from the clearly marked full compatibility workspace at `/legacy.html` while those tools are migrated. The app keeps local-first transfer handoff, live free-queue countdown, and public service statistics.

> **Work in progress:** Many features are still being updated and may not work yet. I'm actively updating them.

## Credits & links

The Credits page (`#credits`) lists the upstream projects and my socials and channels:

- Taplink (all links): https://taplink.cc/binifn
- Guns.lol: https://guns.lol/binifn
- Patreon: https://www.patreon.com/binifn
- Bini's Wacky Novels: https://bininovels.vercel.app/
- Anime YouTube: https://www.youtube.com/@binirx
- Coding YouTube: https://www.youtube.com/@binirbx
- Main YouTube: https://www.youtube.com/@BiniFn_Yt
- GitHub: https://github.com/BiniFn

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
- **Android / Termux** uses `run-savebench-termux.sh` — see the Android with Termux section below.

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

Open [http://127.0.0.1:7292](http://127.0.0.1:7292) if the browser does not open automatically. Use `--port 7293` with the server command if the default port is busy.

### Android with Termux

Install the current Termux app from [F-Droid](https://f-droid.org/packages/com.termux/) or the [official Termux GitHub releases](https://github.com/termux/termux-app/releases). Keep Termux and its add-ons from the same source. Enable the [Termux User Repository](https://github.com/termux-user-repository/tur) for its packaged `python-psutil`, then install the Python runtime modules from Termux packages (the native builds avoid pip compiling Android extensions):

```sh
pkg update && pkg upgrade
pkg install tur-repo
pkg install git python python-cryptography python-psutil
termux-setup-storage
git clone https://github.com/BiniFn/SaveBench.git
cd SaveBench
bash ./run-savebench-termux.sh
```

Leave the terminal running and open [http://127.0.0.1:7292](http://127.0.0.1:7292) in the phone's browser. Use Android's file picker or `~/storage/shared` to import and export saves. The launcher selects Python's HTTP shim, Android network-interface discovery, private app data under `~/.local/share/savebench`, and high Data Transfer ports that do not need root.

The Electron GarlicTransfer companion cannot run in Termux; use SaveBench's browser-based local file import/export for save files. Termux also does not provide the Linux Secret Service backend SaveBench requires for securely linking and retaining a GarlicSaves account, so that linked-account credential flow is unavailable; use the Velocity save encrypt/decrypt/resign service in Automatic Mode when GarlicSaves is busy or unavailable. Android cannot bind the PS5's standard privileged ports without root. The launcher announces alternate ports, but PS5 pairing and send-back on those ports are experimental because the PS5's search and data ports are fixed; they are not verified on Android hardware.

For terminal launches on any platform, press **Control-C** in the terminal to stop the server. Some platform-specific features may differ across operating systems.

## What’s included

- **Save Garage v1.67.0 core:** Story-save editor, Missions, 3D Wardrobe & Garage, Eye Colour, Safehouse Restore, NPC Clothes, multi-adapter PS5 pairing fix, Velocity closed-queue fallback, Kerosene custom looks, QR codes, 3D model cache, job pipeline/alerts, and 16 languages.
- **Astra XO v2.1.14 workbench (`#tools`):** Save & Vehicle Doctor, Inspect Save, My Saves library, Whiteshark Exploration Pack, 1010 mural guard, Shooting Range gold medals, Complete More, Time Machine / NG+, Game Modes, Scene Builder, Learn a Car by Plate, Mask Wheel, NPC IDs parser, multi-code share scanner, pure-Python QR SVG, Outfit Room headroom, `AXBODY1-` body codes + CC0 offline 3D figure, and wraps/stance/geometry/wear-proof tables. *(No private Cloudflare Worker API, auto-installer, or non-GPL images are included.)*
- **GarlicTransfer v0.4.30 hub (`#transfer`):** Upgraded desktop companion preserving SaveBench's ZIP handoff (with staging-dir deletion safety and `SAVEBENCH_MANAGED=1` update guard), plus local ZIP preflight, offline PS4/PS5 title lookup, transfer readiness checks, local library browser, transfer history & retry guidance, PS5 error code explainer, LAN discovery helper, and redacted diagnostic export.
- **SaveBench 2.0 UI:** Custom React pages for each primary tab, persistent navigation, a functional local audio player, live local service cards, quick actions, a Credits page with social links, and a same-origin compatibility workspace for detailed Save Garage editing. Existing light/dark, accessibility, text-size, and language preferences are available in the new shell.

## Project map

| Path | Purpose |
| --- | --- |
| `SaveBench-core/` | Local server (`engine/`), React shell and Save Garage UI (`ui/`), static title DB (`static_titles/`), and tests |
| `GarlicTransfer-upstream/` | GarlicTransfer v0.4.30 companion source with SaveBench handoff patches |
| `SaveBench-design-handoff.zip` | v2.0 UI design handoff assets |
| `run-savebench.sh` | Starts SaveBench locally |
| `run-savebench-termux.sh` | Starts SaveBench with Android/Termux settings |
| `run-garlictransfer.sh` | Starts GarlicTransfer directly |
| `docs/SETUP.md` | Setup instructions |
| `docs/ARCHITECTURE.md` | Architecture and privacy boundaries |

## Development checks

```sh
cd SaveBench-core
python3 -m unittest tests/test_garlicstats_159.py tests/test_savebench_transfer.py tests/test_brand_1601.py tests/test_sb_transfer.py tests/test_sb_astraxo.py tests/test_pairingnic_166.py
npm --prefix ui ci
npm --prefix ui run build
```

```sh
cd GarlicTransfer-upstream
node --test tests/device_auth.test.cjs
```

Copyright, license, and attribution notices remain with their source folders; see [PROJECT-NOTICES.md](PROJECT-NOTICES.md), `SaveBench-core/NOTICE`, and `SaveBench-core/NOTICE-ASTRAXO`.
