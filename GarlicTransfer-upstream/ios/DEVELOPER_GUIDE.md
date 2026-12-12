# iOS developer guide

This guide documents the upstream integration of [standalone v0.4.24 build 529](https://github.com/jxz4y/GarlicTransfer-iOS/releases/tag/v0.4.24). The [exact source](https://github.com/jxz4y/GarlicTransfer-iOS/tree/d9738731c1f228e86c7d63261a9b7993b25defca) is independent of the upstream validation build numbers. The published reference IPA SHA-256 is `e8607a18f591a62a207c23b82410633f52eb383a0ff1fef585693ac5992e7b3f`. The standalone [preparation run](https://github.com/jxz4y/GarlicTransfer-iOS/actions/runs/48408992453) provides the build and rehearsal evidence for that exact release.

## Source map

| Area | Entry point | Integration boundary |
| --- | --- | --- |
| App and lifecycle | [GarlicTransferApp.swift](App/GarlicTransferApp.swift), [WorkExecutionLease.swift](App/WorkExecutionLease.swift) | SwiftUI and a main-actor model coordinate approvals, operation lifetime and durable queue state. |
| Console | [NativePairing.swift](App/NativePairing.swift), [NativeDownload.swift](App/NativeDownload.swift), [NativeUpload.swift](App/NativeUpload.swift) | Preserve scoped peer identity, separate authenticated channels, cancellation and typed completion. |
| Worker and queue | [Worker.swift](Sources/GarlicCore/Worker.swift), [QueueProcessing.swift](Sources/GarlicCore/QueueProcessing.swift), [QueueResultCommit.swift](Sources/GarlicCore/QueueResultCommit.swift) | Keep accepted IDs and job tokens scoped to the account and installation. Never automatically replay uncertain submissions. Validate results before committing them. |
| Files | [DiskSaveIO.swift](Sources/GarlicCore/DiskSaveIO.swift), [SaveOwner.swift](Sources/GarlicCore/SaveOwner.swift), [PublicSaveLibrary.swift](App/PublicSaveLibrary.swift) | Original saves are distinct from staged and published copies. Preserve safe paths, checksums, ownership and atomic replacement. |
| Updates | [AppUpdateCheck.swift](Sources/GarlicCore/AppUpdateCheck.swift), [AppUpdatesView.swift](App/AppUpdatesView.swift) | Public updates verify Ed25519 release metadata before downloading and validating the IPA. Optional developer artifact reads still use the standalone repository. |
| Resources and tests | [Project configuration](project.yml), [core tests](Tests/GarlicCoreTests), [scripts](Scripts) | Keep the five locales, bundled legal copies and license notices in sync. |

Hosted jobs support compatible batches of up to 20 saves and a file-backed 1 GiB client archive limit. Archives above 80 MiB use 10 MiB upload chunks. Provider and device limits can be lower. Native uploads retain an 80 MiB per-image limit and a separate 512 MiB aggregate limit. Do not apply the hosted ceiling to native transfer or local helper data.

## Build from the iOS directory

On macOS with Xcode 26, XcodeGen and Python 3:

```sh
cd ios
swift test
python3 -m unittest discover -s Scripts -p 'test_*.py'
python3 Scripts/AuditLocalization.py
swift Scripts/GenerateAppIcon.swift
xcodegen generate
xcodebuild -project GarlicTransferIOS.xcodeproj -scheme GarlicTransferIOS \
  -configuration Release -sdk iphoneos -destination 'generic/platform=iOS' \
  CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY='' ARCHS=arm64 build
```

The [dedicated workflow](../.github/workflows/ios.yml) validates the legal copies, translations, core tests, compiled app, icon resources and unsigned arm64 IPA. It pins XcodeGen and builds the name-only personal helper from the pinned upstream source with the verified PS5 payload SDK. It retains the modified corresponding source in the helper artifact and bundles its GPL notice and manifest. The public release and the upstream build use separate artifact identities. Upstream validation takes the project version and computes the build as `529 + GITHUB_RUN_NUMBER`.

The workflow defaults the optional cover URL catalogue off. When enabled, pinned catalogue metadata and its notice are verified before bundling. Game cover images are fetched only by the app when enabled. They are not packaged by this workflow.

## Standalone distribution boundary

The upstream project sets `GARLIC_UPSTREAM_BUILD`, which disables in-app publishing permission checks and leaves the publishing controls unavailable. The existing standalone-signed update channel and public verification pins are preserved. The workflow is read-only with respect to repository contents and publishes only Actions artifacts. Standalone release preparation, promotion, signing and notification automation remain in the [standalone project](https://github.com/jxz4y/GarlicTransfer-iOS).

When testing this snapshot, distinguish Swift and package-validation evidence from device evidence. Test signing and installation with a compatible device and signer, and use disposable saves for console transfers. Verify the result in the game before deleting a backup. Device USB-C Ethernet, volunteer operation and local-helper firmware coverage require their own evidence. See [third-party notices](THIRD_PARTY_NOTICES.md) for the corresponding source and redistribution references.
