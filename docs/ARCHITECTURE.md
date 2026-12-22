# Architecture

SaveBench runs a local React/TypeScript workspace shell backed by the existing Python service and the GarlicTransfer v0.4.30 Electron companion. Vite builds the shell into static files; the Python server serves those files on the existing same-origin loopback port.

```text
Browser (React + TypeScript pages, built from ui/src/ into ui/dist/)
  ├─ Overview, PS5 workflow, editor index, Queue, Stats, Transfer, Workbench, Providers, Velocity, Help, Usage, Credits, Discord, and Backups pages
  ├─ Explicit full Save Garage compatibility workspace (/legacy.html) for detailed editor and other not-yet-migrated controls
  └─ Loopback HTTP/API (127.0.0.1:7283, existing same-origin request guards)
       ├─ Save Garage v1.67.0 Core (engine/*.py)
       ├─ /api/sb/providers/* → engine/sb_providers.py (dual-provider mode, failover, capability matrix, queue, restart recovery)
       ├─ /api/sb/velocity/*  → engine/sb_velocity.py (console discovery, stale detection, pairing, accounts, backups, payloads)
       ├─ /api/sb/astraxo/*   → engine/sb_astraxo.py → engine/astraxo_compat/ + engine/contrib/ + engine/astraxo_data/
       ├─ /api/sb/transfer/*  → engine/sb_transfer.py (ZIP preflight, title DB, readiness, library, errors, history, diagnostics)
       ├─ /api/garlic/stats   → engine/garlicstats.py (public queue countdown + service statistics)
       └─ /api/garlictransfer/{launch,open-zip} → GarlicTransfer-upstream/ (v0.4.30, SAVEBENCH_MANAGED=1)
```

## Service responsibilities

| Service | Responsibility |
|---|---|
| **Velocity** | PS5 transfer keys (`pairing-keys`: pairing, download/refresh, upload handshake only; never save files) and save decrypt/encrypt/resign fallback through Save Garage `engine/velocity.py`. |
| **GarlicSaves** | Primary save encryption, decryption, and resigning provider in Automatic mode. |
| **Astra XO** | Save editing interface (Save Doctor, Inventory Inspector, Time Machine, Scene Builder, Game Modes) |
| **GarlicTransfer** | Separate PS5 transfer desktop companion |

## Isolation guarantees

- `sb_providers.py` defaults to Automatic mode with GarlicSaves primary and Velocity as its save crypt fallback when busy or unavailable. Confirmed Priority accounts stay on GarlicSaves; unknown Priority status may use Velocity during a closed free queue, matching Save Garage 1.67.0. PS5 transfer keys use `VelocityPairingOracle` (ephemeral loopback port, `OracleRelay`, `dt_pair`) without sending save files.
- `sb_providers.py` persists provider settings, health, queue, failover history, and redacted activity logs in `<DATA>/providers/` (mode `0600`), fires `on_clear_cooldowns` to clear `FailoverGarlic`/`OracleRelay` cooldowns together, prevents `velocity -> garlic -> velocity` fallback loops, and never switches providers mid-job after acceptance.
- Provider-specific sidecars (`chives.dat` for GarlicSaves, `PS5IMAGE` + `chives.json` + `ZIP_STORED` for Velocity) are checked explicitly before failover; incompatible outputs are never treated as interchangeable.
- `sb_velocity.py` enforces `_NoRedirect`, response size caps, ELF magic + `SHA256SUMS` verification, `Retry-After` parsing, stale-console tracking, duplicate-job prevention, honest `probe()` health (404/405 report `unknown`, not `available`), and explicit `hardwareVerified` flags (never fabricated).

- Astra XO modules live inside `engine/astraxo_compat/` (with `sgx`/`sgx163`/`sgx164` rewired to Save Garage v1.67.0's native modules) so native Save Garage files stay untouched.
- No Astra XO private Cloudflare Worker API, auto-updater/installer (`sgbridge`/`sginstall`), or non-GPL artwork is included.
- Redacted diagnostic exports strip paths, IPv4/IPv6 addresses, emails, account/console IDs, and worker keys, and never include save files.
- `SAVEBENCH_OPEN_ZIP` temp-ZIP deletion in GarlicTransfer only removes staged copies inside `garlic-transfer-inbox/`.

## Frontend ownership and compatibility

The React app owns the `/`, `/app/`, and hash-routed primary interface. Its pages call only same-origin Python endpoints and the local IndexedDB backup library. The full Save Garage document remains separately reachable at `/legacy.html` for editor panels and feature workflows that have not yet been migrated. It is not embedded in or used as the primary rendering surface of any React route. The React Send page prepares and checks a send; the complete upload and recovery confirmation continue in the compatibility workflow.

The player uses audio files already shipped in `ui/local-audio/`; it does not add a remote media service. Theme, color, text-size, and language choices remain in browser storage using the existing Save Garage preference keys.
