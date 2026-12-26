# Stage 5 device acceptance

Status: pending live device execution.

Run readiness first. Resolve local blockers before testing website actions.
Use short, disposable messages and a harmless sample file. Check the PC after every unconfirmed submission.

## Test environment

Record these details locally before testing:

- Windows version and Chrome version:
- Android version and phone browser version:
- PC Assistant release displayed by readiness:
- AudioRelay connection mode and selected Windows input:
- Date and tester:

Do not include pairing codes, cookies, keys, private transcripts, or personal recordings in shared reports.

## Acceptance matrix

For each case, replace Pending with Pass or Fail. Record the observed result and reproduction steps.

| ID | Action | Expected result | Result |
|---|---|---|---|
| A01 | Open the dashboard through private phone access | Pairing and connection work; dashboard status updates. | Pending |
| A02 | Open an enabled website without selecting an input | Composer stays closed until explicit input selection. | Pending |
| A03 | Click ChatGPT's message input | Composer appears with loading feedback before supported actions become available. | Pending |
| A04 | Switch to a disabled website or page without input | Previous composer closes; stale actions cannot affect the old target. | Pending |
| A05 | Switch between two ChatGPT tabs, Gemini, and WhatsApp | Each explicit input selection receives its own context; stale controls disappear. | Pending |
| A06 | Click ChatGPT Dictate through the phone | Dedicated voice view opens; supported website state and optional local copy remain distinct. | Pending |
| A07 | Pause, review, and resume a copy | Preview plays committed audio; duration advances only during local capture. | Pending |
| A08 | Finish dictation without sending | Transcription appears on the PC; original local copy saves separately. | Pending |
| A09 | Finish dictation and send | Transcription becomes ready before one submission; inspect the outgoing PC message. | Pending |
| A10 | Switch tabs during slow transcription | Invalidated website actions stop; the original draft remains owned and preserved. | Pending |
| A11 | Start dictation directly on the PC, then select its input | Supported state is observed; local capture starts only from the explicit copy action. | Pending |
| A12 | Record in tab A, pause, then start in tab B | Separate drafts remain available; one physical input captures at a time. | Pending |
| A13 | Return to tab A and explicitly resume its draft | Resume controls the selected draft; tab B's copy is not overwritten. | Pending |
| A14 | Start a ChatGPT voice conversation | Call mute/end remain separate from dictation completion and prompt submission. | Pending |
| A15 | Use Gemini speech input and WhatsApp voice recording | Available site-specific actions follow observed transitions; unsupported controls remain absent. | Pending |
| A16 | Choose a phone file from the selected website | Correct website preview receives the file without a manual PC mouse click when supported. | Pending |
| A17 | Resolve an ambiguous attachment menu | Up/Down selects an item; Enter activates the focused item; Escape closes the menu. | Pending |
| A18 | Choose an approved PC file | Selection stays bound to the original request; check the website attachment preview. | Pending |
| A19 | Request a phone file while viewing Files or Media | Global chooser appears above the dashboard without manual navigation. | Pending |
| A20 | Request a file in another tab during voice capture | File prompt appears; voice draft follows its independent context watchdog without being discarded. | Pending |
| A21 | Keep two attachment requests pending | URLs and tokens remain distinct; cancelling one preserves the other. | Pending |
| A22 | Receive an attachment request during touchpad drag | Touchpad exits, drag releases, and the chooser becomes usable. | Pending |
| A23 | Transfer a file while switching selected PC inputs | File transfer does not block context updates; stale commands remain rejected. | Pending |
| A24 | Open and exit the composer touchpad | Surface fills the screen; exiting restores composer scrolling and typing. | Pending |
| A25 | Type in portrait and landscape | Essential PC keys remain visible; phone typing and shortcuts affect the selected field. | Pending |
| A26 | Record longer than six minutes | Segmented Opus copy saves without the old PC audio-copy size limit. | Pending |
| A27 | Disconnect AudioRelay or disable its input | Clear local capture diagnostic appears; drafts remain available. | Pending |
| A28 | Refresh or disconnect the phone during a draft | Draft ownership survives; reconnect and inspect or resume explicitly. | Pending |
| A29 | Restart the companion after interrupted capture | Committed audio is recovered; preserved partials remain recoverable where supported. | Pending |
| A30 | Open the same dashboard on another paired device | Draft ownership and desktop lease prevent conflicting control. | Pending |
| A31 | Let an attachment request expire | Expired token is refused; a new request requires an explicit user action. | Pending |
| A32 | Complete Android file selection, then cancel another picker | Successful target remains correct; cancellation does not send another tab's file. | Pending |

## Failure record

Duplicate this block for each failure:

```text
Case ID:
Readiness check failures:
Website and action, without private conversation contents:
Steps taken:
Expected behavior:
Observed behavior:
Exact visible error:
Approximate delay:
Phone browser and Windows Chrome versions:
Attachment source or audio input category:
Did the draft remain in Media:
Did any unintended message submit:
```

Attach the readiness JSON and a cropped screenshot if needed.
Do not send the full data folder, profile folder, secrets, or private recording files.

## Acceptance rule

Mark Stage 5 complete only after live device results are recorded for applicable cases.
Describe unsupported website cases and unresolved failures explicitly.
Passing readiness, simulated fixtures, or local-page browser tests does not satisfy this rule.
