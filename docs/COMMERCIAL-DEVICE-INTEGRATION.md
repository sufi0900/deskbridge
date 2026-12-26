# Integrated device control and everyday Chrome

## Version 3.7 delivered

Media -> Live PC audio controls enumerates active Windows capture/render endpoints. User explicitly selects the device used by the target app, including the already installed AudioRelay virtual microphone. Mute/unmute changes that endpoint through Core Audio and reads back its mute state. This changes no default input/output device, does not start/stop AudioRelay, and does not establish a media stream. Endpoint status is not proof of arriving audio or app-level microphone selection. A driver/application may have additional behavior; physically verify silence/resumption on the PC. Every application using this endpoint can be affected.

Audio setup remains external. Windows-only pycaw dependency is installed through Setup.ps1; no virtual driver is installed/replaced. Audio operations are serialized, performed off the asynchronous web-server thread, use paired-device tool permission and CSRF checks, and target exact endpoint IDs rather than guessing by name. Device disconnect or refused mute is reported. No automatic unmute on page load, polling, app switching, or restart.

Browser -> Website voice and other buttons enumerates visible labelled buttons in the selected assistant tab. Phone user can search and press one, with explicit confirmation. Exact role/name matching and current URL are revalidated. Duplicate, disabled, invisible, changed or unlabelled buttons fail rather than guessing. Refresh after each action observes the new available labels. This provides microphone/stop/pause/resume controls only where the site actually exposes those controls; it is not universal voice state detection. Sites differ, and Start voice may begin a call rather than a dictation recording. No Stop/Send fallback clicks and no automatic publishing.

Mute/unmute = silence/resume microphone endpoint audio. Website pause = app-specific behavior, possibly excluding time from recording. Website stop = ends capture/voice session if that button exists. Submit/send = sends content. Those must never be interchangeable in the UI. Native WhatsApp controls are not provided by a DOM adapter. Manual input remains the fallback.

## Everyday Chrome limitation and solution

Current attachment interception uses Playwright listeners on pages in the dedicated assistant profile. Ordinary Chrome is not registered with that worker, so its requests cannot appear on the phone. Never attach to an everyday profile by silently enabling remote debugging or copying cookies/profile files.

Proposed separate opt-in Manifest V3 extension plus local native messaging host:
1. User installs extension and authorizes an individual tab/site through an explicit toolbar action.
2. activeTab + scripting allow a content adapter to locate actual file inputs and labelled buttons. Optional site permissions must be per-origin, rather than automatically all websites.
3. Content script sends a structured request to extension service worker; service worker uses nativeMessaging to contact locally registered companion host.
4. Host validates the allowed extension origin and pairs the session with the approved PC companion. Owner credentials must never enter the website's DOM/content script.
5. An attachment request is bound to tab, frame, document, input identity, URL, origin, random nonce and expiry. Phone shows source selection and destination site before any file transfer.
6. Phone selection uses existing bounded scoped transfer. Bridge returns bounded chunks through native messaging, then reconstructs a File and DataTransfer in the authorized input. Dispatch input/change only; no Submit action. Custom controls may reject synthetic events; report unsupported rather than circumventing site restrictions.
7. Revalidate all identities on navigation, frame change, expiry, cancellation, extension disconnect and file selection. One pending request per authorized context; revoke tokens on disable. Limit file size and avoid message-size overflow. Never expose arbitrary filesystem reads or arbitrary code execution to website messages.
8. Extension voice controls use per-site tested adapters or explicit discovered control selection; microphone permissions and native Windows input device selection remain separate.

Extension and native host are NOT shipped in 3.7. Real Chrome installation/pairing, chunk transport and tab-scoped behavior need a separate implementation/test phase. Normal Chrome and native desktop apps remain unsupported by the current attachment bridge. Published extension distribution requires a store review/permission disclosure and signed installer for its host; commercial integration should not require users to disable browser security.

## Commercial audio integration

Do not claim a supported AudioRelay start/pause API without vendor documentation and licensing permission. The public material reviewed did not establish an API our product can rely on. This release operates Windows endpoints independently of AudioRelay internals.

Commercial choices: negotiate/document a supported provider interface, or own a WebRTC media bridge and a trusted signed Windows virtual audio endpoint. Setup wizard detects the receiver and driver, confirms device selection using an input meter/test recording, explains microphone/speaker scope, and remembers explicit per-user preferences. Connection Start/Stop must control the bridge itself; microphone Mute/Unmute controls transmission; app recording Start/Stop is a separate adapter. Expose measured/disconnected/unsupported states rather than an unverified Running label. Speaker streaming must avoid feedback and use explicit playback consent. No bundled third-party binaries without licensing checks.

## Windows acceptance

After Setup and restart, keep the user's existing AudioRelay connection running. Refresh Windows audio devices. Select Virtual Mic for AudioRelay only if it is the endpoint selected in the target app. Start a voice capture using the website control. Mute from the phone and verify actual captured silence, then unmute and verify voice resumes. The recording timer may continue through mute. Stop using the website Stop control and verify capture ends. Try disconnecting the bridge and refreshing. Check that the headset microphone and unrelated endpoints were not modified. Test speaker mute separately; it is not a remote output routing switch. Disconnecting the phone does not necessarily stop an external AudioRelay app or website voice capture.

46 backend regression tests and simulated UI checks pass. Physical Windows Core Audio, AudioRelay silence/resume, dynamic ChatGPT controls and Android acceptance remain unverified in this environment. One optional real-browser integration test is skipped when no Chrome binary is available.

## Primary sources checked 2026-10-06

- https://learn.microsoft.com/en-us/windows/win32/api/endpointvolume/nf-endpointvolume-iaudioendpointvolume-setmute
- https://andremiras.github.io/pycaw/_modules/pycaw/utils.html
- https://pypi.org/project/pycaw/20260927/
- https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging
- https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts
- https://audiorelay.net/docs/windows/use-your-phone-as-a-mic-for-windows

## Version 3.8 implementation update

The previously proposed extension is now included as a prototype: chrome-extension plus companion/native_host.py and Install-Chrome-Bridge.ps1. See CHROME-ATTACHMENTS.md for its current scope, setup, limits and Windows acceptance requirement. This supersedes the 3.7 statement that it was not shipped. Voice controls in normal Chrome remain outside its scope. AudioRoutingGuide presents setup choices, while AudioPanel retains actual endpoint mute operations; provider connection automation is still not implemented.

Public sources reviewed: https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging ; https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/showPicker ; https://audiorelay.net/docs/windows/use-your-phone-as-a-mic-for-windows ; https://audiorelay.net/docs/windows/stream-audio-from-your-pc-to-your-phone . Chrome supports a registered native messaging host; Android/browser picker activation remains a user-gesture requirement. AudioRelay's documented workflows use its Server/Player interface; a supported external connection-control contract was not established. Do not infer connection state from a dropdown selection or endpoint mute state.
