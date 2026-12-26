# PC Assistant v3.20

## Website voice only

The phone controls the selected PC website. It no longer creates, previews, uploads, or saves a local voice copy. Existing recordings remain untouched in the data folder and can be accessed through Files. The companion no longer starts the recording archive service. Authenticated legacy voice routes return HTTP 410. Startup and readiness no longer require an Opus encoder or desktop microphone enumeration.

The dedicated voice screen sends commands to the selected website control. It shows observed recording state rather than assuming a successful click. Animation follows measured speech levels when the website exposes an observable microphone stream. The meter observes the website's existing stream and sends only scalar levels. It does not create a second microphone capture or a MediaRecorder.

Native website pause and resume are preferred. Where available, an observed single microphone stream provides mute and unmute. Those controls are explicitly labelled as mute, because the website timer can continue. Finish, send, and cancel use discovered website controls. An unavailable cancel button stays disabled rather than guessing or submitting speech. Web Speech and cloned microphone pipelines may not expose usable levels or a controllable stream. Universal pause and cancellation cannot be guaranteed across websites.

Commands retain profile, document, activation epoch, and input-focus checks. Switching targets cannot send a pending command into another tab. Keyboard text remains scoped to the selected input. Multiple observed microphone streams disable synthetic mute controls because their ownership would be ambiguous.

## Attachments

The attachment panel always offers physical Up, Down, Enter, and Escape fallback. It can acquire desktop control before sending the pending key. Another device's control ownership is respected. A visible Take desktop control button and a keyboard-fallback choice are included.

Nested upload menus are deduplicated. Menu selection prefers the linked or focused menu, then a unique upload menu. Ambiguous candidates are not clicked. Phone or PC source selection persists through a bounded attachment navigation attempt. A trusted Enter re-arms the file picker interception for the selected target. This does not guarantee automatic detection on every website. Native arrows provide the explicit fallback.

## Upgrade

1. Stop the running companion terminal or scheduled task.
2. Replace the code in D:\PC-Assistant with this release. Preserve D:\PC-Assistant-Data and the existing virtual environment.
3. Run Start.ps1.
4. Reload the unpacked extension at chrome://extensions in each Chrome profile. Removing and reinstalling it is unnecessary.
5. Check that the relevant website is enabled in each profile, then reload every website tab before starting microphone capture.
6. Refresh the phone dashboard. Check /api/health or Test-Readiness.ps1 reports release 3.20.

Reloading website tabs matters because microphone observation is installed before the website requests its stream. Re-enabling a disabled site also requires reloading its tab.

## Verification and limits

Automated checks cover authenticated retirement of recording APIs, website command dispatch, target isolation, speech-meter animation, native microphone mute/resume, attachment fallback, nested menus, and responsive layout.

The real Chromium microphone test uses a local website and a fake microphone. It verifies nonzero levels, exact-track mute/resume, stale-generation rejection, and zero MediaRecorder constructions. Mobile browser checks use mocked transport at four viewport sizes.

Windows AudioRelay, signed-in ChatGPT/Gemini/WhatsApp, simultaneous real Chrome profiles, and a physical Android phone still require live acceptance. This release does not claim universal website compatibility or zero latency. The microphone source is still selected by the PC website or Windows, including AudioRelay when used.
