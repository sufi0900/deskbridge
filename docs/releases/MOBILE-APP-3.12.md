# PC Assistant v3.12

## Install the update

1. Stop the companion with Ctrl+C in its PowerShell window.
2. Keep a backup of your current `D:\PC-Assistant` project folder.
3. Extract this archive. Copy its `PC-Assistant` contents into `D:\PC-Assistant`, replacing the project files.
4. Keep `D:\PC-Assistant-Data` unchanged. It contains pairing, permissions, browser profiles, and saved files.
5. Run `Start.ps1` using your existing setup. The production dashboard is included; Node is unnecessary for normal use.
6. Open `chrome://extensions` in PC Chrome. Reload the existing PC Assistant extension.
7. Reload any website tabs where the extension was enabled. Main-world picker hooks require a tab reload to update.
8. Refresh the dashboard on your phone. Keep Tailscale and AudioRelay connected as before.

No new pairing is normally required. Ollama, Open WebUI, AudioRelay, and Tailscale are not replaced or reconfigured.

## Main screens

| Screen | Purpose |
| --- | --- |
| Control | Open the full-screen touchpad. Move, click, drag, or scroll on the PC. |
| Keyboard | Type into a focused PC field, with optional keys and shortcuts. |
| Files | Browse approved PC folders, create files, edit text, upload, and download. |
| Apps | Find and control an existing PC application window. |
| Browser | Manage the separate assistant Chrome browser. |
| Media | Replay voice copies, record standalone media, or configure audio routing. |

Connection settings contain a short first-use guide and the unpair action.

The main touchpad card allows normal page scrolling. Double-tap it to enter full screen, or use Open touchpad.

The website composer also offers an optional compact touchpad. Its gestures remain intentionally bounded to that pad.

## Website composer

Enable the website in the PC extension. Click its text field through the touchpad or the physical PC mouse.

A focused input opens a dedicated phone composer, including inputs without recognized website buttons.

Use Keyboard to reveal the typing field and open the Android keyboard. Take control if the desktop lease is inactive.

Attachment, microphone, voice-mode, pause, resume, cancel, and send controls use icons with accessible names.

Only controls detected on the actual website are available. Unsupported actions are not invented.

The overlay accommodates a resized visual viewport. It traps focus, makes background controls inert, and restores focus on close.

Closing releases desktop control. Opening the composer exits the main expanded touchpad.

Typing remains a bounded live buffer, with 128 characters per buffer. Clear the phone buffer to continue without removing PC text.

Direct PC edits or cursor movement can invalidate the typing buffer. Clear it after changing fields.

## Voice experience

First select the correct PC input under Voice settings. The selection checks both device ID and name on later visits.

Normally this is AudioRelay's virtual microphone, matching the input selected in the PC website.

With Save a copy enabled, the local PC copy starts before dispatching a website microphone action. This captures the first words.

The microphone animation reacts to measured PC input levels. Its timer belongs to the local copy.

Website click acknowledgements remain separate. They do not verify that website dictation or a live call actually started.

The voice screen provides three main actions: cancel, pause/resume, and finish/send.

When available, these use actual website controls and then synchronize the linked copy after the click acknowledgement.

Without a matching website action, they control only the local copy. The accessible label identifies that operation.

Pause makes a playable WAV snapshot available on the phone. It does not finalize the recording; resume continues the same copy.

Save finalizes the WAV. Discard removes the active copy without adding it to history.

Copies are saved under `Workspace/Voice-notes/YYYY-MM-DD/`. Dates follow the PC's local date.

The voice library displays recording dates, durations, playback, and phone downloads. Older flat-folder copies remain readable.

Retention remains bounded: the latest 12 saved copies are kept. Older generated copies are deleted after that limit.

Each copy remains limited to five minutes or 20 MiB. Download copies that you want to retain permanently.

An unconfirmed website start stops and saves the copy when its acknowledgement expires. This preserves captured audio for review.

The recording API serializes ownership changes, rechecks permissions, and stops capture after owner permission withdrawal.

## Attachments

Choose From phone or From PC in the composer.

For an unambiguous existing HTML file input, the extension opens a transfer request directly, avoiding a manual PC picker click.

For menu-based controls, it opens the real menu and attempts one uniquely labeled upload item within a bounded wait.

From phone requires a tap on Choose phone file, followed by Android's native file chooser.

From PC opens an approved-folder browser on the phone. Select a PC file there without using the physical mouse.

The selected file is delivered to the exact tab/document-bound input. Submission remains separate.

The physical PC attachment workflow still offers its native PC picker.

Ambiguous menus, custom upload widgets, frames, or changed website layouts may require the existing manual fallback.

## Validation

- Backend tests: 59 passed, one optional real-browser integration test skipped.
- Automated checks cover pairing, files, app windows, media, desktop input boundaries, and exact website actions.
- New attachment checks cover both sources without manual mouse clicks or a native picker in a simulated page.
- Voice checks cover paused WAV playback, resume, discard, dated saves, retention, and preview authorization.
- TypeScript checks and static production export pass.
- Chromium rendering checks use mocked transport. They cover screen navigation, automatic composer opening, keyboard, attachment choices, and voice actions.
- Layout checks include 320, 360, 390, and 760 pixel viewports, including short heights.
- Rendered screenshots are included under `docs/mobile-preview`.

Browser fixtures verify the interface, not actual Windows input, website outcomes, Android keyboard behavior, or AudioRelay drivers.

## Device acceptance checks

1. Open the main touchpad card. Confirm page scrolling works before expansion.
2. Double-tap the card. Acquire control and verify PC movement, clicking, drag release, and scrolling.
3. Click ChatGPT's input. Confirm the composer replaces the expanded touchpad.
4. Open Keyboard. Test Android composition, keyboard resize, and clearing the phone buffer.
5. Choose the correct AudioRelay input. Start dictation and verify both the website state and the local copy.
6. Pause the copy, play its preview, resume, and save. Verify the dated PC folder and phone download.
7. Try both attachment sources. Check the website preview before sending.
8. Test a changed PC tab, a replaced input, extension disable, network loss, and permission withdrawal.
9. Test WhatsApp Web separately. Native WhatsApp is outside the Chrome extension's scope.

## Product scope

This update provides a mobile web app experience with a standalone manifest. It does not include a native Android APK.

Use Chrome's available home-screen or installation option. Browser support and Android installation behavior require device testing.

Commercial account management, multi-user isolation, installers, AI planning, and scheduling are separate future phases.

## Developer checks

Run `python -m pytest -q` from the project root.

Run `npm run test:ui` and `npm run build` from `apps/web`.

The optional rendering fixture is `python tests/mobile-browser-check.py`.

It uses mocked API responses and requires Playwright Chromium or an executable path in `PC_ASSISTANT_TEST_BROWSER`.

Generated fixture screenshots are written to a temporary directory.
