# Set up SaveBench on macOS

This guide covers the local app and its PS5 transfer companion. SaveBench is a local project checkout; it is not a hosted website.

## Requirements

For the SaveBench editor and queue page:

- macOS
- Python 3.9 or newer
- Internet access on first launch to install the Python packages

For PS5 transfers with GarlicTransfer:

- Node.js 18 or newer and npm
- Python 3.10 or newer
- Internet access for its first-run dependencies, device authorization, and remote worker operations
- Mac and PS5 on the same home network

## Install and start

```sh
git clone https://github.com/BiniFn/SaveBench.git
cd SaveBench
./run-savebench.sh
```

The launcher creates `SaveBench-core/.venv/` and installs the pinned project requirements when needed. Open `http://127.0.0.1:7283` if the browser does not open automatically. Keep the Terminal window open while using SaveBench; Control-C stops the server.

If another program uses port 7283, choose a different local port:

```sh
./run-savebench.sh --port 7284
```

SaveBench binds to `127.0.0.1` by default. Keep it on loopback unless you understand the network access settings and intentionally need another device to reach it.

## Prepare GarlicTransfer

1. In SaveBench, open **PS5 transfer** and select **Open a save ZIP in GarlicTransfer**.
2. The first launch creates GarlicTransfer’s Python environment and installs its locked Node dependencies. Wait for setup to finish.
3. Open GarlicTransfer **Settings** and choose a save-storage folder.
4. Authorize this installation for its remote volunteer worker. A jailbroken PS5 is not needed when this worker is available.
5. In SaveBench, click **Start pairing**. On the PS5, open **Settings → System → System Software → Data Transfer** and select **SaveBench Pairing**.
6. In GarlicTransfer’s Upload page, confirm the title ID, destination user, and selected save before uploading.

The example archives contain `sdimg_SAVEDATASARC0001` but do not include a CUSA/PPSA title ID. Use the ID for the exact game version and region. SaveBench does not infer a title ID when the archive does not provide one.

Worker access, service availability, and free-tier queue limits are controlled by the remote service. SaveBench shows the public reopening estimate; it cannot bypass those limits. Keep a separate backup before replacing console data.

## Where data goes

- SaveBench source-run data and temporary ZIP handoff files are stored under `SaveBench-core/data/`.
- The transfer companion stores settings and pairings in the current macOS user’s Application Support folder. The save-storage folder is selected in GarlicTransfer Settings.
- Selected save archives stay local while they are inspected and prepared. A remote worker operation sends the required save data and account information to the configured service.
- `.venv/`, `node_modules/`, runtime data, logs, and user saves are excluded from Git.

Do not commit saves, account IDs, pairing files, worker keys, or service credentials.

## Troubleshooting

### The browser page does not open

Open `http://127.0.0.1:7283` manually. If you selected another port, use that port instead. Keep the launcher’s Terminal window running.

### GarlicTransfer does not start

Check that `node --version` is 18 or newer and `python3 --version` is 3.10 or newer. Then launch it directly with `./run-garlictransfer.sh` and read the error in Terminal. The first run needs internet access to install dependencies.

### The PS5 cannot see SaveBench Pairing

Start pairing in SaveBench before opening the PS5’s Data Transfer screen. Check that both devices are on the same home network and that the Mac firewall allows the local pairing listener. Guest Wi-Fi and client isolation can prevent discovery.

### A ZIP has no title ID

Enter the exact CUSA/PPSA ID shown by the game version you are transferring. The save archive alone does not provide it; do not guess.

### The free queue is closed

Open **Free queue** in SaveBench for the published estimate. The status can change, and the estimate may not be exact. Reopening SaveBench will refresh it.
