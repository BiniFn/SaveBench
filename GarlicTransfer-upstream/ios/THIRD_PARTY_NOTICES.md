# Third-party notices

GarlicTransfer iOS builds on open-source projects and uses the resources listed below. Their respective licenses and ownership remain unchanged.

## GarlicTransfer

GarlicTransfer by earthonion and contributors is licensed under GPL-3.0. The native implementation is adapted from the documented upstream protocol and API formats.

- [Upstream source](https://github.com/earthonion/GarlicTransfer)
- [Original icon](https://github.com/earthonion/GarlicTransfer/blob/dad7aa1d01efaa408ffa85910e44985a1c5a0b11/electron/icon.png)

The Classic Garlic source artwork is byte-identical to the icon at the pinned GPL-3.0 upstream revision. Branding permission must be confirmed with the upstream maintainer before distributing as an official project release.

## Alternate app artwork

Angel Garlic and Enhanced Garlic use artwork supplied by the iOS maintainer. Enhanced Garlic uses the unmodified supplied WebP as its source, with opaque PNG derivatives generated for iPhone and iPad. Confirm the artwork's origin, redistribution permission and any required attribution before public binary distribution. No new license or ownership is asserted here.

## Local PS5 helper

The bundled helper is pinned to upstream revision [dad7aa1d01efaa408ffa85910e44985a1c5a0b11](https://github.com/earthonion/GarlicTransfer/tree/dad7aa1d01efaa408ffa85910e44985a1c5a0b11/poc/local_worker). The build verifies its ELF SHA-256 and includes the upstream license and source notice. Release-candidate builds use a name-only source rebuild (`GarlicLocal.elf`) from the same revision via `Scripts/BuildRenamedLocalHelper.sh`. The CI helper artifact includes the complete corresponding modified source and generated SHA-256 manifest. The official volunteer worker is not modified by this rebuild.

Complete corresponding source and build instructions must remain available with public binary distribution.

## PlayStation title metadata

PS5 title names and offline ReRegion title and region metadata are derived from [PlayStation-Titles](https://github.com/andshrew/PlayStation-Titles), using the [pinned PS5 title data](https://github.com/andshrew/PlayStation-Titles/blob/ee0e9d8e712e4d2fc6358080a496f7bd51a93d31/Json/PS5_Titles.json). The MIT notice is bundled in [PlayStation-Titles-LICENSE.txt](App/Resources/PlayStation-Titles-LICENSE.txt).

Only known regional entries with shared concepts are bundled. Region labels describe broad PlayStation Store markets and do not guarantee availability in a particular country or save compatibility.

## Rajdhani fonts

The Rajdhani fonts are licensed under the SIL Open Font License. See the bundled [OFL-Rajdhani.txt](App/Resources/OFL-Rajdhani.txt).

## Optional game covers

The game-cover catalogue uses pinned [SharpEmu site metadata](https://github.com/sharpemu/sharpemu-site/tree/11a5671ee8fff5d3ab2b509796528f6c1bcfd393). The site code is MIT licensed. Game artwork belongs to its respective rights holders and is not licensed under the software's GPL.

Default builds include concept identifiers, game names and cover URLs, not artwork files. Covers use matching PlayStation Store concepts and explicit cover media roles, with title-matched catalogue URLs as a fallback.

Thumbnails can be disabled in Appearance. Builds can exclude the index with `ENABLE_GAME_COVER_INDEX=false`. Rights review remains outstanding for official upstream distribution.

## ReRegion

The metadata-only workflow is inspired by [m2k7m/re-region-web](https://github.com/m2k7m/re-region-web), licensed under MIT. The native implementation uses the existing bounded Swift PS5 SFO and workspace parser. It does not claim PS4 game-specific transformations or destination cryptographic re-keying.

Verified storefront overrides use exact PPSA product listings separately from the registered catalogue region. PPSA01547 appears on the [US PlayStation Store](https://store.playstation.com/en-us/product/EP1004-PPSA01547_00-GTAVISTANDARD001/) and [UK PlayStation Store](https://store.playstation.com/en-gb/product/EP1004-PPSA01547_00-GTAVISTANDARD001/) (checked December 6, 2026). These entries are not exhaustive and do not establish save compatibility.

## GarlicTransfer Enhanced

IPA validation and signing-app source generation are inspired by [GarlicTransfer Enhanced by Rival99900](https://github.com/Rival99900/GarlicTransferEnhanced/commit/21f6bf5156efd6779f7d1c189b55cd67f9b0b83b) and adapted for the standalone release workflow.

## Trademarks

Sony, PlayStation and PS5 are trademarks of their respective owners. GarlicTransfer iOS is an unofficial project.
