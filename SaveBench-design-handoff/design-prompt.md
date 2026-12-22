# SaveBench 2.0 — Complete UI Transformation, New Branding & GitHub Deployment

## ROLE
Act as a senior software architect, frontend engineer, backend engineer, UI/UX designer and software tester.

You are working on my existing project:
GitHub: https://github.com/BiniFn/SaveBench
UI Library: https://ui.shadcn.com/

Your mission is to completely transform SaveBench's existing interface into a premium, modern desktop experience inspired by the attached reference screenshot.

This is a complete UI redesign, not a new application. The most important requirement is that every existing SaveBench feature, integration, workflow and backend capability must continue working after the redesign. Do not sacrifice functionality for appearance.

## PHASE 1 — UNDERSTAND THE ENTIRE PROJECT
Before writing or changing code, inspect the entire repository. Read and understand README.md, SaveBench-core/README.md, docs/ARCHITECTURE.md, docs/SETUP.md, SaveBench-core/docs/API.md, PROJECT-NOTICES.md, existing frontend HTML/CSS/JavaScript, Python backend and API handlers, GarlicTransfer integration, Save Garage core, Astra XO modules, Velocity integration, provider management, existing tests and build scripts.

Repository structure includes SaveBench-core/engine/ (Python backend and application logic), SaveBench-core/ui/ (frontend and assets), SaveBench-core/tests/, SaveBench-core/static_titles/, GarlicTransfer-upstream/, run-savebench.sh and run-garlictransfer.sh.

Inspect every current page, navigation route, component, API interaction and feature. Create a comprehensive feature-preservation checklist before starting. Inspect current Git state before anything else. Never discard existing uncommitted work.

## PHASE 2 — COMPLETE UI REDESIGN
Use the attached dashboard screenshot as the primary visual reference. Recreate its layout and visual hierarchy adapted to SaveBench.

A minimal, premium, dark desktop interface with a persistent left sidebar, branding at the top, prominent Quick Action button, organized navigation categories, clean top header, spacious content, minimalist cards, thin borders, subtle separators, consistent typography, aligned icons, subtle transitions, hover and active states, charts and information panels.

Use deep charcoal and near-black surfaces, subtle gray borders, clean white typography and restrained accents. Keep a sophisticated dedicated PlayStation save-management identity.

Dashboard cards may include PS5 Connection, Pairing Status, Current Save, Backup Status, Provider Health and Transfer Readiness. Include a larger section for real activity, jobs, queue information or service statistics. Quick Actions should connect to existing functionality: Connect PS5, Pair Console, Download Saves, Open Save Editor, Open Tools, Open Transfer Hub and View Providers. All actions must work. Never invent statistics, connection states or service information. Show appropriate empty or unavailable states.

## PHASE 3 — USE SHADCN/UI PROPERLY
Official docs https://ui.shadcn.com/docs

Current frontend is vanilla HTML/CSS/JavaScript. Migrate carefully using React, TypeScript, Vite, Tailwind CSS, shadcn/ui and Lucide React. Keep the existing Python backend.

Use actual shadcn/ui components and follow official installation guidelines. Use Sidebar, Button, Button Group, Card, Badge, Breadcrumb, Tabs, Dialog, Alert Dialog, Dropdown Menu, Context Menu, Command, Popover, Tooltip, Data Table, Select, Input, Checkbox, Switch, Separator, Sheet, Skeleton, Progress, Empty State and Toast notifications where appropriate. Create reusable components and a consistent customized design system.

Compile static production assets served by the existing Python server. No separate Vite development server is required at runtime. Preserve startup, desktop launchers, port handling and packaging. No remote backend or external hosting dependency.

## PHASE 4 — NEW SAVEBENCH BRANDING
Use the supplied Glossy Futuristic Ring Logo as the official logo. Preserve its shape, monochrome white/silver aesthetic and glossy appearance. Do not recreate it with CSS or replace it with a Lucide icon. Copy the actual image to project assets, keep the original unmodified source, make optimized resolutions, carefully remove black background where appropriate while preserving glow and edges, and keep it recognizable at small sizes. Integrate sidebar branding, header where appropriate, favicon, application icon, desktop branding where supported and other existing brand locations. Avoid competing logos.

## PHASE 5 — PRESERVE ALL EXISTING FEATURES
A. Save Garage core: PS5 connection, GarlicSaves authentication, console pairing, save downloading, story-save management, save editing, mission and progression management, 3D wardrobe and garage, Eye Colour, Safehouse Restore, NPC clothing, custom looks, backups and recovery, history, QR, 3D model caching, background jobs and notifications, supported languages and all other discovered capabilities.

B. Astra XO Workbench: Save & Vehicle Doctor, Inspect Save, My Saves, Exploration, Completion, Time Machine / NG+, Game Modes, Scene Builder, Learn a Car by Plate, Mask Wheel, NPC ID parser, share-code scanning, QR generation, Outfit Room, body codes, offline 3D figure, vehicle wraps, stance and geometry tables, wear-proof tables. Keep tools accessible through redesigned navigation.

C. GarlicTransfer: preserve ZIP handoff, local ZIP preflight, PS4/PS5 title lookup, transfer readiness, local library, history, retry guidance, PS5 error-code explanations, LAN discovery, redacted diagnostics, desktop launching, staging-directory deletion safeguards and SaveBench-managed update protections. Preserve communication with the separate companion.

D. Provider system: GarlicSaves, Velocity, selection, capability checks, automatic failover, queues, retries, cooldowns, health, restart recovery, activity history, cancellation. Preserve provider separation and existing cryptographic handling rules. Velocity's transfer-key responsibilities and GarlicSaves' save-crypt responsibilities must remain consistent.

E. Dashboards: main dashboard, Queue, Stats, Transfer, Tools, Providers, Velocity, Help, Usage, Credits, Discord. Preserve connection, authentication, pairing, download, editing and sending, keyboard shortcuts, hash navigation, search and deep links.

F. Appearance and accessibility: dark/light themes, display preferences, colour accessibility, high contrast, text size, language selection and localization.

## PHASE 6 — FRONTEND/BACKEND INTEGRATION
Keep Python backend and API contracts. Read API documentation first. Existing endpoints include /api/state, /api/sb/info, /api/sb/providers/*, /api/sb/velocity/*, /api/sb/transfer/*, /api/sb/astraxo/*, /api/garlictransfer/launch and /api/garlictransfer/open-zip, plus Save Garage endpoints.

Preserve request/response formats, authentication and sessions, state, live jobs, loading/progress, error handling, file uploads/downloads, ZIP processing, cancellation, backups and restore. Use a typed frontend API layer and same-origin requests to the local server. Preserve request validation, Host and Origin checks and desktop session-token authentication. No unnecessary CORS or remote backend.

## PHASE 7 — SAFE MIGRATION STRATEGY
Audit all frontend routes and interactions. Document and map features to React components. Build shell/sidebar, establish compatibility layer, migrate views, replace styling consistently, verify each feature and remove obsolete UI only after replacement is verified. Avoid React and legacy code controlling the same DOM. Explicitly integrate retained modules where necessary. Do not hide unfinished features, disable controls or silently remove functionality. The design must be consistent throughout the application.

## PHASE 8 — SECURITY AND PRIVACY
Preserve local binding, loopback restrictions, same-origin protections, desktop token authentication, save-data handling, diagnostic redaction, provider isolation and notices/credits/licenses. No telemetry, analytics or new external services receiving personal saves. Do not expose passwords, keys, account IDs or console identifiers. Document and test unavoidable backend changes.

## PHASE 9 — RESPONSIVE DESIGN AND QUALITY
Prioritize macOS desktop, preserve Windows/Linux. Sidebar and cards should resize, tables and dialogs remain usable, long names fit, 3D views retain space, keyboard focus is visible, tooltips useful, buttons show disabled/loading states. Avoid excessive animation, gradients and glass effects.

## PHASE 10 — TEST EVERYTHING
Establish baseline existing tests before changes. Run documented checks:
From SaveBench-core:
python3 -m unittest tests/test_garlicstats_159.py tests/test_savebench_transfer.py tests/test_brand_1601.py tests/test_sb_transfer.py tests/test_sb_astraxo.py tests/test_pairingnic_166.py
node --test tests/test_velocity_dashboard_render.cjs

From GarlicTransfer-upstream:
node --test tests/device_auth.test.cjs

Run relevant existing unit tests, frontend type checking, lint, production build, browser interaction tests and existing security tests. Verify navigation, dashboard actions, console/pairing states, save loading/editing, operations, backups, providers/failover, queue, Transfer Hub, ZIP preflight, companion launch, Astra XO tools, themes, localization, accessibility and desktop startup/shutdown. Use mocks/fixtures for hardware-dependent workflows. Never use destructive actions on real saves. Do not claim hardware works without testing it.

## PHASE 11 — BUILD AND PACKAGING
Preserve macOS Start.app and Stop.app, Windows startup/stop scripts, Linux scripts, Python startup, port handling and data directories. Include production frontend assets in packages. Verify fonts, icons, images, JS and CSS load. Preserve install/update workflows.

## PHASE 12 — GITHUB COMMIT AND PUSH
After complete implementation and verification, push to https://github.com/BiniFn/SaveBench. Check branch, remote and complete working tree, fetch latest remote, preserve unrelated user changes, review diff and exclude credentials/private files/generated development artifacts. Stage redesign files, commit with descriptive message (suggested Redesign SaveBench UI with shadcn/ui and new branding), push to appropriate existing branch and verify remote commit hash. Never force push, delete unrelated branches, reset, run destructive cleanup, overwrite unrelated commits or commit secrets. Safely reconcile divergence. Report authentication/permission blockers honestly.

## PHASE 13 — FINAL REPORT
Report redesigned pages, components, navigation and design system; logo, icons and favicon; preserved integrations and gaps; architecture, shadcn components, backend compatibility and packaging; tests/build results, errors fixed and unverified behavior; commit message/hash, branch, push status and repository link.

Deliver the complete redesigned application. Prioritize functionality/data integrity, backend compatibility, full UI redesign, branding, testing and GitHub deployment. Inspect, plan, implement, test, fix, commit and push.
