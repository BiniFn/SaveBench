# Contributing

Keep changes focused on a specific user problem and preserve the bundled components’ license and attribution notices.

## Before opening a change

1. Follow [the setup guide](docs/SETUP.md).
2. Run the focused Python tests for the component you changed.
3. For GarlicTransfer changes, run `npm run check` and `node --test tests/*.test.cjs` from `GarlicTransfer-upstream/`.
4. Do not include save archives, console identifiers, worker keys, or local runtime data in a patch or issue.

Changes to pairing, account selection, archive handling, or uploads should include a regression test. UI text should explain the next action without implying that a queue estimate or remote worker is guaranteed.

See [Project notices](PROJECT-NOTICES.md) before redistributing code or assets.
