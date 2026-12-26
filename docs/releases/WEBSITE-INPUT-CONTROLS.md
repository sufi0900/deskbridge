# Version 3.9: selected website input controls

## Update from working 3.8

Stop the original server with Ctrl+C. Replace project files in D:\PC-Assistant, preserving .venv and existing data. Restart Start.ps1. No new Python dependencies or drivers are required. Open chrome://extensions and click Reload on the existing PC Assistant extension. Reload your website, then click the extension icon once to enable that tab. Do not rerun the native-host installer unless the extension ID or installation path changed. Refresh the phone dashboard; its header should say v3.9.

## Everyday use

Keep AudioRelay's already working microphone stream connected. Ensure the target website uses Virtual Mic for AudioRelay. Using the phone touchpad, click the message input in the enabled foreground PC Chrome tab. The phone's Selected website input controls panel displays supported labelled buttons found near that input, normally within two polling cycles (about four seconds).

Tap the displayed Dictate/voice button to click that exact website control. Speak through the connected AudioRelay microphone. The panel refreshes as controls change. Pause/resume are shown only when the website exposes actual labelled buttons nearby. Endpoint mute is not recording pause. No audio provider connection is automatically started, stopped or verified.

A detected attachment button opens a phone source choice. From phone queues its website click and, when that produces a standard file input, automatically creates the existing phone file request. Tap Choose phone file to open Android's picker. From PC queues its website click and opens the source chooser on the PC; use the touchpad to click that chooser's From PC button. This final real PC click is required by Chrome's native-picker activation rule. The Windows file dialog appears on the PC. Some websites first open an attachment menu; supported labelled menu items appear for selection while that menu is open. You may need to select Photos & videos or Upload files before a file input exists.

The labelled Send/Submit button, when available, is shown with confirmation because it sends content. This is not synthetic keyboard Enter. Keyboard -> Enter retains the target app's newline/send behavior; the extension does not guess which a website intends.

## Scope

Generic support uses actual labelled controls near a selected input, not an undocumented ChatGPT/WhatsApp API. Compatible ChatGPT and WhatsApp Web interfaces can work, but current controls on your accounts must be tested. Native WhatsApp, unlabeled icons, arbitrary custom pickers, iframe inputs and closed shadow roots require other adapters and remain unsupported. A website may require a trusted click and reject extension-generated clicks; use the touchpad in that case. A click acknowledgement reports an attempted click, not proof that recording started or content was sent.

A selected composer container is retained if its text field is replaced during recording, provided that container survives. A recorder mounted elsewhere may not be detected. No pause/resume control is invented when it is absent. A microphone button could mean dictation, a voice message or a live call: read its exact displayed label.

## Authorization and stale state

Only tabs explicitly enabled through the extension toolbar participate. The extension requires the PC page to be visible and focused. Input text, conversation text and page query strings are not sent in the control snapshot. The phone receives origin, labels and opaque IDs. Snapshots expire after eight seconds; queued clicks expire after five seconds and are dispatched once. Document/tab identity, current URL, actual element visibility, enabled state and label are rechecked before clicking. Changed or duplicate labels are refused. Phone pairing, tools permission and CSRF checks protect queued actions. Permission withdrawal blocks undispatched actions. A lost reply is never automatically retried: inspect the PC before pressing again.

## Acceptance on your devices

1. ChatGPT: click its composer; confirm the phone shows the actual Dictate/voice label. Tap it and check the PC starts the intended workflow. Speak and verify AudioRelay audio reaches it.
2. Confirm any exposed pause/resume/stop buttons appear with their actual labels. If absent, use the website's existing controls; do not equate mute with pause.
3. Test From phone and From PC with one small photo. Check both source paths and website previews. Test any intermediate attachment menu.
4. Test Send only with a harmless draft you intend to send. Keyboard Enter should retain app behavior.
5. Repeat on WhatsApp Web. Switch PC tabs, disable the extension, navigate, or disable phone tools while an action is queued: the prior control must not be clicked.
6. Verify the existing attachment and endpoint mute controls still work.

Automated checks cover exact once-only dispatch, acknowledgement, changed/expired controls, schema bounds, revoked permission, DOM detection, exact button click and disabled target refusal. Real ChatGPT/WhatsApp layouts, Chrome trusted-click behavior and Windows/Android media remain device acceptance checks.

## Research

https://help.openai.com/en/articles/20001274-chatgpt-voice distinguishes live Voice from dictation; they must not be presented as the same recording state machine.
https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/showPicker documents transient user activation for native pickers.
https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts documents extension content scripts and isolated execution. Native messaging remains the registered local bridge; no site credentials or remote-debugging profile access is added.

The extension uses one persistent, serialized native messaging connection instead of launching a Python process for each poll. A transport timeout disconnects the bridge and rejects pending operations; it never replays a website action automatically. Chrome can reconnect on the next request.
