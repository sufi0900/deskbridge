# PC Assistant: regression investigation and recovery architecture

**Reviewed:** 7 October 2026  
**Baseline:** current v3.12 source in `review/PC-Assistant`  
**Scope:** investigation, architecture, use cases, and implementation plan. Application changes are deferred to the next step.

## 1. Conclusion

The reported failures have concrete architectural causes. Several were reproduced against the current source with controlled fixtures.

The application combines remembered input focus, generic website button discovery, and one global audio recording. These states can disagree during tab changes.

A successful JavaScript click currently counts as success. It does not establish that dictation started, a file chooser opened, or submission completed.

Polling also creates delays and stale displays. Attachment transfers share the extension's serialized native messaging path with control snapshots.

The correct repair needs explicit target identity, observed website state, independent recording sessions, and immediate browser lifecycle events.

The mobile redesign should follow these foundations. Additional visual changes alone cannot resolve the regressions.

The Windows audio error remains unconfirmed. Its exact exception, device configuration, and host details require diagnostics on the real PC.

No production code was changed during this investigation. Scratch reproductions exercised existing components and backend classes.

## 2. Evidence and limitations

| Evidence | Result | Confidence |
|---|---|---|
| Content-script focus reproduction | Focus changed `1 → 0 → 1` without another input click. | Reproduced with JSDOM against current source. |
| Composer reproduction | The dialog remained open after the active context list became empty. | Reproduced with React against current source. |
| Cross-tab voice reproduction | Starting tab B reused tab A's paused `0:42` timer. No local start or resume occurred. | Reproduced with React and mocked transport. |
| Stereo recording reproduction | The 20 MiB limit paused writing after 109 seconds. Capture remained open and history stayed empty. | Reproduced with the real archive class and simulated audio stream. |
| Explicit stop after limit | The recording saved only after an explicit Stop, producing a 20,928,044-byte WAV. | Reproduced with simulated audio. |
| Context ordering reproduction | Two snapshots could both claim selected input. The older context appeared first. | Reproduced with the real context bridge. |
| Attachment, transport, and ownership review | Identified menu races, weak outcome checks, serialized transfers, and global recording ownership. | Confirmed source behavior; website-specific effects require live tests. |
| User's Windows stream failure | Approximate reported text: `Error starting stream: NTCP8 Host Error`. | User report; exact error code is unavailable. |
| Current ChatGPT, Gemini, WhatsApp behavior | Their actual DOM, permission prompts, and recording transitions were not exercised here. | Must verify on the user's signed-in Windows browser. |

Earlier passing tests established basic mocked behavior, builds, and permission checks. They did not establish real website compatibility or Windows audio stability.

The focused reproductions explain several symptoms. They do not prove every reported failure has the same cause.

## 3. Defect register

Priority definitions: P0 risks cross-target actions or lost recordings. P1 blocks core flows. P2 affects usability or performance.

| ID | Priority | Current cause and location | Proposed correction |
|---|---|---|---|
| B01 | P0 | `content.js` remembers `selectedField` and `focusVersion` across tab visibility changes. | Invalidate actionable selection on activation changes. Require a new qualifying input interaction. |
| B02 | P0 | `worker.js` has no authoritative tab activation, removal, navigation, or window-focus event flow. | Maintain one foreground browser context using Chrome lifecycle events. |
| B03 | P0 | `WebsiteControls.tsx` falls back to `active[0]`. Context ordering is not foreground authority. | Render only the backend's explicit active target. |
| B04 | P1 | The composer opening effect returns when no context exists. It does not close the sheet. | Transition to no-input or unsupported state, removing actionable stale controls. |
| B05 | P0 | `voiceView`, local recording status, and waiting actions are global. They lack recording ownership by tab. | Bind each recording and command to an immutable context and recording ID. |
| B06 | P0 | Starting another website checks only whether any global copy exists. | Create or explicitly resume the correct session. Never infer ownership from `recording=true`. |
| B07 | P0 | Pause, resume, cancel, and finish can operate another tab's global copy. | Validate recording ownership and expected revision before every operation. |
| B08 | P0 | `clicked=true` is produced after `el.click()`, without observing the requested state. | Separate attempted clicks from verified effects and unknown outcomes. |
| B09 | P1 | Generic scanning searches nearby buttons. Voice panels can live outside the input's form. | Use website adapters with state-specific roots and portal discovery. |
| B10 | P0 | Generic `stop`, `send`, and microphone labels combine unrelated actions. | Distinguish generation stop, dictation finish, message send, voice-call end, and native voice-note send. |
| B11 | P1 | Menu matching requires narrow, complete text matches. Additional shortcut text or localization can prevent matches. | Use accessible names, structural relationships, and adapter-specific menu identification. |
| B12 | P1 | Attachment handling clicks a menu item, then immediately checks scoped file inputs. | Observe asynchronous chooser/input creation until a bounded deadline. |
| B13 | P0 | A unique file input inside a broad scope is assumed to be correct. | Prove its relationship to the selected composer. Refuse ambiguous inputs. |
| B14 | P1 | Phone selection requests render inside the open composer body. | Mount a global request coordinator independently of dashboard tabs and composer visibility. |
| B15 | P0 | Attachment completion checks connectivity and URL, but not a full input generation identity. | Bind requests to document, route, input, and request generations. |
| B16 | P1 | File assignment dispatches change events, then announces success without website acceptance evidence. | Verify attachment preview or explicit accepted state. Otherwise report unconfirmed. |
| B17 | P1 | `VoiceArchive` saves uncompressed PCM WAV with 20 MiB and five-minute limits. | Encode compact speech audio, stream to disk, and separate transfer limits from recording policy. |
| B18 | P0 | Reaching a recording limit pauses writing without finalizing the recording. | Finalize recoverable data automatically and publish a clear partial-save result. |
| B19 | P0 | Saving deletes recordings beyond the newest twelve. | Make twelve a recent-history display limit. Use an explicit retention policy for deletion. |
| B20 | P1 | Audio callback writes disk data, allocates arrays, computes levels, and acquires a shared lock. | Move disk writes, encoding, preview, and analysis off the callback. |
| B21 | P1 | Preview reads the complete WAV while holding locks shared with capture. | Serve bounded previews from committed segments or independently generated preview files. |
| B22 | P1 | Capture startup precedes website action dispatch. Device failure can delay the website flow. | Open the dedicated UI immediately. Coordinate website and copy startup with independent results. |
| B23 | P1 | Numeric device index plus name is treated as stable identity. | Resolve the current endpoint and validate capabilities at every open. |
| B24 | P1 | Audio errors are flattened into strings. | Preserve stage, PortAudio code, host error, endpoint, format, and recoverability. |
| B25 | P1 | Two-second extension polling, one-second mobile polling, and delayed acknowledgements accumulate latency. | Push context changes and action outcomes. Retain polling only for reconciliation. |
| B26 | P1 | Native messages and file chunks share one serialized queue. | Separate urgent control/state traffic from bounded attachment data transfer. |
| B27 | P2 | Composer touchpad is approximately 96 pixels high and lacks its own expansion entry. | Provide a full-height opt-in touchpad from the composer. |
| B28 | P2 | Essential desktop keys are hidden inside a collapsed shortcuts section. | Keep Enter, arrows, Tab, Escape, and Backspace visible in keyboard/menu modes. |
| B29 | P1 | Discovery failure and empty results appear as “no supported website buttons.” | Distinguish loading, ready, unsupported, disabled, disconnected, and discovery failure. |
| B30 | P0 | Snapshot changes can cancel pending actions, while acknowledgements only describe clicks. | Use revision-aware command records and observed effects. Resolve races explicitly. |

Relevant source files include:

- `chrome-extension/content.js`, `worker.js`, and `companion/native_host.py`.
- `companion/context_bridge.py`, `voice_archive.py`, and voice routes in `app.py`.
- `apps/web/app/WebsiteControls.tsx`, `VoiceSession.tsx`, `Remote.tsx`, and `NormalAttachments.tsx`.

## 4. Browser and audio constraints

### 4.1 Remote actions and browser activation

Calling `.click()` dispatches an action. It does not establish trusted user activation in the destination page.

Native `showPicker()` requires transient user activation. A phone gesture relayed asynchronously does not automatically supply that activation to desktop Chrome. [S1, S2]

This does not make every remote attachment flow impossible. An extension can offer its own source selector and transfer into a verified file input.

Website acceptance still requires testing. Some applications depend on different input paths, internal state, drag-and-drop, or trusted interactions.

The implementation should prefer a verified application-specific route. Where unavailable, offer controlled desktop input and a clear fallback.

Do not promise a universal remote native-picker bypass.

### 4.2 Up, Down, and Enter

The proposed menu controller is useful. However, Enter activates a focused menu item, rather than the item merely under the pointer.

Accessible menus generally support arrow navigation and Enter activation. Actual website implementations must be checked. [S3]

Provide Up, Down, Enter, Escape, and optional Left/Right for submenus. Display the focused item when reliably observable.

Keep a separate left-click control for pointer interaction. Do not label Enter as “mouse click.”

Desktop keys require the intended Chrome window in front and a valid control lease. Reject target changes during a menu sequence.

### 4.3 Browser lifecycle

Chrome provides tab activation events and separate updates when a tab URL becomes available. Window focus and navigation events add necessary context. [S4, S5, S6]

A tab ID alone is insufficient. Navigation creates different documents, while single-page route changes may retain the document.

Service-worker global variables can disappear when the worker stops. Reconstruct state from browser queries and authenticated backend reconciliation. [S7]

Persist durable settings and recoverable command metadata. Never restore a previously active input solely from persisted focus.

### 4.4 Real-time audio

The sounddevice callback must meet real-time deadlines. Its documentation advises against disk access, blocking calls, and unpredictable allocation. [S8]

The current callback violates that guidance through synchronous writes, calculations, and shared locking.

This is a credible source of glitches and contention. It does not establish the cause of the reported stream-open error.

### 4.5 Why short notes consume megabytes

PCM size is approximately:

`seconds × sample_rate × channels × bytes_per_sample + header`

| Format | Approximate bytes per second | Two-minute payload | Time to 20 MiB |
|---|---:|---:|---:|
| PCM, 48 kHz, stereo, 16-bit | 192,000 | 23.04 MB | 109.23 seconds |
| PCM, 48 kHz, mono, 16-bit | 96,000 | 11.52 MB | 218.45 seconds |
| PCM, 96 kHz, stereo, 16-bit | 384,000 | 46.08 MB | 54.61 seconds |
| Compressed speech, target 24 kbit/s | 3,000 | 360 KB | Depends on bitrate variation and container overhead. |
| Compressed speech, target 32 kbit/s | 4,000 | 480 KB | Depends on bitrate variation and container overhead. |

MB and KB here use decimal units. The existing limit uses MiB, equal to 1,048,576 bytes.

Opus provides speech coding across different target bitrates, including published 24 and 32 kbit/s examples. [S9]

These compressed sizes are estimates, rather than guaranteed file sizes or claims about WhatsApp's current implementation.

Compression and streamed storage address this issue directly. Cloud storage alone does not reduce recording size or fix capture failures.

## 5. Proposed architecture

Preserve the existing private PC companion, paired-phone authentication, optional website permissions, AudioRelay, Ollama, and Open WebUI.

Normal Chrome extension control and the dedicated Playwright browser remain separate browser backends. Their context identities must never collide.

### 5.1 Components and ownership

| Component | Responsibility | Must not infer |
|---|---|---|
| Extension lifecycle coordinator | Foreground window/tab, document changes, permissions, activation generations. | Which remembered input remains actionable after returning. |
| Content adapter | Explicit input selection, capabilities, website recording state, menus, and observed outcomes. | That a synthetic click proves success. |
| Native transport | Authenticated, identified messages, priority control traffic, reconnection. | Active browser context from message arrival order. |
| Backend context coordinator | Canonical active context, revisions, command journal, session ownership. | That equal origins identify equal tabs or conversations. |
| Audio engine | One physical capture stream, per-session segments, encoding, recovery, measured levels. | Website elapsed time or content recorded before capture began. |
| Attachment coordinator | Global pending requests, target binding, transfer progress, website acceptance. | That a source selection means attachment succeeded. |
| Mobile application state | Render canonical state, global request dialogs, session cards, explicit target labels. | Which tab owns audio from a global Boolean. |

```mermaid
flowchart TD
    B["Browser lifecycle and adapters"] --> C["Context and command coordinator"]
    M["Mobile application"] <--> C
    C <--> A["Audio session engine"]
    C <--> F["Attachment coordinator"]
    A --> D["Durable recordings"]
    F --> B
```

### 5.2 Context identity

Each actionable context needs these identifiers:

| Field | Purpose |
|---|---|
| `browserSessionId` | Separates Chrome sessions and browser backends. |
| `windowId`, `tabId` | Identifies the browser container. |
| `documentId`, `frameId` | Identifies the actual document and frame. |
| `routeRevision` | Invalidates targets when a single-page conversation or route changes. |
| `inputId` | Identifies the selected editable element within that document. |
| `activationEpoch` | Changes whenever foreground eligibility changes. |
| `inputSelectionEpoch` | Changes after an explicit qualifying input selection. |
| `controlsRevision` | Changes when actionable capabilities change. |
| `backendRevision`, `eventSequence` | Order state updates and reject delayed messages. |

The worker supplies browser identity from Chrome sender metadata. Page scripts cannot supply authoritative tab ownership.

Do not send text-field contents through routine discovery snapshots. Retain only identifiers, capability metadata, and necessary state evidence.

Optional transcript observation requires deliberate product design and permission. It should not become incidental logging.

### 5.3 Foreground and selection rules

1. A tab/window change immediately invalidates the previous actionable input generation.
2. The worker announces the new active container before waiting for content discovery.
3. An enabled page reports adapter readiness without opening the composer.
4. A new explicit input interaction grants a fresh selection generation.
5. The mobile sheet opens immediately in a loading state for that generation.
6. Observed capabilities replace loading indicators when available.
7. Late snapshots from previous generations cannot reopen or retarget the sheet.
8. A non-enabled page clears old website controls immediately.
9. A route change invalidates the old input, even if the tab and origin remain unchanged.
10. Closing the mobile composer suppresses reopening until another qualifying selection occurs.

Support an intentional keyboard selection pathway. A pointer click is not the only accessibility-compatible way to select an input.

An unsolicited script-driven `focusin` must not automatically count as user intent.

Scope initial support to top-level inputs where necessary. Unsupported cross-origin frames need an explicit unavailable state, rather than guessed targeting.

### 5.4 Events and transport

Use event notifications for `active_context_changed`, `input_selected`, `capabilities_changed`, `website_recording_changed`, and `command_result`.

Also publish `attachment_requested`, `attachment_progress`, `recording_changed`, `capture_error`, and connection changes.

Integrate these with the authenticated mobile event channel. Extend its publisher rather than adding another independent mobile polling loop.

The native host needs identified requests and responses. Any push transport must authenticate the extension bridge and retain bounded queues.

Use separate transport lanes for urgent state/control traffic and bulk file data. A file upload must not stall Stop or target invalidation.

Reconnection begins with a protocol handshake and authoritative snapshot. Subsequent ordered events apply only to that connection generation.

Maintain a short replay window for state events. Detect sequence gaps and fetch a snapshot rather than guessing missing transitions.

Heartbeats establish liveness. They do not establish which tab is active or which website action succeeded.

Evaluate extension permissions before choosing lifecycle APIs. Do not broaden website access merely to display inactive tab titles.

For unpermitted destinations, report inaccessible or disabled status without inspecting page contents.

### 5.5 Command lifecycle

Each command contains a request ID, expected target identity, expected revision, operation, owner, and expiry policy.

Use this lifecycle:

`accepted → dispatched → observed_success | failed | unknown_outcome | cancelled`

Acknowledgement of transport delivery is separate from website outcome.

Check the target before dispatch, immediately before desktop input, and during outcome observation.

Use request IDs to suppress duplicate attempts. Persist enough command metadata to resolve reconnects without repeating effects.

Timeout after dispatch means unknown outcome when effects cannot be verified. Never automatically replay Send, Delete, or other irreversible actions.

Exactly-once effects cannot be guaranteed for arbitrary third-party websites. The system can prevent its own duplicate dispatches and report uncertainty honestly.

A normal DOM replacement can change control IDs without changing the selected input. Handle this through adapter revalidation and command revisions.

Avoid cancelling every command merely because unrelated nearby buttons rerendered.

## 6. Website adapter design

| Adapter | Distinct capabilities | Verification examples |
|---|---|---|
| ChatGPT dictation | Start dictation, finish transcription, cancel, optionally pause if genuinely supported. | Recording panel appears; transcript completion becomes observable. |
| ChatGPT voice conversation | Start/end conversation and supported mute controls. | Conversation UI state changes; do not interpret it as dictation. |
| ChatGPT attachments | Open composer menu, identify attachment entry, bind file input, observe accepted preview. | Correct file preview appears within the selected conversation. |
| Gemini | Supported input, attachment, and speech controls discovered for its current UI. | Adapter-specific state evidence. |
| WhatsApp Web | Native voice recording, preview, cancellation, sending, and attachments. | Recording state and native message outcome. |
| Generic website | Text input, keyboard, touchpad, and clearly bound file input when provable. | No voice support invented from a vague icon. |

An adapter returns capability states: `discovering`, `supported`, `unsupported`, `permission_required`, or `error`.

Website audio state uses `idle`, `starting`, `recording`, `paused`, `processing`, `completed`, and `unknown` where appropriate.

Adapters must tolerate localized labels, hidden duplicates, portals, delayed rendering, disabled controls, and single-page navigation.

Use semantics and structural context together. Avoid relying on one hard-coded label or scanning every document button indiscriminately.

Observe DOM changes with debounced, bounded observers. Avoid repeated full-document scans during every microphone-level update.

Website compatibility must remain versioned. Record the adapter version in diagnostic reports.

## 7. Audio session model

### 7.1 Separate the three experiences

The following are independent:

- Website dictation that eventually becomes text.
- A website's native voice message or conversation.
- The assistant's saved recording of the selected PC input.

The saved copy currently captures a Windows input endpoint. It is not automatically a recording made by the phone browser.

AudioRelay can carry phone microphone audio into that endpoint. Its routing and foreground/background behavior require actual Android testing.

The mobile interface displays and plays the PC-saved copy. It must identify its source accurately.

Do not open another phone microphone capture by default. That could compete with the existing AudioRelay workflow.

If direct phone recording is added later, treat it as a separate capture source with explicit permissions and session ownership.

### 7.2 Recording identity and clocks

A recording requires `recordingId`, owner device, context binding, capture source, and session revision.

Store creation time, recorded duration, segment durations, suspension reason, website-state confidence, and save outcome separately.

The local timer counts actual captured frames. Wall-clock session duration and website duration are different values.

A website session started before the assistant was listening has unknown historical duration unless the website exposes a reliable timer.

Display “Copy started now” rather than inventing earlier recorded audio.

Use monotonic clocks for timeouts. Durable metadata also stores human-readable wall-clock dates.

### 7.3 Physical capture and logical drafts

Initially support one physical capture stream at a time. Multiple logical paused drafts can remain associated with different tabs.

A paused recording can release the physical device while retaining durable segments. Resume reacquires the endpoint and appends a new segment.

This reduces contention and makes device recovery explicit. Another application's recording remains outside assistant ownership.

Never merge tab B's audio into tab A's draft implicitly.

On target changes, suspend the bound local copy by default. Keep its draft and timer accessible from a session card.

Website recording may continue independently. Report that state truthfully if a verified website pause is unavailable.

An explicitly selected background-copy option can retain capture. It must show which session owns the microphone.

If two websites listen to the same virtual endpoint, both may receive the audio. A single local recorder does not prevent this.

A safe handoff attempts a supported pause or finish on the previous website and verifies the result.

When that handoff cannot be verified, explain the outstanding website session before starting another assistant-controlled website recording.

Do not silently finalize, publish, or discard the previous website's work.

### 7.4 User actions and partial results

| Action | Website behavior | Local copy behavior |
|---|---|---|
| Start | Request the adapter's specific recording mode. Observe successful start. | Start the correctly bound copy when enabled. Publish its independent result. |
| Pause | Pause only when the website supports a genuine pause. | Commit the current segment and suspend capture. |
| Resume | Resume the website only from an observed resumable state. | Reopen the source and append a segment to the same recording. |
| Finish | Complete dictation or stop native recording according to adapter semantics. | Finalize and save the copy, including when website completion fails. |
| Send | Submit only the intended text or native voice draft when ready. | Save the associated copy if still active. Report both outcomes. |
| Cancel | Cancel only the intended website draft when explicitly supported. | Discard only the associated local draft, with explicit scope. |
| Save copy only | No website action. | Finalize the associated recording. |

In ChatGPT dictation, completing transcription is different from sending the resulting prompt.

The requested combined Send flow should finish dictation, observe readiness, then send the prompt when the user selected Send.

Local saving is independent. A website failure must not cause recorded audio to disappear.

For example: “Copy saved. Website transcription could not be confirmed.” Provide a retry for the unfinished part only.

The three-button voice screen can remain: Cancel, Pause/Resume, and Finish/Send. Its labels and scopes must reflect actual capabilities.

If website pause is unavailable, label the button “Pause copy.” Explain that website recording continues.

Do not disguise transcription completion as a true website pause.

### 7.5 Capture engine and storage

The callback should only move audio into a bounded buffer and publish lightweight capture status.

A worker performs conversion, optional mono downmix, encoding, level calculation, and disk writes.

Choose the Windows capture format from validated device capabilities. Convert rates outside the real-time callback where necessary.

Use Opus speech encoding as the preferred compact archive candidate, targeting approximately 24–32 kbit/s initially.

Confirm container playback on the actual Android Chrome and Windows browsers. Provide a compatible export or preview format if necessary.

Write recoverable segments, initially considering durations around two to ten seconds. Tune this through durability and performance measurements.

Maintain a recording manifest with committed segments and checksums. Write metadata atomically and recover incomplete sessions after restart.

Paused preview reads committed segments independently. Long previews must support bounded transfer or range requests.

Downloads should stream rather than constructing the entire recording in memory.

Remove the arbitrary five-minute failure path. Offer long recordings within explicit disk and resource budgets.

No finite device supports literally unlimited recordings. Detect low disk space, finalize recorded data, and explain the stopping reason.

Do not silently delete older notes. Recent-history pagination and recording retention are separate concerns.

Preserve existing WAV files. New compact formats should coexist with older recordings and their download links.

Cloud backup is optional and asynchronous. It requires a selected provider, authentication, retention, and clear upload ownership.

A failed cloud upload must not block local recording, saving, playback, or website control.

## 8. Stream-open diagnostics and recovery

The reported host error is not sufficiently precise to identify one Windows failure.

Investigate these possibilities independently:

| Possibility | Required check | Recovery behavior |
|---|---|---|
| Endpoint disconnected or reordered | Resolve current device identity and inspect available inputs. | Offer refreshed source selection; preserve existing draft. |
| Unsupported rate or channel configuration | Validate the actual device capabilities and attempted format. | Try a supported format under a bounded policy. |
| Device busy or exclusive capture elsewhere | Inspect host error details and competing applications. | Explain the conflict; do not repeatedly reopen blindly. |
| AudioRelay routing changed | Verify signal reaches the selected virtual input. | Show no-signal status separately from stream-open failure. |
| Resume after device loss | Revalidate source when resuming a segment. | Keep previous segments; append only after successful open. |
| Callback contention or overflow | Record callback status, buffer occupancy, and worker delays. | Report discontinuity; avoid blocking the callback. |
| Encoder or disk failure | Record worker-stage error and available storage. | Preserve recoverable segments and expose partial-save status. |

Structured diagnostics should include operation, recording ID, context ID, stage, endpoint identity, sample rate, and channel count.

Also retain the exception type, full PortAudio error details, host API information, and timestamp where available.

Do not log recordings, message text, filenames, or full browsing history by default.

A user-triggered diagnostics export can include redacted context metadata and a bounded event timeline.

Website controls remain available if optional local copying fails. Do not trap the whole composer behind a capture-device error.

Show an immediate dedicated voice screen with separate startup indicators for the website and saved copy.

## 9. Attachment workflow

### 9.1 Preferred automatic route

1. Validate the active context, selected input generation, permissions, and adapter readiness.
2. Identify the real attachment control and its associated file input or menu path.
3. Open the correct menu when needed. Observe its state before selecting an item.
4. Wait for the associated file input or chooser interception after selection.
5. Present From phone and From PC in the mobile application.
6. Bind the resulting request to the original document and input identity.
7. Transfer the selected file with progress and cancellation.
8. Apply it only if the original target remains valid.
9. Observe acceptance by the website. Leave message submission as a separate action.

The mobile From PC route can reuse the approved-folder browser. It need not depend on opening a native Windows picker.

Keep the physical-PC source selector's native picker pathway for real desktop clicks.

Do not imply that approved-folder access covers arbitrary Windows locations.

### 9.2 Menu fallback

When automatic selection fails, show a compact menu controller with Up, Down, Enter, and Escape.

If the menu exposes focused-item metadata, display its current label. Otherwise explain that selection must be checked on the PC.

The controller should send actual desktop keys through the existing lease-controlled input path.

Validate the foreground target before each key. Stop the sequence if the window, tab, route, or permission changes.

Keep a separate optional left-click action and expanded touchpad for menus that lack keyboard support.

Do not synthesize a guessed click based solely on hover styling.

### 9.3 Global phone request handling

Mount one attachment request coordinator at the application root.

A From phone request should appear prominently while the assistant is open, regardless of the selected dashboard tab.

Use a modal containing target site, tab/session label, file restrictions, expiry, Choose file, and Cancel.

Choosing a phone file still requires a phone gesture. A remote PC request cannot automatically open Android's native picker.

When the phone application is closed, retain the pending request within its expiry policy. Show it after authenticated reconnect.

Closed-app push notifications require separate PWA or native notification support. They are not guaranteed by the existing dashboard.

Queue multiple requests without replacing earlier request identities. Never submit one chosen file to several requests unintentionally.

Keep voice session ownership while displaying the attachment modal. Use a compact recording status card with an explicit return action.

A modal can change the mobile view without retargeting microphone controls.

If the PC moved to another tab, follow the configured capture suspension policy. Do not pretend the modal caused website recording to stop.

The original attachment target can remain valid while inactive. Revalidate it before applying the file.

Tab closure, navigation, input removal, request cancellation, or permission revocation invalidates the request.

## 10. Mobile interaction design

### 10.1 Screen states

| State | Visible experience |
|---|---|
| No enabled target | Dashboard plus a concise connection or enablement status. |
| Enabled tab, no selected input | No unsolicited composer. Existing drafts remain accessible separately. |
| Selected input, discovering | Composer skeleton and “Finding controls…” status. |
| Ready input | Text composer, meaningful website actions, keyboard and touchpad launchers. |
| Unsupported controls | Keyboard and touchpad remain usable. Explain the specific unsupported feature. |
| Recording startup | Dedicated voice screen with website and copy startup status. |
| Recording | Large microphone animated from measured capture level, timer, three scoped controls. |
| Paused draft | Playback, recorded duration, Resume, Save/Send, and scoped Cancel. |
| Target changed | Old actionable controls close. A preserved draft appears in a session card. |
| Connection lost | Controls disabled promptly, with drafts preserved and reconnection status. |
| Attachment requested | Global target-labelled file modal plus preserved recording status. |

A microphone animation should represent measured audio when available. A decorative animation must not imply successful capture.

Show website and copy status separately when they differ. Avoid “Voice control clicked” as a substitute for recording status.

Use compact tab labels, such as “ChatGPT · Tab 2,” without routinely collecting conversation text.

### 10.2 Touchpad

Provide the same expanded touchpad entry from both the Control tab and the composer.

The inactive touchpad card must permit normal page scrolling. Activation requires an explicit button or intentional double tap.

In expanded mode, provide a large surface, left/right click, wheel scrolling, drag state, Exit, and Stop.

Release drag and pointer state on cancellation, target change, disconnection, app backgrounding, and exit.

Keep scroll control visually separate from pointer movement. Tune acceleration on the Tecno phone through actual use.

### 10.3 Keyboard and control ownership

Keep essential keys visible when keyboard or menu mode opens. Put less-used shortcuts in a secondary section.

Show who owns desktop control and why a key is disabled. Offer a clear Take control action.

A command acknowledgement should show whether desktop input was accepted. It must not claim the website processed the key.

Reset or rebind the phone typing buffer when the selected input generation changes.

Support composition events for multilingual keyboards. Test cursor edits, selection, deletion, and pasting rather than only end-of-field typing.

### 10.4 Foreground view priority

Connection and permission failures invalidate affected actions first. Pending attachment requests then receive a clear foreground dialog.

Recording sessions continue according to their explicit policy. Their ownership remains unchanged when another dialog opens.

A loading composer never replaces a user-held file selection or silently changes its target.

On modal dismissal, restore the prior valid view. Do not restore controls belonging to an invalidated input.

## 11. Use-case matrix

Every row defines required behavior and a test scenario. Unknown website state must remain visible rather than guessed.

| ID | Scenario | Required handling |
|---|---|---|
| U01 | Open ChatGPT without clicking its input. | Detect enabled tab; keep composer closed. |
| U02 | Click its input while controls are rendering. | Open loading composer immediately; publish capabilities when observed. |
| U03 | Input exists but has no supported buttons. | Show keyboard/touchpad with unsupported status, rather than endless loading. |
| U04 | Script autofocuses an input. | Do not open composer without qualifying user intent. |
| U05 | User selects an input through intentional keyboard navigation. | Establish a new accessible selection generation. |
| U06 | Switch from ChatGPT to a general page without input. | Clear ChatGPT actions immediately; preserve its draft separately. |
| U07 | Switch to a site lacking extension permission. | Report disabled/inaccessible target; never display old controls. |
| U08 | Return to ChatGPT without clicking its input. | Keep composer closed; do not restore stale selection authority. |
| U09 | Click the input after returning. | Open fresh generation and show the matching draft when applicable. |
| U10 | Switch rapidly among ChatGPT A, Gemini, WhatsApp, and ChatGPT B. | Latest eligible event wins; reject delayed snapshots. |
| U11 | Two tabs have the same origin. | Distinguish by browser, tab, document, and input identity. |
| U12 | Switch between Chrome windows. | Track focused window and invalidate previous desktop-input authority. |
| U13 | Alt-tab away from Chrome. | Disable target-dependent desktop input; retain durable drafts. |
| U14 | Navigate within the same ChatGPT tab to another conversation. | Invalidate route/input binding and old pending commands. |
| U15 | Reload while a command is pending. | Cancel undispatched commands; mark dispatched outcomes unknown when unverifiable. |
| U16 | Close a tab with a paused local copy. | Keep recoverable local audio; mark website target unavailable. |
| U17 | Browser suspends or discards a tab. | Mark target unavailable; refresh document identity after restoration. |
| U18 | Extension worker restarts. | Reconcile foreground state; never replay previous Send commands. |
| U19 | Phone starts dictation and a copy in tab A. | Bind both effects to A; display independent startup and outcome status. |
| U20 | Pause A, start voice in B. | Retain A's draft; start B's own session and timer. |
| U21 | Return to paused A and resume. | Require fresh selection; append to A only after source validation. |
| U22 | PC started dictation before the phone application opened. | Observe website state where possible; offer “Start copy from now.” |
| U23 | PC resumes an old website draft while the phone is connected. | Update website state; do not silently create historical local audio. |
| U24 | PC pauses while assistant copy remains active. | Reflect divergence; apply linked behavior only through a verified, authorized session policy. |
| U25 | PC cancels a website recording. | Update website outcome; preserve local audio until its own discard policy applies. |
| U26 | Voice active in A; PC opens From phone in B. | Show B's global attachment modal; preserve A's identity and apply capture handoff policy. |
| U27 | User starts B while A still listens to the same virtual microphone. | Verify a safe website handoff or expose the unresolved concurrent listener. |
| U28 | Website supports finish but no pause. | Offer Pause copy or Finish dictation with honest scope. |
| U29 | Website click succeeds but recording panel never appears. | Report failed or unknown website start; preserve any recoverable local capture. |
| U30 | Local stream fails while website dictation works. | Keep website controls usable; show copy failure and Retry copy. |
| U31 | Website finishes but local saving fails. | Report website success plus copy failure; preserve recovery files. |
| U32 | Local saving succeeds but website Send is unconfirmed. | Keep saved audio; avoid automatically resending. |
| U33 | User taps Send twice or connection reconnects after Send. | Deduplicate assistant dispatches; resolve recorded outcome without replay. |
| U34 | User closes the dedicated voice view. | Change view only; recording state remains explicit. |
| U35 | User backgrounds or closes the phone application. | Release desktop input; preserve backend recording according to its configured policy. |
| U36 | AudioRelay stops during recording. | Distinguish absent signal from device failure; retain captured audio. |
| U37 | Virtual input index changes after reconnect. | Re-resolve endpoint before resume; never silently choose another microphone. |
| U38 | One-minute, five-minute, or longer recording. | Stream compressed segments without arbitrary raw-WAV size failure. |
| U39 | Disk becomes full or encoder exits. | Stop safely, recover committed segments, and publish a partial-save result. |
| U40 | PC or companion crashes during recording. | Recover committed segments on startup; show interrupted session. |
| U41 | Preview and download a long paused recording. | Read bounded data independently of the capture callback. |
| U42 | Add File menu item appears asynchronously. | Wait for verified menu and input state; avoid immediate false failure. |
| U43 | Menu labels contain shortcuts or localized text. | Use adapter semantics; fall back to focused menu navigation. |
| U44 | Menu supports arrows and Enter. | Send scoped desktop keys; expose focused item where observable. |
| U45 | Menu supports neither reliable discovery nor keyboard navigation. | Offer expanded touchpad; explain the limitation. |
| U46 | From phone selected on PC while mobile shows Files or Media. | Present global request dialog, independent of dashboard tab. |
| U47 | Phone application is closed when a request arrives. | Retain pending request; show after reconnect within expiry. |
| U48 | Several tabs create phone attachment requests. | Queue target-labelled requests; keep each selection bound to one request. |
| U49 | User switches tabs while uploading. | Maintain original valid target; do not retarget to the foreground tab. |
| U50 | Original target navigates or its input disappears during upload. | Cancel application to that target; preserve a retryable selection where practical. |
| U51 | User cancels Android's picker. | Return to the pending request; do not report an uploaded attachment. |
| U52 | File transferred but website rejects its type or size. | Show website rejection; never report successful attachment. |
| U53 | Folder selection requested. | Keep supported PC-only pathway; explain phone-folder limitation. |
| U54 | Large file transfer and Stop occur together. | Control traffic remains responsive; Stop is not queued behind chunks. |
| U55 | Control lease belongs to another phone. | Disable desktop keys with an ownership explanation. |
| U56 | Lease or website permission is revoked during a flow. | Reject subsequent actions; suspend affected recording safely and retain recoverable data. |
| U57 | Old acknowledgement arrives after the user selected another input. | Update the original command only; do not alter the new view or recording. |
| U58 | Touchpad card receives a normal page-scroll gesture. | Page scroll works; pointer movement starts only after activation. |
| U59 | Pointer drag continues while target changes or connection drops. | Release held input and clear drag state. |
| U60 | Mobile keyboard opens, rotates, or changes viewport height. | Keep controls reachable and restore layout without unintended input. |
| U61 | Cloud backup fails. | Keep local save, playback, and control operational. |
| U62 | Older than twelve saved notes are accessed. | Paginate history; do not delete merely because notes leave the recent list. |

## 12. Invariants and race resolution

These are implementation requirements, rather than assumed properties of the current code.

1. Exactly one canonical foreground browser context exists for targeted desktop input.
2. Composer visibility requires a valid selection generation or a user-opened draft view.
3. A draft view does not itself grant website action authority.
4. Every recording operation requires recording ID, owner, and expected session revision.
5. Every website operation requires full target identity and a valid expected revision.
6. Context changes never retarget an existing command or file request.
7. Transport acknowledgement never equals website success.
8. Missing observation produces uncertainty, rather than guessed success.
9. Saving local audio does not depend on website Send succeeding.
10. A failed website operation does not automatically discard recorded audio.
11. An absent signal does not imply the website stopped recording.
12. Device errors cannot strand the interface behind permanently busy controls.
13. File-transfer work cannot monopolize the control channel.
14. Retention cannot silently erase recordings under a recent-list limit.
15. Every async completion verifies its original context and session revision before updating mobile state.
16. Permission revocation applies before dispatch and during subsequent workflow steps.

Backend state transitions should run through one coordinator for each context/session domain.

Avoid one giant lock encompassing recording, network transfers, DOM discovery, and previews.

Serialize operations per recording or command target. Allow independent, bounded work in other domains.

Explicit cancellation tokens must propagate across mobile, backend, extension, and worker operations.

## 13. Performance objectives

These are proposed acceptance targets on a healthy local/private connection. They require measurement and tuning.

| Metric | Initial target | Measurement |
|---|---|---|
| Remove stale controls after a browser target change | p95 within 500 ms. | Worker event to rendered mobile state. |
| Open loading UI after a valid input selection | p95 within 300 ms. | Selection event to rendered sheet. |
| Discover controls already present in DOM | p95 within one second. | Selection to adapter-ready event. |
| Open dedicated voice UI | Within 100 ms after the phone tap. | Phone input to first render; independent of capture startup. |
| Backend command acceptance | p95 within 200 ms. | Request to accepted response. |
| Website outcome | Adapter-specific and measured. | Dispatch to observed transition; expose processing instead of hiding delays. |
| Stop during file transfer | Meet the control acceptance target. | Concurrent transfer and Stop test. |
| Long recording memory | Bounded by configured buffers, not total duration. | Capture and encode memory during sustained recording. |
| Reconnection | Snapshot reconciles before actions become enabled. | Drop/reconnect tests with delayed events. |

Do not compare unsynchronized PC and phone wall clocks directly. Measure same-process intervals or estimate clock offsets explicitly.

Website rendering, transcription, network outages, Android background limits, and driver scheduling prevent a universal zero-delay guarantee.

The product goal is fast feedback, predictable state, preserved work, and clear recovery.

## 14. Implementation sequence

### Stage 1: Establish diagnostics and regression tests

Add redacted event tracing and structured audio errors. Capture the actual failing Windows exception during a user-driven reproduction.

Convert the confirmed failures into regression tests before repairing their state transitions.

Add fixtures for delayed menus, portal-based recording panels, duplicate labels, and asynchronous file inputs.

### Stage 2: Replace active-context authority

Implement lifecycle events, activation generations, explicit selection policy, and route invalidation.

Publish active-state changes to the phone immediately. Remove `active[0]` as a targeting decision.

Add loading, unavailable, disabled, and error states. Close stale actionable composers.

### Stage 3: Implement observed website actions

Introduce versioned adapters for ChatGPT first. Separate dictation, voice conversation, attachment, and message submission semantics.

Add verified command outcomes, expiry, cancellation, and unknown-result handling.

Implement the menu fallback and foreground validation.

### Stage 4: Replace global recording state

Introduce recording identities and per-context drafts. Separate website state, capture state, and archive state.

Move capture work off the callback. Add compact encoding, segmented storage, recovery, and bounded previews.

Replace implicit deletion of older notes with explicit retention settings.

### Stage 5: Global attachment requests

Mount the root request coordinator, pending-request queue, and target-labelled modal.

Add durable request identities, progress, target revalidation, and website acceptance checks.

Separate file data transfer from urgent control traffic.

### Stage 6: Finish mobile interaction repair

Expand composer touchpad access, expose essential keys, clarify control ownership, and maintain session cards across view changes.

Keep accessible labels alongside icons. Validate microphone animation against measured capture level.

### Stage 7: Real-device release verification

Run the full matrix on the Windows PC and Android phone before declaring the flows supported.

Verify all browser backends independently. Preserve existing AudioRelay, Ollama, Open WebUI, pairing, and approved-folder behavior.

Version the extension, native host, backend protocol, and dashboard together. Reject incompatible protocol combinations clearly.

The next release should be defined by completed workflow tests, rather than visual polish alone.

## 15. Verification plan and release gates

### Automated checks

| Test group | Required assertions |
|---|---|
| Context reducer | Latest epoch wins; stale input cannot reopen; route change invalidates selection. |
| Command coordinator | Permission checks, revision checks, deduplication, unknown outcomes, and no Send replay. |
| Adapter fixtures | Menus, portals, localization, duplicates, loading, disabled controls, and observed effects. |
| Recording ownership | A/B drafts and timers remain separate; resume binds correctly; delayed completion cannot stop another session. |
| Audio pipeline | Mono/stereo inputs, unsupported formats, worker failure, disk failure, long capture, and bounded memory. |
| Archive recovery | Interrupted segment recovery, atomic metadata, old WAV compatibility, and no hidden twelve-note deletion. |
| Attachment queue | Global modal, multiple requests, cancellation, expiry, target change, and website rejection. |
| Transport | File transfers do not delay target invalidation or urgent control messages. |
| Mobile interaction | Normal scrolling, expanded pad, visible keys, viewport changes, accessibility, and lease feedback. |

### Actual Windows and Android checks

Use normal Chrome with these simultaneous tabs: ChatGPT A, Gemini, WhatsApp Web, ChatGPT B, and a general website.

Repeat user-driven tab changes while recording, pausing, resuming, attaching files, and opening native PC menus.

Exercise PC-started recording before the phone opens. Confirm the local copy starts only from its actual capture time.

Exercise From phone in tab B while tab A has a voice session. Confirm both target identities remain correct.

Verify audio sources through the real Windows endpoint and AudioRelay connection. Test disconnects and competing capture applications.

Test one-minute, two-minute, five-minute, and substantially longer recordings. Check file size, speech clarity, playback, and memory.

Interrupt network access, reload the phone, rotate it, background it, and restart the companion during recoverable drafts.

Test menu navigation without mouse assistance. Verify Up/Down/Enter behavior against the actual focused menu item.

Test From PC through approved folders and through a real desktop native-picker click.

Test website file-size/type rejection. Check that the phone reports the actual result.

### Release gates

- No tested command affects the wrong tab, document, input, or recording.
- Returning to a tab alone never restores stale composer authority.
- Unsupported controls and failed discovery have distinct states.
- Website Start, Finish, and Send are verified separately.
- Every recorded segment remains recoverable after ordinary failures.
- No older recording disappears due solely to recent-list pagination.
- Attachment requests surface globally without corrupting recording ownership.
- Long recording and large transfer tests meet bounded-resource requirements.
- Device errors produce actionable diagnostics and recoverable UI.
- Protocol mismatch and reconnection never replay uncertain submissions.

Passing mocked tests is necessary but insufficient. The live website and device gates establish the supported product behavior.

## 16. Open evidence needed during implementation

The report already defines behavior without requiring another planning approval.

The following evidence should be collected while implementing and testing:

- The exact Windows audio exception and attempted capture format.
- Current DOM transitions for ChatGPT dictation and voice conversation.
- Current attachment menu structure and associated file input creation timing.
- Gemini and WhatsApp recording capabilities in the user's browser.
- AudioRelay behavior when Android's file picker or application backgrounding occurs.
- Actual Opus container playback and export compatibility on the Tecno phone.
- Measured transport delays under concurrent audio and attachment activity.

These observations determine adapter details and device recovery parameters. They do not justify guessing states in advance.

## 17. Primary research sources

Sources support platform constraints. Architectural choices and acceptance targets are this investigation's recommendations.

- **S1:** MDN, [HTMLInputElement.showPicker](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/showPicker). Native picker activation requirements.
- **S2:** MDN, [User activation](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/User_activation). Trusted activation-triggering events.
- **S3:** W3C WAI, [Menu and Menubar Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/menubar/). Focused menu navigation and Enter activation.
- **S4:** Chrome Developers, [Tabs API](https://developer.chrome.com/docs/extensions/reference/api/tabs). Activation and update events.
- **S5:** Chrome Developers, [Windows API](https://developer.chrome.com/docs/extensions/reference/api/windows). Browser window focus events.
- **S6:** Chrome Developers, [webNavigation API](https://developer.chrome.com/docs/extensions/reference/api/webNavigation). Document identity and history updates.
- **S7:** Chrome Developers, [Extension service-worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle). Worker shutdown and persistence.
- **S8:** python-sounddevice, [Stream API](https://python-sounddevice.readthedocs.io/en/0.5.3/api/streams.html) and [Miscellaneous](https://python-sounddevice.readthedocs.io/en/0.5.3/api/misc.html). Callback constraints and audio diagnostics.
- **S9:** Opus project, [Codec overview](https://opus-codec.org/) and [Speech examples](https://opus-codec.org/examples/). Compact speech encoding and target bitrates.
