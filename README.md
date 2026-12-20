<div align="center">
  <img src="savebench-mark.svg" width="84" height="84" alt="SaveBench mark">
  <h1>SaveBench</h1>
  <p><strong>Local PS5 save tools for macOS</strong></p>
  <p>Material Design 3 workspace merging Save Garage v1.66.0, Astra XO v2.1.14 tools, and GarlicTransfer v0.4.30.</p>
</div>

SaveBench runs locally on your Mac (`127.0.0.1:7283`). It keeps SaveBench's own branding, clean Material 3 dark/light UI, local-first transfer handoff, live free-queue countdown, and public service statistics.

> SaveBench is an unofficial modified version of Save Garage, not the official Save Garage app, and is not made, checked, or supported by NotHGM or JazzBuzz.
>
> Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
>
> Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN

## Quick start

```sh
./run-savebench.sh
```

Open [http://127.0.0.1:7283](http://127.0.0.1:7283). Use `--port 7284` if port 7283 is busy.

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
