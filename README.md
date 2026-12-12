# SaveBench Local

SaveBench Local is a locally hosted macOS app with a GTA VI story-save editor, a live GarlicSaves free-queue countdown, and a launch page for GarlicTransfer v0.4.26.

## Start SaveBench

Install Python 3.9 or newer, open Terminal in this folder, and run:

```sh
./run-savebench.sh
```

Open <http://127.0.0.1:7283>. The first launch creates a private Python environment and installs the editor’s dependencies. Keep Terminal open while using the app; press Control-C there to stop it.

## PS5 transfers

Choose **PS5 transfer** in the app and click **Open a save ZIP in GarlicTransfer**. Pick one of your ZIP files; SaveBench starts GarlicTransfer on its Upload page and unpacks that ZIP locally. GarlicTransfer also includes console discovery, downloads, a local save library, and uploads. The first launch installs its locked Node.js and Python dependencies, so it needs internet access. Install Node.js 18 or newer and Python 3.10 or newer first.

For a console without a jailbreak, authorize GarlicTransfer to use its remote volunteer worker in the app’s Settings. GarlicSaves limits still apply. Keep the Mac and PS5 on the same home network and follow the transfer prompts. Uploading may replace console data, so keep a backup.

The provided ZIP formats contain `sdimg_SAVEDATASARC0001`; they do not contain a CUSA/PPSA game ID. Enter the correct ID for the game version and select the receiving PSN user before uploading. Do not guess the ID.

## Free queue countdown

Open **Free queue** to see GarlicSaves’ public queue status. The countdown uses the published reopening estimate, ticks locally once per second, and asks the existing status endpoint for a new snapshot every 30 seconds. The displayed time is approximate. During a short status outage, the last estimate remains visible for up to two minutes with its age marked. If GarlicSaves provides no estimate, the page says so instead of inventing one.

## Editor scope

The browser editor supports GTA VI story saves. Its edits run locally; GarlicSaves handles the cryptographic operations and account transfer requests that require its service. The GarlicTransfer companion is the general PS5 download/upload workflow.

## Project notices

Third-party source, artwork, copyright notices, and GPL-3.0 license files are retained in the project. Keep those notices with the app if you copy or redistribute it. GarlicTransfer’s v0.4.26 source and license are included in `GarlicTransfer-upstream/`.

