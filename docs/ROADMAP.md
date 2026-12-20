# Roadmap

These are proposed usability priorities, not delivery promises. Dates will be added only when a change is scoped and ready to ship.

## Next

| Priority | Improvement | User benefit |
| --- | --- | --- |
| 1 | First-run readiness check for Python, Node, port availability, writable storage, and worker setup | Shows the missing prerequisite and the fix before a transfer gets stuck. |
| 2 | Save ZIP preflight that lists detected files, title ID, account metadata, and missing fields | Makes it clear what the archive contains and what the user must provide before opening Upload. |
| 3 | Transfer status history with the last completed stage and safe retry guidance | Helps users recover from a closed queue or interrupted connection without guessing whether to repeat a step. |
| 4 | One-click diagnostic export with credentials, account IDs, and save contents removed | Makes useful bug reports possible without asking users to share sensitive files. |

## After those

- Package the macOS launch experience so normal use does not require a Terminal window, with signing and notarization handled before distribution.
- Add an optional notification when a published free-queue estimate approaches reopening; keep the estimate visibly approximate and let users turn alerts off.

## Scope rules

- Keep file inspection local unless the user starts a remote operation.
- Never include save files, worker keys, or account IDs in diagnostic exports.
- Keep the queue display tied to published status; do not invent availability predictions or promise to bypass service limits.
- Test each transfer change with a real supported workflow before marking it shipped.
