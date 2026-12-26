# Phase 2.3 upgrade

This package adds Windows desktop mouse and keyboard control to the existing private connection. Saved pairing data stays in D:\PC-Assistant-Data. No new model, GPU driver, Node installation, or Tailscale configuration is needed.

1. Stop the running assistant with Ctrl+C in its server PowerShell window.
2. Extract this ZIP into a temporary folder. Copy the contents of its PC-Assistant folder into D:\PC-Assistant, replacing existing files. Do not delete D:\PC-Assistant-Data or the existing .venv folder.
3. Run in PowerShell:

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

4. Keep Tailscale connected on PC and phone. Reload https://sufiwin11.tail0fae6e.ts.net/ in the phone's existing paired Chrome browser. The header should say PHASE 02 · v2.3. If old content remains, close the tab and reopen it; do not clear cookies.
5. Unlock the PC, open a blank Notepad document, and focus its text field. On your phone tap Take control. Slide one finger on the pad. Test sliding and tap-to-click, then Expand touchpad. Exit touchpad returns to the dashboard. Rotate the phone to use portrait or landscape. Test the visible click/scroll buttons.

Type Sufian, then Good in the Live keyboard field. Text is sent automatically to the focused PC app. Test backspace and correcting a word. There is no Send text button. The field holds up to 128 characters per typing session; use Clear phone buffer to start another session without erasing PC text.
6. Start drag holds the left button until End drag, Release, STOP input, disconnect, or heartbeat expiry. End drag before clicking other buttons.
7. STOP input works from any paired dashboard. A PC-side emergency command is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Owner.ps1 stop
```

Only one remote connection can control the desktop. A second phone/tab must wait or stop the current session. A connection that loses control must explicitly take control again. No input is queued for replay after reconnection. Closing/hiding the phone page releases control; a lost heartbeat expires after six seconds. Restarting the server resets control but preserves pairing.

## Practical limits

This is a shared desktop remote touchpad, not an independent Windows desktop. Physical PC input remains active and can affect remote work. Coordinate usage. There is no PC screen stream in this phase, so use it while you can see your monitor. Dedicated browser automation, AI instructions, voice, scheduling, tray startup, and screen streaming are not implemented here.

Run Start.ps1 as your normal Windows user. Elevated apps, UAC prompts, the Windows sign-in/lock screen, and Ctrl+Alt+Delete are outside this prototype's supported controls. Windows SendInput follows integrity-level restrictions: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput

## Verification

Backend tests cover pairing persistence, protocol/origin/CSRF boundaries, revocation, input validation, sequence replay rejection, exclusive lease ownership, timeout, stop and socket disconnect. Frontend static export is built and type checked. Physical Windows input and Android touch must be verified on the user's devices; this package has not been executed on Windows in the build workspace.

## Version 2.1 changes

Full-screen touchpad (with fixed-screen fallback when the browser declines fullscreen), tap-to-left-click with movement threshold, visible controls, exit/stop buttons, and responsive rotation. Browser/Android system navigation remains available; this is not kiosk locking.

Live typing synchronizes changed suffixes, including Android composition/autocorrect, using bounded acknowledged edits. ASCII uses virtual keys for the foreground application's keyboard layout. Other text uses Unicode input. Characters are paced so a word is not injected as a single rapid burst. Acknowledgement confirms the input adapter finished, not that an application rendered the text correctly.

Do not move the PC text cursor or switch fields during a typing session. Clear the phone buffer after external edits. Complex emoji/grapheme deletion can differ between PC apps. Lost connection or missing acknowledgement stops typing without automatic replay; inspect PC text before starting again.

## Version 2.2 flicker fix

Version 2.1 changed the disabled state of every remote-control button while each live typing transaction was pending. The disabled opacity made buttons repeatedly dim and brighten. Its typing helper also changed length, potentially shifting the mobile page. Version 2.2 keeps button appearance and helper text stable. Input ordering is guarded internally without toggling visual state on each letter. The remote controls are memoized with stable transport callbacks and unchanged control status objects are reused. Focus is not reset on acknowledgements.

To verify: focus Notepad on the PC, focus Live keyboard on Android, type Sufian Good slowly and then rapidly. Check that the phone controls do not flash, the keyboard remains open, and PC text is correct. Android hardware/browser validation remains required.

## Version 2.3 mobile app experience

Buttons and touchpad suppress browser selection/context menus; editable fields keep normal selection and copy/paste. Compact phone spacing and larger touch targets keep controls prominent. The manifest now includes standard 192/512 PNG icons and standalone launch metadata.

On Android Chrome, open the private HTTPS dashboard, then use the three-dot menu: Add to Home screen / Install app (wording varies). Launch from the resulting icon. Check whether it opens without the address bar; Chrome may offer a shortcut instead of installation on some configurations. Tailscale and a running PC companion are still required. If standalone launch asks to pair, approve it once through the usual owner flow. Offline controls and background microphone are not enabled.
