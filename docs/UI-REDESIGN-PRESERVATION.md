# SaveBench UI redesign preservation checklist

The React application in `SaveBench-core/ui/src/` owns the primary SaveBench interface. Each top-level tab renders a purpose-built React page, not an embedded copy of the former Save Garage UI. The original Save Garage page remains directly available at `/legacy.html` for detailed editor controls and feature interactions that have not yet been ported to React. The pages use the existing same-origin Python API and existing browser-local backup storage.

A checked item means the source, production build, or named smoke check confirms the route or integration exists. It does not mean every control was exercised with a PS5, a real save, or a GarlicTransfer desktop companion.

## New React interface

- [x] Responsive sidebar, SaveBench logo, Quick Action, breadcrumb header, top-level route hashes, and keyboard search (`/`, Cmd/Ctrl+K).
- [x] Overview with live local console, save, backup, provider, transfer-readiness, queue, and activity data; empty and unavailable states come from backend responses.
- [x] Custom Connect, GarlicSaves sign-in, Pair, Download, Edit index, and Send preparation pages. Core actions use the existing Save Garage API; Send preparation checks for a verified backup.
- [x] Custom Queue, Stats, Transfer, Workbench, Providers, Velocity, Help, Usage, Credits, Discord, and Local backups pages.
- [x] Workbench catalogue renders all records returned by `/api/sb/astraxo/features`, including uncategorized features; tools without a React action link to the existing full workbench.
- [x] Backups page uses the existing `savebench-local-library` IndexedDB database for import, search, sort, download, rename, and confirmed deletion.
- [x] Local music player uses shipped audio, with playback controls, seek, volume, shuffle/repeat, and minimized mode. Live browser state reported the track as playing.
- [x] React display preferences keep existing theme, text-size, palette, color-accessibility, and language storage keys.
- [x] Existing `#doctor`, `#saves`, and `#wdx=` links route to Workbench; `#connect`, `#signin`, `#pair`, `#download`, `#edit`, `#send`, and service hashes map to their custom pages.

## Features retained in Save Garage compatibility workspace

- [x] Detailed save editing panels, local save workflows, editor mutations, save and undo, autosave, import/export, history and recovery, and final upload/confirmation remain in the original Save Garage page at `/legacy.html`.
- [x] Full Astra XO modules and any workbench tools without a dedicated React action remain reachable at `/legacy.html#tools`.
- [x] GarlicTransfer handoff remains an existing backend/desktop companion action; the React Transfer page covers the local readiness, ZIP, and status paths exposed by the current APIs.
- [x] Existing provider isolation, Save Garage API validation, Host/Origin checks, desktop token behavior, and same-origin request policy remain in the Python service.
- [x] Shipped Save Garage languages and the original feature modules remain in the repository. The React shell loads existing same-origin translation JSON files.

## Known migration boundaries

- [ ] The React Edit route is a custom session summary and feature index; individual edit controls remain in the full Save Garage compatibility page.
- [ ] The React Workbench route shows a live catalogue and sends tools without custom React actions to the full Save Garage workbench.
- [ ] The final save upload and its account/delete/recovery confirmation are not reimplemented in React. Use the full Send back workflow in `/legacy.html` after React Send preparation.
- [ ] The Electron GarlicTransfer companion cannot run on Android Termux. Phone users use local ZIP import/export and preflight in SaveBench instead.
- [ ] Termux PS5 pairing and send-back use alternate ports and remain experimental until exercised with Android and a PS5.

## Packaging and verification

- [x] Vite produces static files under `ui/dist/`; the Python server serves the build on the existing local port. No Vite process is required at normal runtime.
- [x] The main UI and local audio files load from the Python server; the preview returned HTTP 200 for `/`, `/api/state`, `/api/sb/info`, and `/local-audio/flower.mp3`.
- [x] TypeScript, ESLint, and Vite production build pass after the custom pages were integrated.
- [x] A live browser opened the custom GarlicSaves workflow and Providers page. The local music component reported playback.
- [ ] All route interactions, accessibility settings, and detailed compatibility workflows have not been individually browser-tested.
- [ ] No physical PS5, Android Termux device, or GarlicTransfer companion launch was available for end-to-end hardware verification.

See the root README and `docs/SETUP.md` for launch instructions. The Termux limitations and package setup are documented in the root README.
