# PC Assistant voice and input repair plan

Status: investigation complete; proposed implementation, not a repaired release.
Baseline reviewed: v3.18. Production code was not changed during this investigation.

## Findings and confidence

| Problem | Evidence | Conclusion |
|---|---|---|
| Local copy cannot start | User reports an unanticipated host error; code opens an independent sounddevice RawInputStream. | Windows capture opening fails. The exact driver cause requires host diagnostics. |
| ChatGPT still hears speech | User reports successful website input while local capture fails. | Website and copy currently use separate capture paths. |
| Failed copy appears active | Backend recording means a draft exists. Composer also labels any associated draft as recording. | Confirmed state-model defect; draft existence is not active capture. |
| Pause or send remains loading | Device shutdown and worker joins run inside serialized operations. Worker waits can reach twelve seconds, then another five seconds. | Confirmed blocking path. It plausibly contributes to loading, but does not prove every reported delay. |
| Resume retries a failed device | Resume opens a new capture stream after pause. | The same driver problem can repeat on every resume. |
| Local pause does not pause ChatGPT | The composer falls back to local pause when no website pause control is discovered. | The current action is intentionally independent, contrary to the requested coupled experience. |
| Send completes only one side | Website commands and local finalization have separate outcome and timeout paths. | A coordinated operation needs explicit results for both destinations. |
| Keyboard text carries between tabs | Global Remote has no target identity. Its typing messages have no website field binding. | Confirmed global-keyboard isolation gap. Composer remounting already handles some selected-input changes. |
| Gemini attachment ambiguity | Screenshot shows Attachment menu is ambiguous. Code rejects multiple visible menus. | Confirmed failure path; it does not retain a universal navigation fallback. |
| ChatGPT has no attachment input | Screenshot shows No attachment input was observed. Code only shows arrows for recognized menu items. | Confirmed limitation of DOM-only discovery. |

The screenshots show attachment failures, not the full audio diagnostic.
The PortAudio code, host-specific code, selected endpoint, format, and driver state are still needed for precise device diagnosis.
Possible contributors include endpoint availability, device contention, sample format, channel configuration, and buffering requirements.
None should be presented as the confirmed cause without a probe.

## Recommended architecture

Use the website's existing browser microphone stream as the preferred source for website voice copies.
Record that same stream through MediaRecorder, rather than opening a second Windows capture device.
The phone remains the control and preview interface. The PC stores the archive.
AudioRelay remains the microphone transport if that is how the website receives phone audio.

This is a proposed architecture. Live-site support must be proven before replacing the existing default capture path.
Some websites use speech APIs or embedded frames without exposing an interceptable MediaStream.
Those sites need a clearly identified fallback, not a false synchronized state.

### Stream capture and ownership

- Install an opt-in MAIN-world audio hook before enabled website scripts request microphone access.
- Preserve the original getUserMedia result, permissions, errors, and cleanup behavior.
- Associate observed audio tracks with profile session, tab, frame, document, and stream generation.
- Start recording only after an authorized copy request binds an owner and recording ID.
- Do not capture all website microphone sessions merely because the hook is installed.
- Record the selected audio track through MediaRecorder and measure actual levels through Web Audio.
- Prefer supported Opus formats and a requested low voice bitrate. Inspect actual format and output size.
- Show copy readiness only after the recorder starts and actual audio or track events confirm its state.
- Capture from now when the website session was already active. Never invent earlier audio.
- If the hook arrived too late, request a deliberate website recording restart or use the explicit fallback.
- Preserve prior API wrappers where possible. Avoid silently replacing website implementations.
- Treat MAIN-world messages as untrusted data. Authorization remains in the extension worker and companion.
- Frame, origin, document, owner, stream generation, and recording ID must be validated for every operation.

### Archive transport

- Stream encoded chunks through a dedicated audio lane. Keep control and file-transfer lanes independent.
- Use recording ID, operation ID, generation, chunk sequence, fragment index, size, and checksum.
- Fragment payloads within native messaging and companion limits. Never raise general message limits without separate audio validation.
- Persist acknowledgements and bounded pending chunks. Retries resend unacknowledged chunks, not website actions.
- Append one recording's ordered container bytes to its own spool file.
- MediaRecorder timeslice chunks are not assumed to be independently playable files.
- Preserve initial headers and container ordering. Remux validated complete or recoverable audio into the existing archive format.
- Avoid concatenating arbitrary independent WebM fragments as if they were one complete file.
- Commit metadata atomically. Keep incomplete originals when recovery cannot finish.
- Keep memory bounded by backpressure and local spool limits, not total recording duration.
- On disk exhaustion, stop recording with a visible error and preserve committed content.
- Serve previews from committed PC data with range support. Do not accumulate the entire recording in phone memory.

### Explicit session model

Each recording stores:

```text
recording_id
owner_device
profile_session
browser_tab
frame_id
document_id
conversation_binding
stream_generation
input_generation
capture_source
copy_state
website_state
operation_id
revision
acknowledged_chunk_sequence
active_audio_duration
preview_revision
archive_state
last_error
```

Do not use input focus generation as the permanent recording identity.
Focus generation protects a current command. A recording identity survives supported focus changes within its conversation.
When a conversation cannot be identified safely, keep the immutable document/session binding and require explicit relinking.

Copy states:

```text
idle, preparing, starting, recording, pausing, paused,
resuming, finalizing, saved, interrupted, failed
```

Website states remain independent:

```text
unknown, idle, recording, natively_paused,
muted_by_assistant, finishing, completed, cancelled
```

A failed draft is not recording. A muted website is not natively paused.
Controls use source events, operation results, and state revisions, not draft existence or a successful HTTP response alone.

## Coupled control rules

| Action | Local copy | Website | Failure behavior |
|---|---|---|---|
| Start | Prepare and bind recorder before speech begins where possible. | Start selected website voice session and observe its stream. | Report the failed side; never show both as recording without evidence. |
| Pause with native support | Pause recorder and flush pending chunks asynchronously. | Activate exact native pause and verify transition. | Preserve copy; show partial completion explicitly. |
| Pause without native support | Pause recorder. | Disable the exact owned microphone track when supported. | Label website microphone muted. Do not claim the website timer paused. |
| Resume | Resume the same recording ID. | Restore the owned microphone track or exact native resume. | Keep draft paused if its source ended; require explicit restart and linkage. |
| Finish and send | Freeze capture and enqueue finalization. | Finish dictation, wait for transcription, then submit once when requested. | Save copy independently; unknown website submission is never retried automatically. |
| Finish without send | Finalize the copy. | Complete dictation without submitting the prompt where supported. | Report results separately. |
| Cancel website | Stop future capture and preserve the local draft. | Invoke supported cancellation for that exact session. | Already submitted messages cannot be undone through recording cancellation. |
| Delete local copy | Available separately in Media with confirmation. | No website action. | Never silently delete audio during cancel, resume, or tab switching. |

The normal recording interface should not offer destructive local cancellation after audio exists.
Website cancellation and local deletion must be separate actions.
After resume, pause/resume and finish remain available; recorded audio remains preserved.

Disabling an audio track supplies silence. It does not force ChatGPT to adopt a native pause state.
If a site stops its stream after silence or completion, resume must detect that ended source.
Ending dictation and restarting is not advertised as seamless pause/resume.

### Operation coordinator

- A single coordinator owns copy and website transitions for each recording.
- Commands include immutable recording and target IDs, expected revision, and an idempotency key.
- Return an operation ID promptly. Publish starting, pausing, finalizing, completed, or failed through status events.
- Do not hold HTTP responses until encoder shutdown or final archive remux completes.
- Make duplicate local commands idempotent. Never replay uncertain website submission.
- Apply bounded deadlines to each phase and expose which phase timed out.
- Release UI busy state on terminal outcomes, timeout, disconnection, and component cleanup.
- Once capture is paused, preserve that fact even if preview generation remains pending.
- Route operations by recording ID, not the currently selected phone draft.
- A late result for tab A updates A's card, not tab B's open composer.
- Measure actual state-change latency. Treat speed goals as acceptance targets, not zero-delay guarantees.

## Multiple conversations and profiles

Support many retained drafts, with one default foreground recording receiving live microphone speech.
New speech must not enter several chats accidentally.
A conversation switch pauses or mutes the previous managed session without deleting its draft.
An attachment prompt temporarily overlays the interface without changing recording ownership.

| Scenario | Required handling |
|---|---|
| Start A, pause, start B | Retain A; bind B to a separate recording. |
| Return to A | Show A's draft and explicit resume readiness. Never display B's timer. |
| Switch while A is starting | Cancel stale dispatch; resolve A's pending operation without affecting B. |
| Switch while A is finalizing | Let A's archive finish in the background; block sending to B. |
| PC starts voice first | Observe the source. Record only from an authorized start-copy request or an explicit configured auto-copy policy. |
| PC pauses or ends recording | Update website state from stream and adapter events; preserve copy independently. |
| Two Chrome profiles | Keep independent stream identities and foreground arbitration. |
| Several streams in one tab | Require an exact binding. Ambiguity does not select the first stream. |
| Browser reload | Mark the old stream ended; keep its archive and draft. |
| Browser closes | Preserve committed chunks and finalize or mark interrupted. |
| Phone disconnects | Follow the selected continuation policy; no draft ownership transfer. |
| Companion restarts | Recover spools and operation metadata; do not automatically resend website actions. |
| Microphone permission revoked | Stop or mark failed; keep committed audio. |
| AudioRelay loses signal | Show low or absent source levels separately from recorder failure. |
| Another paired phone acts | Enforce owner and desktop lease; reject conflicting operations. |
| User presses send twice | One local finalization and at most one intended website submission. |
| Old acknowledgement arrives | Ignore stale generation or update only its original operation. |

## Windows fallback capture

Keep the existing PC recorder for standalone copies and sites without accessible streams.
Its repair is still necessary, but it should not determine whether a supported browser-stream copy works.

- Enumerate exact endpoint and host API. Retain an explicit user-selected device.
- Probe a real stream opening. check_input_settings success is not a recording-start guarantee.
- Test host-selected block sizing before a fixed callback block.
- Negotiate supported native format, channels, sample rate, and conservative latency.
- Keep shared mode. Do not silently switch devices or claim the first fallback is the intended microphone.
- Record the full PortAudio and host-specific error in local diagnostics.
- Introduce bounded recovery and a device test showing actual sample arrival and levels.
- Reuse one source where feasible instead of reopening it on every pause.
- If a paused source stays open, clearly indicate microphone access and stop it on release or permission withdrawal.
- Refactor shutdown and encoding completion out of long-held state locks.

## Keyboard isolation

The phone typing buffer is a session buffer, not the PC field's actual text.
That distinction must remain visible and explicit.

- Bind both global and composer keyboards to profile, document, field, and input generation.
- Clear the displayed buffer and pending edits on a new target by default.
- Preserve optional phone drafts separately. Restore only through a deliberate action for the same target.
- Stop pending typing after a target changes. Do not replay its suffix on the new PC cursor.
- Prefer extension-targeted editing for supported website fields, with exact element and selection validation.
- Add adapters for controlled text fields and contenteditable editors. Refuse unsupported edits rather than guessing.
- Keep physical desktop typing as an explicit fallback with foreground validation and control ownership.
- If an unsupported native field cannot be identified, expose an unbound mode and require explicit buffer reset or new target selection.
- Verify IME composition, emoji, backspace, selection changes, mid-word editing, and out-of-order acknowledgements.

## Universal attachment navigation

Show Up, Down, Enter, and Escape immediately after the user chooses attachment navigation.
Their visibility must not depend on successful file-input or menu-item discovery.
Availability of the navigation UI does not guarantee a menu exists or a chosen item accepts files.

Use two paths:

1. Semantic path: resolve the trigger's linked menu, focused menu, or a unique relevant newly opened surface.
2. Native keyboard path: dispatch real PC keys under the control lease and exact foreground validation.

Prefer exact aria-controls relationships before counting every visible menu on the page.
Recognize relevant menu, listbox, popover, and scoped option/button patterns where evidence supports them.
Do not scan unrelated menus and choose the first available element.
Synthetic DOM key events are not treated as equivalent to native keyboard input.
Enter activates a focused control; it is not universally equivalent to a left mouse click.

If the trigger is missing, keep navigation visible and offer keyboard or touchpad access to open the PC menu.
Do not invent a universal attachment shortcut.
If no menu is verified, require explicit user confirmation that the intended PC menu is open before enabling native Enter.
This prevents an Enter fallback from accidentally submitting the chat prompt.

After activation:

- Bind the resulting chooser to its original document, request, and owner.
- Use exact intercepted file input or supported chooser evidence for phone transfer.
- Offer phone versus approved PC sources through the global chooser.
- Preserve the arrow panel on ambiguity or detection failure, with visible fallback status.
- Disambiguate several menus through focus, trigger linkage, or explicit choice.
- Never repeatedly click upload entries or infer completion solely from a click.
- Respect unsupported native pickers, directory requests, permissions, and website limits.

## Implementation sequence

| Stage | Deliverable | Acceptance gate |
|---|---|---|
| 1 | Diagnostics and a browser-stream proof of concept | Demonstrate capture from an existing real or simulated site stream without opening another device. |
| 2 | Recording state and asynchronous operation coordinator | Failed starts cannot show active capture; pause and finalization cannot trap the interface indefinitely. |
| 3 | Bound stream recorder, chunk transport, preview, and recovery | Ordered, bounded, recoverable archives with exact recording ownership. |
| 4 | Coupled pause/resume/finish and draft preservation | Native pause versus managed mute remains truthful; no automatic submission replay. |
| 5 | Per-target keyboard sessions | No buffer or pending edit leaks between selected inputs. |
| 6 | Always-visible attachment navigation and native fallback | Missing or ambiguous DOM discovery does not remove navigation controls. |
| 7 | Combined regression and live acceptance | Validate supported websites, profiles, Android controls, and AudioRelay before claiming completion. |

## Test requirements

- Simulated getUserMedia streams with start, silence, levels, native pause, ended tracks, and permission errors.
- Recorder errors, unsupported MIME types, source replacements, delayed first samples, and header-preserving chunk recovery.
- Duplicate chunks, missing sequences, checksum mismatch, out-of-order chunks, and transport reconnection.
- Pause/resume cycles repeated twenty times without changing recording identity.
- A to B to C to A conversation switches during start, pause, and finalization.
- Browser profile switching and duplicate tab/document identifiers.
- PC-started recording before and after hook installation.
- Phone refresh, browser close, companion restart, low disk space, and lost AudioRelay signal.
- Multiple selected inputs and IME typing with delayed acknowledgements.
- Menus without ARIA labels, several unrelated menus, non-file entries, and no attachment trigger.
- Native Enter refuses an unverified menu; verified navigation activates once.
- Website transcription timeout saves the copy but never automatically retries send.
- Cancel after resume preserves local audio; deletion remains a separate Media action.

Device acceptance must record actual Windows audio diagnostics and observed site capabilities.
No test should infer universal support from mocked labels alone.

## Research references

- MediaRecorder records a provided MediaStream: https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/MediaRecorder
- Recorder pause: https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/pause
- Recorder resume: https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/resume
- Track enabled state and silence: https://developer.mozilla.org/en-US/docs/Web/API/MediaStreamTrack/enabled
- Chrome content-script execution worlds and timing: https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts
- WASAPI settings: https://python-sounddevice.readthedocs.io/en/0.5.3/api/platform-specific-settings.html
- Stream configuration and block sizing: https://python-sounddevice.readthedocs.io/en/0.5.3/api/streams.html

These APIs establish feasibility of the building blocks, not compatibility with every third-party website.
