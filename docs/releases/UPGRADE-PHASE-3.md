# Phase 3.7 upgrade — separate screens and file explorer

1. Stop the original PC companion server with Ctrl+C.
2. Extract PC-Assistant-Phase-3.zip into a temporary folder. Copy the contents of its PC-Assistant folder into D:\PC-Assistant, replacing files. Preserve .venv and D:\PC-Assistant-Data.
3. Install the updated dependencies and start:

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

4. With Tailscale connected, reload the phone dashboard. Confirm PHASE 03 · v3.7. Existing pairing and tools permissions are retained; no daily reapproval is required. If tools were never enabled, enable the existing phone in a second PC PowerShell window with Owner.ps1 tools-on "My Android phone".

## Five screens

Mouse has the touchpad and click/scroll controls. Keyboard has the live typing field and keys. Files has an explorer and editors. Windows has a list of open windows and actions. Browser has its own startup/state, address and page controls. Switching from mouse/keyboard to a PC tools screen releases this connection's desktop input lease. The connection itself remains paired. A second device's control is not silently taken away.

## Files acceptance

- Open Files. The approved workspace contents load automatically. No relative-path field or manual List button is required.
- Tap New, then New folder. Name it Projects and tap Create folder. A folder icon should appear.
- Tap Projects to enter it. Breadcrumbs and Back take you out again.
- Tap New → New file → Text document. Name it test.txt and tap Create file. It should appear and open automatically.
- Type content in File content. Save changes appears beside this editor and is enabled only when there are unsaved changes. Save, close, and reopen: the saved content must return.
- Open a different text file: the previous editor is cleared before the new content loads. The explorer stays at the current folder; no clearing path text is needed.
- New file also supports valid blank .docx, .xlsx and .pdf templates. These are downloaded/opened with an appropriate application rather than edited as plain text in this screen.
- Upload file copies an existing file of any type from the phone into the current approved folder (20 MiB maximum), preserving its bytes. Existing filenames are not overwritten.
- Download file returns the selected file. Rename works on binary or text files after a freshness check. The app does not execute uploaded files.

Empty custom file is a raw empty file, not a universal document converter. Naming text or an empty file .doc does not create a valid legacy Word document. For Word creation use .docx; for legacy .doc or other specialised formats upload an existing valid file. Complex Office/PDF/image/video editing is not implemented. Supported plain-text formats can be edited up to 64 KiB, with version checks to reject stale saves.

## Windows acceptance

Enter Windows and search by title. Tap a window: its controls appear immediately below that card, rather than below the whole list. Bring to front restores a minimized window and requests foreground activation, then checks the actual foreground handle. Windows can refuse focus changes; refusal is reported rather than silently claiming success. Restore changes minimized state; Bring to front is the separate activation action. Refresh windows reloads the window inventory and updates the count/time; it does not refresh browser pages. Close can leave an unsaved-work prompt.

## Browser acceptance

Background runs Chrome on your PC without an onscreen window. Visible displays the same dedicated profile on the PC. View page returns a timestamped screenshot on the phone, not interactive live video. Go loads the website in the running assistant browser. Read page shows its text. Show tabs lists its tabs, rather than daily Chrome tabs.

Mode buttons now explicitly say Start or Switch. Switching requires confirmation, restarts Chrome and reopens up to eight saved HTTP(S) pages, including the selected page. Unsaved forms and page JavaScript state do not survive restart; login persistence depends on the website/profile. Saved page addresses are in memory and do not survive restarting the companion. Selecting a tab in visible mode activates that browser tab. Normal Chrome's profile is never attached.

Browser state polls every three seconds while this screen is idle, and refreshes after failed browser commands. A closed browser clears its preview and tab list. Refresh browser status allows an immediate check. A stale Running label no longer remains indefinitely after Chrome closes. Screenshots clear after navigation, selection or mode change, preventing a previous page preview from appearing current. A closed selected tab automatically falls back to another live tab or a new page.

Acceptance: Start without PC window → enter https://example.com → Go → View page. No PC window is expected in background mode. Switch to visible, confirm, and verify that example.com reopens on the PC. Switch back and verify the website through View page. Close assistant Chrome manually, wait three seconds, and verify Stopped. Restart it from this screen. Check browser setup shows driver and Chrome installation information if startup fails.

Advanced page actions and scoped file transfers remain unchanged. Mode changes can lose unsaved work; they are not seamless transfers of live pages. Site automation policies still apply. AI/voice remains Phase 4.

## Verification

Backend regression tests include preserving a website across browser mode switching and verifying foreground success/refusal with mocked OS/browser adapters. DOM UI tests cover inline window controls, exact focus target, refresh feedback, browser mode explanations/start state, plus the existing file explorer checks. Static production build/type checks pass. Real Windows foreground behavior and Android/Chrome acceptance require checking on the user's PC; this environment cannot validate those directly. The optional real-browser integration test is skipped when no browser executable is available.

## Version 3.3 additions

New tab creates and selects a blank assistant tab. Enter its website and use Go. Refresh tabs lists current assistant tabs; tap a title to select it and Close to close only that tab.

Open application windows now filters tool/no-activate windows and owned helper windows unless explicitly marked as app windows. This is a taskbar-style heuristic, not a notification-area inventory. Some unusual applications may not follow these conventions. Real Windows acceptance remains required.

Tray/background app controls are not implemented in this release. An app's notification icon uses app-specific menu/callback behavior, so renaming Bring to front to Open would not fix it. Use the Mouse screen and the actual tray menu for now. Opening the utility's main window should make it appear after Refresh windows if it is an ordinary taskbar-style window. Closing its window and quitting its background process are distinct operations. No force termination is introduced.

## Version 3.4 — continuous browser window controls

Start assistant browser defaults to windowed Chrome. Minimize on PC changes all currently discovered assistant Chrome windows to minimized. Show on PC restores them to normal window state. These operations use Chrome window controls and verify returned window state; they do not close the context, replace pages, navigate or restart Chrome. Show restores the window but does not guarantee foreground focus. It leaves a taskbar button, rather than completely hiding the application.

Headless startup/restart is under Advanced. An active mode change requires confirm_restart at the backend as well as a frontend confirmation. Stop explicitly closes Chrome and asks for confirmation. Refresh browser status now gives feedback.

Acceptance on Windows: start assistant browser; open two tabs, including a video you start manually; Minimize on PC; keep working in normal Chrome; after 30 seconds Show on PC. Confirm tabs and page state were not reloaded. Site media playback and timer throttling are site/browser dependent and cannot be guaranteed. Test a page counter too. Screenshots should work while minimized. Stop should interrupt the browser. Changing to headless should ask for confirmation and reload saved addresses.

42 backend tests passed, including unchanged context/page/tab identities during minimize/show and refused unconfirmed mode restart. UI checks and static production build pass. One optional real-browser test was skipped; real Windows/Android continuous-session behavior has not been validated in this environment. This release completes the browser prerequisite for Phase 4, not the AI/voice integration itself.

## Version 3.5 — Media screen

Use the private Tailscale HTTPS dashboard on the phone. Open Media, select audio or video, then Start recording. Allow microphone/camera access. Stop & preview, listen/watch locally, then Save to PC if desired. Files are saved to the selected approved folder. Open Files to retrieve PC files or later choose the transferred file in an app attachment picker. Existing file transfer permission is required. Phone photo capture is supported through the native browser picker; presentation differs by Android/browser.

Opening Media on the PC records the PC device instead. Preview uses that device's current audio output; it is not Windows system-audio streaming. Native voice messages, live mic/camera routing into PC apps, automatic input-field detection and phone speaker routing are not connected in this release. See MEDIA-DEVICE-ARCHITECTURE.md for the researched contract and remaining acceptance gates. This update adds media/file capture, not AI voice commands.

## Version 3.6 acceptance — direct attachment workflow

1. Start assistant Chrome and open a website you are authorized to use.
2. On the phone expand Phone / PC attachments — assistant browser and press Enable attachment bridge.
3. In assistant Chrome, click a website photo/file attachment button. The phone should display Choose attachment source.
4. Press Choose from phone and select one file up to 20 MiB. Transfer and attachment happen automatically. Verify the website's attachment preview. Websites may upload upon selection; the app does not press Send/Publish.
5. Reopen the website attachment control and test Choose from PC with an approved folder.
6. Cancel attachment clears that request. Disable attachment bridge restores ordinary PC dialogs. Restarting Chrome disables the bridge.

This is opt-in and only supports actual browser filechooser requests. Native WhatsApp and everyday Chrome are not intercepted. Android will not open a phone picker without tapping a button. Direct speech-to-text using the Android keyboard microphone and external live-microphone/camera setup are documented in MEDIA-DEVICE-ARCHITECTURE.md. No new driver is bundled or installed.

## Version 3.7 — live endpoint mute and website buttons

Stop the server, replace project files, rerun Setup.ps1 to install the new Windows audio dependency, then Start.ps1. Preserve your existing data and AudioRelay installation/connection.

Open Media -> Live PC audio controls -> Refresh Windows audio devices. Explicitly select the virtual microphone already used by the PC app. Mute microphone / Unmute microphone controls its Windows endpoint. These do not stop a recording timer, app voice session, AudioRelay connection, or call. Speaker controls affect the selected PC endpoint, not a phone-routing switch. Verify actual silence/resumption on your PC.

Open Browser -> Website voice and other buttons -> Refresh website buttons. Search the current app's microphone, pause, stop, resume or cancel labels, and tap the actual labelled button. A confirmation precedes the click. Unavailable/ambiguous controls are rejected. This works in assistant Chrome, where the site exposes compatible labels. It does not control native WhatsApp or everyday Chrome.

See docs/COMMERCIAL-DEVICE-INTEGRATION.md for endpoint semantics, Windows acceptance, commercial provider integration and the proposed extension/native-host route for normal Chrome. That extension is not included in this release.

## Version 3.8 — everyday Chrome extension and audio routing guide

Stop the original server, replace project files while preserving .venv/data, then restart Start.ps1. Upgrade from 3.7 needs no Setup.ps1 rerun. Install the included extension using CHROME-ATTACHMENTS.md. Everyday Chrome now has opt-in From PC / From phone attachment choices. From PC opens the original picker on the PC; From phone prompts the paired phone and transfers the selected file automatically.

Media -> Audio routing setup provides separate speak/hear choices with explicit AudioRelay and target-app setup instructions. These choices are guidance only: they do not connect AudioRelay, change Windows defaults, or prove that audio is arriving. Existing endpoint mute controls remain live. Keep your already working AudioRelay setup; no reinstall is needed.

Device acceptance: test one small photo from PC, one from phone, cancellation, two tabs, navigation during a request, and withdrawal of tools permission. Verify the website preview. Then verify phone mic in the target app and PC audio on the phone. Automatic AudioRelay connection control is not delivered in 3.8 because no supported control API was established by the reviewed public documentation.

## Version 3.9 — selected website input controls

See WEBSITE-INPUT-CONTROLS.md. Stop/replace/restart the server, reload the installed extension in chrome://extensions, reload the website and enable the tab. Refresh the phone dashboard. No new dependency or AudioRelay reinstall is needed. Clicking a PC website composer lets the phone show its supported microphone, pause/resume, attachment and send controls. Actual labels and availability are retained. AudioRelay must already be connected. Compatible main-frame HTML interfaces are supported; ChatGPT/WhatsApp Web acceptance remains necessary. Native WhatsApp is unsupported. PC file selection still needs a real PC click through the touchpad to open Chrome's native picker.

Validation for 3.9: 53 backend tests plus the additional attachment-source/CSRF integration test passed (54 total); one optional real-browser test was skipped. Existing UI checks, new exact-control and persistent native transport checks, and the static production build passed. Real Windows/Android/ChatGPT/WhatsApp acceptance remains required.

## Version 3.10 — mobile composer and voice archive

See MOBILE-COMPOSER-3.10.md. This upgrade DOES require Setup.ps1 once for the new Windows sounddevice dependency. Stop/replace/setup/restart, reload the extension and website pages, then enable each website once through the new extension popup. Site access persists across tabs and visits. The composer opens automatically after a supported input click. Compact touchpad movement stops at its boundary. Optional voice copies use the explicitly selected PC input (normally AudioRelay virtual mic), with audio-level history, timer, playback and the latest 12 PC WAVs downloadable to the phone. This avoids a second Android microphone capture; shared Windows capture remains a device test. Link-to-button copying is opt-in and tracks attempted actions, not verified website recording state.

Version 3.10 validation: 56 backend tests passed, one optional real-browser test skipped. UI checks include composer auto-opening/closing, exact actions, website permission persistence, direct picker interception and compact touchpad boundaries. Production build passed. Audio tests simulate capture; actual shared Windows recording and live website layouts require device acceptance.
