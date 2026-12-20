# Architecture

SaveBench runs a local Material Design 3 web UI backed by a Python service and the GarlicTransfer v0.4.30 Electron companion.

```text
Browser (Material Design 3 UI)
  └─ SaveBench UI (savebench-m3.css, savebench-hub.js, body-code.js, app.js)
       └─ Loopback HTTP/API (127.0.0.1:7283, same-Origin POST guards)
            ├─ Save Garage v1.66.0 Core (engine/*.py)
            ├─ /api/sb/astraxo/*  → engine/sb_astraxo.py → engine/astraxo_compat/ + engine/contrib/ + engine/astraxo_data/
            ├─ /api/sb/transfer/* → engine/sb_transfer.py (ZIP preflight, title DB, readiness, library, errors, history, diagnostics)
            ├─ /api/garlic/stats  → engine/garlicstats.py (public queue countdown + service statistics)
            └─ /api/garlictransfer/{launch,open-zip} → GarlicTransfer-upstream/ (v0.4.30, SAVEBENCH_MANAGED=1)
```

## Isolation guarantees

- Astra XO modules live inside `engine/astraxo_compat/` (with `sgx`/`sgx163`/`sgx164` rewired to Save Garage v1.66.0's native modules) so native Save Garage files stay untouched.
- No Astra XO private Cloudflare Worker API, auto-updater/installer (`sgbridge`/`sginstall`), or non-GPL artwork is included.
- Redacted diagnostic exports strip paths, IPv4/IPv6 addresses, emails, account/console IDs, and worker keys, and never include save files.
- `SAVEBENCH_OPEN_ZIP` temp-ZIP deletion in GarlicTransfer only removes staged copies inside `garlic-transfer-inbox/`.
