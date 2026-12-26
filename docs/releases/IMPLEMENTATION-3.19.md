# PC Assistant v3.19

## What changed

The recommended local-copy source is now the website's existing browser microphone stream.
AudioRelay still supplies your PC website microphone. The copy no longer opens a second Windows input when using this source.

- Each copy is bound to its phone owner, Chrome profile session, tab document, website context, and capture generation.
- Start remains “Connecting” until browser capture acknowledges. Failed drafts no longer look like active recordings.
- Browser audio travels through a dedicated native lane. Control and file transfers retain their separate lanes.
- Ordered fragments are capped at 1,200 bytes. The browser queue is bounded and acknowledged fragments are spooled to disk.
- Pause stops one complete recording segment and mutes the owned website stream. A playable preview appears after background conversion.
- Resume records another segment of the same draft and restores the track's previous enabled state.
- Save closes capture and exports compact mono Opus into Workspace / Voice-notes / date.
- Website send is dispatched separately and never replayed automatically after an uncertain result.
- Website cancellation and closing voice controls preserve local audio. Permanent draft deletion is an explicit Media action.
- Tab changes pause the old browser copy and mute its stream. Preserved drafts remain independent.
- Transport failures and companion restarts interrupt drafts visibly. Recovery preserves incomplete source containers.
- Keyboard buffers reset on target changes. Edits and native keys carry website identity guards.
- Attachment navigation is available even when the DOM menu cannot be identified.
- Linked or focused menus take priority over unrelated menus. Native fallback Enter requires explicit menu confirmation.
- The Windows input fallback uses host-selected buffer sizing and high latency rather than a fixed callback size.

## Upgrade

1. Save existing recordings. Stop the PC Assistant scheduled task and any separately running companion terminal.
2. Back up your project folder. Replace files in `D:\PC-Assistant` with this archive's `PC-Assistant` folder.
3. Keep `D:\PC-Assistant-Data` intact. It contains pairing and archived recordings.
4. Run Setup and restart the companion.

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

5. In each Chrome profile, open `chrome://extensions` and click **Reload** for PC Assistant. Removing the extension is unnecessary.
6. Re-enable each website through the extension popup once, then reload the website tab.
7. Refresh the phone dashboard. In Voice settings, select **Website browser stream (recommended)**.

Reloading the website is important. The hook must run before the website creates its microphone stream.
Previously saved Windows input preferences are not automatically reused for this new capture mode.
You can explicitly choose a PC input fallback in Voice settings.

## Voice workflow

Click the PC message input, take control, then use its microphone action from the phone composer.
The copy waits for the website microphone stream. Its local timer begins only after capture acknowledges.
You can also start a copy of an already running website stream, if the extension observed that stream after installation.

**Pause copy and mute website** stops captured speech reaching the observed track and prepares the preview.
If a native website pause control exists, the composer uses that control as well.
Muting does not freeze the website's own timer. Its interface can still report an active microphone.

If native website pause ends the stream, resuming requires restarting website voice.
This continues the local draft but can create a new website dictation session.
No seamless website pause is claimed when the website does not support it.

**Send** performs the available website completion action and saves the copy.
These outcomes remain separate. A website failure does not silently discard captured audio.

**Cancel website and keep copy** preserves the local draft. Delete draft remains separate in Media.

## Attachment fallback

Tap the attachment action, or **Attachment navigation** when no attachment button was detected.
Up, Down, Enter, and Escape remain visible even after an ambiguous menu error.

Recognized menus use focused semantic items. Other menus use real PC keyboard keys after taking control.
Use the full-screen touchpad to open the intended PC menu if its trigger could not be detected.
Confirm that menu before fallback Enter. Enter can submit a message when no menu is open.
This fallback provides controls without claiming that every website supports keyboard attachment menus.

## Recovery and limitations

- Browser capture supports main-frame `getUserMedia` streams. Web Speech API, embedded frames, and pre-hook streams require fallback or site-specific work.
- The microphone permission remains the website's responsibility. No second browser microphone permission is requested for copying its stream.
- Website audio pipelines that clone tracks need live adapter verification before claiming coupled muting.
- Only one live local capture is permitted. Multiple paused drafts are preserved.
- Wait for pause acknowledgement before starting another copy. A partially completed handoff reports its state instead of guessing.
- Browser document reloads or companion restarts interrupt the original binding. Recover/save its received audio before starting a new copy.
- Unknown native desktop fields cannot be identified by the Chrome extension. Use the explicit phone-buffer reset after changing those fields.
- Windows input fallback retains independent website and copy behavior. Shared device availability still depends on the driver.

## Validation

See `docs/engineering/VALIDATION-3.19.json` for the executed checks.
Chromium verification uses a fake microphone and a local test website.
Signed-in ChatGPT, Gemini, WhatsApp, Android, and Windows drivers were unavailable in this execution environment.
Their live acceptance checks remain necessary before commercial release.

Run the browser audio check locally with a Chromium executable:

```powershell
$env:PC_ASSISTANT_TEST_CHROMIUM = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:PYTHONPATH = '.'
.\.venv\Scripts\python.exe .\tests\browser_voice_e2e.py
```
