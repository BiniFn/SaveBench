# GarlicTransfer for iOS

GarlicTransfer for iPhone and iPad is a native SwiftUI client for PS5 Data Transfer and authorized GarlicSaves processing. This source snapshot follows [the initial upstream iOS contribution](https://github.com/earthonion/GarlicTransfer/pull/70) and is synchronized with [standalone v0.4.24 build 529](https://github.com/jxz4y/GarlicTransfer-iOS/releases/tag/v0.4.24), source [`d973873`](https://github.com/jxz4y/GarlicTransfer-iOS/commit/d9738731c1f228e86c7d63261a9b7993b25defca).

- **Requirements.** iOS or iPadOS 17 or later, Local Network access, and a compatible PS5 on the same network. Hosted processing or key derivation requires an authorized GarlicSaves installation.
- **Save workflows.** Pair and download original saves, use eligible hosted batches for decrypt, encrypt and resign, and review title and account before restoring. Keep independent backups and verify results in the game. Upload can overwrite console data.
- **Experiments.** The personal local helper, local Oracle, Volunteer Worker and ReRegion have separate requirements. A successful build does not establish support for a console firmware, game or signer. Use the standalone documentation for the applicable experimental limits.
- **Distribution.** [Standalone releases](https://github.com/jxz4y/GarlicTransfer-iOS/releases) remain the public iOS distribution and signed update channel. The [upstream iOS workflow](../.github/workflows/ios.yml) builds an unsigned development IPA for validation. It has no publishing job. The iOS project retains the existing `dev.garlictransfer.ios` bundle identifier. An independently distributed fork should choose its own identity and update trust configuration.

For source layout, build instructions, safety invariants and test coverage, see the [developer guide](DEVELOPER_GUIDE.md). For data handling and security reporting, see [privacy](PRIVACY.md), [terms](TERMS.md) and [security](SECURITY.md).

GarlicTransfer is developed by earthonion and contributors. The iOS implementation was contributed by jxz4y. The app, bundled data and helper preserve their original license notices. See [GPL-3.0](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).
