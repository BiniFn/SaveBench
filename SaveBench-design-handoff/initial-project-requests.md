# Earlier project requests

I want you to update the SaveBench project (https://github.com/BiniFn/SaveBench) so it is built on the latest version of Save Garage (https://github.com/NotHGM/save-garage), and then fix the "can't connect" error that appears on PS5 when the user clicks "Use PS5." I also want a mobile version of the tool that runs in Termux on Android.

Work on the repository's existing code and preserve its current behavior, structure, and file layout wherever the update does not require changing them. Pull in the latest Save Garage code and resolve any API, dependency, or module changes it introduces so SaveBench uses that version correctly. Do not rewrite unrelated parts of the project.

For the connection fix, trace the full path from the "Use PS5" button through the connection logic to the point where the "can't connect" error is raised. Identify the root cause, such as a changed endpoint, an outdated protocol or handshake, a port or address mismatch, a missing permission, or a Save Garage API change, and fix it at that source. Explain the cause in plain terms, and make sure the fix is verified against the updated Save Garage code rather than guessed.

For the Termux version, make the tool run in Termux on Android with the packages and setup steps needed there. Keep it as close as possible to the desktop version's features, and document the install and run steps in a short Termux-specific README section. Note any feature that cannot work on a phone and say what the substitute is.

Make no mistakes: check that the project installs and runs after the changes, test the PS5 connection path, and tell me exactly which files you changed and what each change does. If something cannot be verified in this environment, say so clearly instead of assuming it works.

## Follow-up

use the savegaradge `engine/velocity.py`, as the he Velocity service for save decryption and encryption. It can act as a fallback when GarlicSaves is busy; the latest release notes describe that fallback.
