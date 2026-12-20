# SaveBench core

SaveBench 2.0.0 core service and browser interface, rebased onto Save Garage `1.66.0` with Astra XO `2.1.14` workbench modules and GarlicTransfer `0.4.30` companion integration.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage). SaveBench is an unofficial modified version of Save Garage, not the official Save Garage app, and is not made or supported by NotHGM.

Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN. This is a modified build incorporating Astra XO parts, not the official Astra XO app.

Keep [LICENSE](LICENSE), [NOTICE](NOTICE), [NOTICE-ASTRAXO](NOTICE-ASTRAXO), and [CREDITS.md](CREDITS.md) with this source; all upstream attributions and additional GPL-3.0 section 7 terms remain in force.

## Components

- **Core baseline:** Save Garage `1.66.0` (`engine/app.py` keeps `VERSION = '1.66.0'` and exposes `SAVEBENCH_VERSION = '2.0.0'`). All v1.66.0 features remain enabled (`assetcache`, `velocity`, `charlooks_customs`, `restoreSafehouse`, `npcWear`, `eyeColour`, `recover-preview`, `slotclash-164`, `noshow-164`).
- **Astra XO port:** `2.1.14` workbench routes via `/api/sb/astraxo/*` and the optional `DT_EXPECT_SHA256` upload integrity guard in `vendor/poc/dt_source.py`.
- **GarlicTransfer companion:** `0.4.30` desktop launcher and ZIP handoff (`/api/garlictransfer/launch`, `/api/garlictransfer/open-zip` with `SAVEBENCH_MANAGED=1`), plus the `DeadlineReader` full-deadline fix in `vendor/poc/dt_pair.py` (retaining v1.66.0's `_advertisable()` NIC filter).
- **Static title tables:** `andshrew/PlayStation-Titles` (MIT) in `static_titles/`.
- **Dual Provider System (`engine/sb_providers.py`):** Unified GarlicSaves + Velocity routing aligned with Astra XO's split: `velocityTransferKeys` defaults to `true` (Velocity handles PS5 pairing, download/refresh, and upload transfer keys via `pairing-keys`, sending only handshake values, local IPv4, and optional `host_id`), while `velocityCryptEnabled` defaults to `false` (GarlicSaves handles save encryption, decryption, and resigning by default; Velocity save crypt stays optional). Supports `garlic_only`, `velocity_only`, and `auto` modes, ephemeral loopback `VelocityPairingOracle` port binding, `OracleRelay` wiring, capability/sidecar matrix, unified `Retry-After` cooldown clearing, pre-acceptance-only failover, idempotency deduplication, cooperative cancellation, local queueing, restart reconciliation, and a dedicated **Providers** dashboard.

## Service Responsibilities

| Service | Responsibility |
|---|---|
| **Velocity** | PS5 transfer keys (`pairing-keys`: pairing, download/refresh, upload handshake only; never save files) and transfer-related diagnostics (discovery, pairing state, SaveMgr status/backups). Optional save crypt is off by default (`velocityCryptEnabled: false`). |
| **GarlicSaves** | Save encryption, decryption, and resigning by default (plus fallback transfer keys when Velocity transfer keys are disabled or unavailable in `auto` mode). |
| **Astra XO** | Save editing interface (Save Doctor, Inventory Inspector, Time Machine, Scene Builder, Game Modes, workbench tools) |
| **GarlicTransfer** | Separate desktop PS5 transfer companion |

## SaveBench API routes

All `/api/sb/*` routes and GarlicTransfer handoff routes are documented in [docs/API.md](docs/API.md):

- `GET /api/sb/info`
- `GET/POST/DELETE /api/sb/providers/*`
- `GET/POST/DELETE /api/sb/velocity/*`
- `GET/POST /api/sb/transfer/*`
- `GET/POST /api/sb/diagnostics/export`
- `GET/POST /api/sb/astraxo/*`
- `POST /api/garlictransfer/launch`
- `POST /api/garlictransfer/open-zip`

POST and DELETE requests to `/api/sb/*` and `/api/garlictransfer/*` require a loopback client and an exact same-`Host` `http://` `Origin` header.

## Configuration

- `SAVEBENCH_DATA`: overrides the runtime data directory (checked before `SAVEGARAGE_DATA`).
- `DT_EXPECT_SHA256`: optional JSON map of PS5 path to expected SHA-256 hex checked by `vendor/poc/dt_source.py` before streaming payloads. Unset by default.
- `SAVEBENCH_MANAGED=1`: set automatically when launching `GarlicTransfer-upstream`.
