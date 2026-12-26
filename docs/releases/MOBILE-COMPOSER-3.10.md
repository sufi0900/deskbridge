# Version 3.10: website access, mobile composer and voice copies

## Upgrade from 3.9

1. Stop the ORIGINAL server with Ctrl+C. Replace files under D:\PC-Assistant, preserving .venv and D:\PC-Assistant-Data.
2. Run Setup.ps1 once. It installs sounddevice, a Windows audio-capture dependency; no new virtual driver or model is installed. Restart Start.ps1.
3. Open chrome://extensions, Reload the existing extension. Reload the website pages. The extension now has a popup; its button no longer toggles a single tab.
4. On ChatGPT, click the extension icon, then Enable this website. Accept the site-specific Chrome permission. Repeat once for each other website you want enabled. New visits and tabs on that exact scheme/hostname are enabled automatically. Different subdomains remain separate. Disable this website revokes the site permission and disables existing tabs. Chrome permission removal is also respected.
5. Refresh the private HTTPS dashboard on your phone. Check v3.10. Keep AudioRelay's existing working microphone connection.

## Mobile composer

Use the touchpad to click a supported PC message input. A composer sheet opens on the phone, with labelled icon buttons, keyboard and a compact touchpad. Close returns to the dashboard; the next PC input click can reopen it. The PC tab must stay foreground. Typing uses the existing acknowledged input channel and requires Take control. New input-focus sessions reset the phone typing component.

Buttons retain the website's actual labels. A microphone icon may mean dictation, a voice message or a live call; check its label. Pause/resume buttons appear only if the website exposes them. The phone does not invent recording state or a universal Gmail voice-message button. Gmail email composition and Google Chat inside Gmail are different products/workflows; Google Chat features can depend on account eligibility and framing. Native WhatsApp remains outside Chrome.

Plus/attachment offers phone or PC storage. When plus opens an attachment menu, the extension advances ONE clearly labelled Upload files / Photos and files entry if it is the only matching choice. It never selects between several entries. Direct HTML file input click/showPicker calls now go through the source chooser as well. From phone uses the existing authenticated phone picker. From PC still needs a real touchpad click on the PC chooser's From PC button to satisfy native-picker user activation. The file dialog stays on the PC.

Custom or iframe-based pickers, file-system APIs such as showOpenFilePicker, unlabeled controls and site-specific trusted-click requirements may remain unsupported. Gemini and Messenger label matching/interception have been broadened, but real account layouts are not available in this build environment. Do not interpret this as verified support for every website.

## Compact touchpad fix

Pointer capture previously kept moving the PC cursor after the finger left the small pad. The compact pad now checks its bounds on movement and release, releases capture at the edge, ends an active drag, and requires a new touch to resume. Expanded mode retains its intended larger interaction area.

## Voice copy: waveform, timer, playback and history

Open Voice copy & recent notes. Click Find PC recording inputs and explicitly select Virtual Mic for AudioRelay (the same input your PC website uses). Start copy captures this PC input in shared WASAPI mode, not the phone microphone. This avoids competing with AudioRelay for Android mic access. It does not change Windows defaults, stop AudioRelay, or control the website. Verify simultaneously that the website receives sound and the copy's audio level responds. If the device refuses shared capture, the error is shown; do not enable exclusive mode as a workaround.

The graph is a live history of the selected input's measured audio level. The timer is this copy's captured duration, not the website's reported duration. Pause/resume affects this copy only. Stop & save on PC finalizes a WAV. Playback on the phone provides the browser's native play/pause and seek controls. Save to phone downloads it. WAVs are already saved on the PC in approved Workspace / Voice-notes. Latest 12 are kept; older generated copies are removed. Download notes you want to retain permanently. Five minutes / 20 MiB per copy; at the limit capture pauses and asks you to stop/save.

Optional Link this copy to dictation/voice-message button attempts starts/pauses/resumes/stops the copy when matching website actions are queued. It is disabled by default and excludes live-call buttons. This is not verified website-state synchronization: a rejected website click or a physical PC action can make the states differ. Check the PC; stop the copy explicitly if necessary. Send finalizes a running linked copy but does not attach that WAV to the website. Nothing automatically publishes the WAV.

Android 11's capture-priority rules can silence one ordinary app when another opens the microphone. Therefore the dashboard does NOT open getUserMedia for this live-copy path. The separate Media recorder still exists for independent recordings; do not run it alongside AudioRelay expecting both to receive the phone mic. PC shared-input behavior still requires actual hardware acceptance.

## Tests to run on your devices

- Enable ChatGPT once. Open two new ChatGPT tabs and reload: no per-tab enable step should be needed. Disable the website and confirm controls/pickers return to normal.
- Click a message input: composer opens. Close; click it again: composer reopens. Type a harmless sentence, click another PC input, and verify a clean phone typing buffer.
- Check dictation, actual pause/stop labels, plus-to-upload completion, and both storage choices. Verify attachment preview before sending.
- Move a finger outside the small pad: cursor stops immediately. Re-entry without a new touch must not move it. Expanded mode still moves normally.
- Record a ten-second copy while website dictation receives the AudioRelay mic. Confirm both receive the same speech. Stop, seek/play on the phone, download, and inspect the PC WAV.
- Try Gemini / WhatsApp Web / Messenger separately. Report actual missing button labels or a screenshot; untested layouts must not be called supported.

## Research

https://developer.android.com/media/platform/sharing-audio-input describes Android 10/11 capture competition, including silence delivered to one ordinary app.
https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts documents persistent dynamic content-script registration and execution worlds.
https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions describes optional website permissions.
https://python-sounddevice.readthedocs.io/en/0.5.3/api/platform-specific-settings.html documents WASAPI shared/exclusive settings.
https://support.google.com/chat/answer/14763931 documents voice messages in Google Chat, including access through Gmail; it does not establish a universal microphone button for email composition.

This build is verified with simulated DOM/audio tests and a production build. Real Windows audio, Chrome permissions and individual live website layouts require the acceptance checks above.
