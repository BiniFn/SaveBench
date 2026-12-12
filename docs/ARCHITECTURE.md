# Architecture

SaveBench has a local web interface, a Python service, and a separate desktop transfer companion.

```text
Browser
  └─ SaveBench UI ── local HTTP/API ── Python service
                                          ├─ GTA VI story-save editor
                                          ├─ GarlicSaves public queue status
                                          └─ starts GarlicTransfer for PS5 transfers
                                                ├─ local pairing, library, and archive preparation
                                                └─ configured remote worker for supported save operations
```

## Components

- `SaveBench-core/engine/` serves the UI and local API, validates requests, and runs local save-editing operations.
- `SaveBench-core/ui/` contains the browser interface and its local branding assets.
- `SaveBench-core/vendor/poc/` contains the PS5 Data Transfer pairing and source tools used by this build.
- `GarlicTransfer-upstream/` is the v0.4.26 companion source. It owns the console discovery, download/upload, local library, and transfer confirmation screens.
- `run-savebench.sh` and `run-garlictransfer.sh` are the source-tree launchers.

## ZIP handoff

When a user selects a ZIP, the browser posts its bytes to SaveBench’s loopback-only `open-zip` endpoint. The server validates the archive, stages a private local copy, and launches GarlicTransfer with that path. GarlicTransfer opens Upload and uses its existing archive importer. It does not upload automatically; the user reviews the title ID and destination account and confirms the operation in the companion.

## Network and save-data boundaries

SaveBench listens on loopback by default. The queue page reads public status data and displays the published reopening estimate; it does not submit save jobs or grant queue access. Save editing and ZIP preparation occur locally. When the user authorizes a remote worker operation, the transfer service receives the save data and account details required to perform it. Service access and rate limits are outside this repository.

See [Setup](SETUP.md) for data locations and first-run steps.
