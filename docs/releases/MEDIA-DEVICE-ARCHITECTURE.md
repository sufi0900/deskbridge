# Media and device routing — implementation contract

## Goal and distinctions

The user wants to choose phone or PC microphone, camera, storage and playback output while controlling PC apps, including browser inputs and native messaging clients. Existing mouse/keyboard forwarding does not forward these devices. Four operations must have distinct UI and truthful status: live microphone, live camera, recording/file attachment, and playback output. A recording uploaded to WhatsApp is not automatically a WhatsApp native voice message; a ChatGPT audio file attachment is not automatically a Voice session. Compatibility depends on each app's supported inputs and formats.

No universal field adapter or zero-error guarantee is possible. Do not infer app support from its icon or button appearance. Do not press Send/Call on behalf of a user merely because they captured media.

## Delivered in 3.5

Media navigation screen: on-device MediaRecorder audio/video, default or discovered microphone selection, front/rear camera preference, native file/photo picker, local preview and download, explicit upload to approved PC folder. Opening the dashboard on the phone captures phone devices; opening it on the PC captures PC devices. This is not cross-device live redirection. Camera preference is requested, not guaranteed if a device lacks that camera.

Audio limit 90 seconds; video 30 seconds; file/recording cap 20 MiB. Browser permissions and private HTTPS required for capture. File transfer uses existing cookie authentication, owner tool grant, Origin/CSRF enforcement, bounded upload and scoped destination path with no overwrite. CSP permits local blob media/image preview, not third-party media. No new server dependency, driver or cloud service. Files remain local unless the user later submits them to an app/site.

Capture stops on navigation away, page backgrounding, cancellation or unmount. Backgrounding cancels the recording; partial recordings are not automatically retained. Permission requests that resolve after cancellation immediately stop their tracks. There is no unattended capture. Source preview happens before upload; upload is explicit. Failure to upload does not imply media was attached or sent. Tools revocation is enforced server-side on every upload chunk. Actual Android microphone and camera acceptance remains required; tests use simulated browser APIs.

Browse PC files delegates to the existing approved-folder explorer. The user downloads PC files to the phone. Phone files/photos/recordings are saved to PC, then selected through that app's attachment picker or the existing explicit browser upload tool. There is no automatic interception of native file dialogs.

Preview audio/video uses the current device's selected OS output. This does NOT forward live Windows system audio to the phone or expose a PC speaker selector. Live webcam/microphone/PC audio controls remain unimplemented, clearly stated in the UI.

## Live bridge to implement next

Phone media capture -> authenticated session-specific signaling -> WebRTC -> PC media receiver. Never use the tiny keyboard WebSocket message queue for media. Define an exclusive routing lease separate from desktop input ownership, paired-device identity, short expiry, explicit Start/Stop, microphone/camera activity indication, loss-of-connection shutdown and bounded jitter buffers. ICE failure must fail visibly; private Tailscale HTTPS routing does not alone prove WebRTC candidate reachability. Prefer verified private-network candidates; do not silently introduce a public relay. If deployment needs TURN, make relay endpoint/credentials and retention clear, and use expiring credentials.

PC receiver to Windows app microphone requires a supported virtual audio endpoint/driver or app-supported direct input integration. Do not play incoming mic audio through speakers and claim it is an app microphone. Select an installed, trusted bridge by device identity; route received audio to its input and select the corresponding virtual microphone in the target app. Restore prior routing on Stop. Do not change global default devices silently. AEC/no-feedback, PCM sample rate conversion, timestamps, latency/drop handling and simultaneous-app conflicts require tests on the actual Windows PC. This release does not ship a driver or bypass Windows driver-signing requirements.

PC microphone -> receiver -> phone playback is a separate opt-in path. PC app/system sound -> WASAPI loopback capture -> WebRTC -> phone output is also separate, with explicit stream scope and an indicator. Start muted until user presses Play; test Android autoplay and audio focus. Avoid looping phone microphone through phone speaker or capturing retransmitted audio.

Phone camera -> WebRTC receiver -> app-recognized Windows camera. Prefer Windows's supported connected-camera feature where available; custom distribution requires a Windows virtual camera media source and installation/registration workflow. Windows 11 supports a virtual-camera API, but it is not a browser-only feature. Native apps must select the resulting camera. Test camera busy, permission denial, orientation and front/rear changes, stop, audio/video synchronization and user cancellation.

Existing Phone Link camera option: Windows Settings -> Bluetooth & devices -> Mobile devices -> linked Android -> Use as connected camera. Microsoft's current requirements: Windows 11+, Android 10+, Link to Windows 1.24022.0+. User's stated OS versions meet the first two requirements; app/service availability and version still need verification. This external feature does not prove live microphone or desktop-audio forwarding.

## Field-aware UX after bridge

Show current app/window and selected focused target with source chooser:
- Type: existing keyboard forwarding; Enter sends an Enter key. The app determines search/send/newline. Offer explicit Enter and Shift+Enter where implemented; never globally translate every newline to Send.
- Dictate text: microphone -> explicit transcription service -> editable transcript -> focused field after target confirmation. Distinguish this from native Voice mode. AI/transcription is not implemented yet; user's local Qwen is not itself an audio transcription pipeline.
- Live microphone: phone or PC, with connected-state verification in target app.
- Camera: phone or PC, with app-recognized device selection.
- Attach: phone picker/upload or approved PC file selection, then preview attachment, then explicit submit.
- Listen: current PC output or opt-in phone stream, with mute and volume.

Dedicated browser: inspect DOM/control role/types and attach only to exact file inputs through Playwright. Unknown/ambiguous/multiple matches require user selection. Never override microphone privacy permission, login, anti-bot or app confirmation flows. Native app: Windows UI Automation discovery and version-specific tested adapters; unsupported control falls back to manual mouse/keyboard. DOM and UIA fields are not interchangeable. Changes in focus invalidate a pending action and its source selection. Avoid claiming arbitrary-app support. YouTube/Google voice search, ChatGPT Voice, WhatsApp voice messages/calls and image search each need separate compatibility acceptance.

## Acceptance gates

A (delivered): deny permission, cancel pending permission, audio/video preview, file size limit, upload grant/CSRF/duplicate rejection, logout/tab switch stops tracks, phone file->PC bytes unchanged. UI mock and build checks included; physical device capture unverified here.

B (pending): live microphone selected by PC app; audio source toggles without changing unrelated apps; disconnect stops forwarding; latency measurement and no feedback; PC output on phone only after consent; camera recognized through installed bridge; remote mobile-data network verified.

C (pending): tested app-specific controls for voice, camera and attachments; target revalidation; visible Start/Stop and no accidental sending; phone/PC storage chooser in supported dialogs; Enter/newline behavior per app; accessibility fallback.

No blanket legal/policy approval is implied by private routing. Use your own devices and authorized accounts; obtain consent when recording others; platform recording/automation/media policies and local rules still apply. Never add hidden recording or silent publishing.

## Primary technical sources checked 2026-10-06

- https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia — HTTPS and permission model; local browser input devices.
- https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder — recording rather than app input redirection.
- https://webrtc.org/getting-started/peer-connections — peer connectivity, signaling and TURN requirements.
- https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/sample-audio-drivers — virtual audio device driver boundary.
- https://learn.microsoft.com/en-us/windows/win32/api/mfvirtualcamera/nn-mfvirtualcamera-imfvirtualcamera — Windows virtual camera API.
- https://support.microsoft.com/en-au/windows/apps/phonelink/use-your-mobile-device-s-camera — connected-phone camera feature and requirements.

## Version 3.6 — direct workflow improvements

Delivered: opt-in dedicated-browser attachment bridge. Enable from the phone before clicking the real website's file/photo attachment button in assistant Chrome. Playwright's filechooser listener intercepts supported requests. A source prompt appears on the phone in approximately two seconds. Android requires an explicit Choose from phone tap to open its native picker. The file is transferred into the private approved workspace with a generated unique name and attached to the exact pending file input without requiring a separate manual save/reselect operation. The PC copy remains; no retention cleanup is automatic. Websites may upload immediately when file input changes, so the UI warns BEFORE selection. No Send/Publish button is automatically pressed. Choose from PC instead browses approved folder entries and attaches the selected file directly.

Request tokens are random, expire after two minutes, invalidate if the originating page changes URL/closes, and are revalidated against the connected input element before attachment. Cancellation clears the pending input; disabling the bridge removes listeners and restores normal PC dialogs. Stops/restarts disarm it. No native Windows WhatsApp/dialog interception and no everyday Chrome attachment support are claimed. JavaScript-only custom attachment UIs, frame navigations, unsupported file formats and website policies still require acceptance testing.

Dictation without files: focus the target PC text field; take control; open Keyboard; tap the live text box; use the Android keyboard's microphone. Android's recognized words follow existing typing edits automatically. Recognition accuracy, service privacy and network dependence belong to the chosen keyboard. Our app does not claim an offline recognizer, does not record audio for this path, and does not auto-submit. Clear the phone buffer when changing target fields. This is voice-to-text, not ChatGPT's native voice mode.

External live audio proof-of-concept: AudioRelay documents Windows 10+ virtual microphone input and PC audio to phone. Install only from https://audiorelay.net/downloads and its Android store link, then follow https://audiorelay.net/docs/windows/use-your-phone-as-a-mic-for-windows. Phone: Server -> microphone source. PC: Player -> Mic output mode -> choose phone. Select Virtual Mic (Virtual Mic for AudioRelay) in target app/browser microphone settings; where only a system-default input is supported, deliberately select it there and restore the prior device afterward. Start the target app's own microphone/voice control, speak normally, and verify the target input meter/recognition. No recording file is required. PC sound return is separately documented at https://audiorelay.net/docs/windows/stream-audio-from-your-pc-to-your-phone. This is an external bridge, not bundled integration or a guarantee of remote Tailscale compatibility. Check version/license/privacy/driver installation before adopting it.

WO Mic is another documented phone->virtual Windows microphone option: https://www.wolicheng.com/womic/download.html. The vendor currently states its installer is unsigned; do not silently install it or bypass protections. Neither product was installed or physically tested here. AudioRelay is the proposed proof-of-concept because its documentation covers microphone and speaker paths.

For camera use existing connected-camera settings described above, then select that phone camera in a supported PC app. Clicking video call can activate a selected phone camera; clicking upload video still requests a file, not a live camera, unless the app supports capture explicitly. Every app needs compatibility testing.

Verification: 43 backend tests pass including correct pending-target attachment, token mismatch, expiry, URL change and listener cleanup. UI check verifies phone transfer followed by automatic exact-request attachment, authenticated by CSRF. Real Chrome filechooser interception, Android dictation and native audio/video bridging remain unverified on actual devices.
