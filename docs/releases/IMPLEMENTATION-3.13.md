# PC Assistant v3.13

## Stage 1 of the repair series

This release repairs foreground targeting and input-selection state. It also adds recording IDs to prevent stale recording operations.

Website-specific voice verification, compressed archives, global attachment prompts, and expanded composer controls remain later stages.

Use this guide for the current update. Older upgrade guides describe earlier releases.

## Changes in this stage

- Chrome tab activation, navigation updates, tab closure, replacement, and window focus now drive foreground tracking.
- Same-origin tabs have distinct document identities. Route changes invalidate the current selection.
- Returning to a tab does not restore actionable input selection automatically.
- Explicit input clicks and intentional keyboard selection establish fresh input generations.
- Script autofocus alone does not open the composer.
- Disabled websites and inactive Chrome windows remove stale actionable controls.
- The phone receives changed context snapshots through its existing authenticated event connection.
- Context changes wake that connection immediately. Periodic status remains a liveness and reconciliation mechanism.
- Control discovery distinguishes loading from unsupported buttons. Loading includes an accessible, motion-aware indicator.
- Website commands include the expected activation epoch and input generation.
- Old snapshots and mismatched acknowledgements cannot grant authority to another target.
- Dispatched commands cancelled by a target change report an unknown outcome. They are not replayed automatically.
- Unrelated button changes no longer cancel a command whose exact target remains available.
- Recording operations carry a recording ID. An old Pause, Stop, or Discard cannot operate a newer recording.
- Another tab no longer displays a previously owned copy's timer as its own timer.
- Website-only timers remain unavailable unless supported observation exists. The interface does not invent elapsed time.
- An assistant-linked copy pauses when its selected context becomes unavailable. Website recording remains independent.

The ordinary Control screen remains general desktop control. Browser lifecycle events do not revoke its lease merely because another application opens.

Composer transitions release desktop control through the mobile interface. Website action targeting is validated independently by the backend.

## Install this update

1. Save any active local recording before upgrading. Complete or preserve website drafts on the PC.
2. Stop the companion using Ctrl+C in its PowerShell window.
3. Back up your existing `D:\PC-Assistant` folder.
4. Extract the archive. Replace project files using its `PC-Assistant` folder contents.
5. Keep `D:\PC-Assistant-Data` intact. It contains pairing, permissions, profiles, and saved files.
6. Run your existing `Start.ps1`. The built dashboard is included, so normal use does not require Node.
7. Open `chrome://extensions`. Reload the existing PC Assistant extension.
8. Reload enabled website tabs. This refreshes their content scripts and picker hooks.
9. Refresh the dashboard on your phone.

The companion, extension, and phone dashboard must run this version together. Website control uses browser bridge protocol 2.

Older context messages are rejected. This prevents an old extension from reintroducing stale targeting.

Normally, existing pairing and permissions remain valid. No driver, AudioRelay, Tailscale, Ollama, or Open WebUI changes are included.

## Check this stage on your devices

1. Open ChatGPT without selecting its input. Confirm the phone composer remains closed.
2. Click the input. Confirm the composer opens and shows loading while necessary.
3. Switch to a general website without an input. Confirm the previous composer closes.
4. Return to ChatGPT without clicking the input. Confirm the composer remains closed.
5. Click the input again. Confirm fresh controls appear.
6. Repeat between two ChatGPT tabs, Gemini, WhatsApp Web, and a website without extension permission.
7. Switch Chrome windows and move another application into the foreground.
8. Navigate between conversations inside one tab. Confirm previous controls become unavailable.
9. Close the composer. Confirm ordinary updates do not reopen it until a fresh selection occurs.
10. Start a linked copy, then change its selected context. Confirm its local copy pauses without claiming website pause.
11. Keep general desktop control active without an open composer. Confirm application switching remains usable.

If a website button still fails, check its PC state before retrying. This stage guards targeting but does not verify website recording outcomes.

## Known limits retained for later stages

The archive still uses PCM WAV. Its existing five-minute and 20 MiB limits remain.

The existing archive also retains only twelve saved copies. Download important notes before exceeding that count.

Compression, recovery, and an explicit retention policy are the next audio stage. These changes are not claimed by this release.

There is still one physical local recording. Multiple durable drafts and automatic recording handoffs remain unfinished.

When another tab owns a copy, save it in Media before creating another local copy. The website can have independent recording state.

After phone reload, use Media to manage an existing copy. Persistent website-to-recording recovery belongs to the next session stage.

The website adapter still uses generic button discovery. ChatGPT dictation, voice conversations, and native WhatsApp notes need separate verified adapters.

Automatic menu attachment selection retains its existing limitations. Up/Down/Enter fallback and global file-request prompts remain planned.

The composer touchpad and hidden auxiliary keys are not redesigned in this stage.

Native control and file data still share a serialized channel. Lifecycle messages receive queue priority, but an in-flight transfer cannot be preempted.

The optional Windows input copy remains dependent on the actual device and AudioRelay setup. Its reported host error needs real-PC diagnostics.

## Validation results

- Backend suite: 72 passed, one optional live-browser integration test skipped.
- UI and extension suite: fifteen check scripts passed.
- TypeScript checking and production static export passed.
- Browser lifecycle fixtures cover same-origin tabs, stale snapshots, disabled sites, window focus, and route invalidation.
- Selection fixtures cover script autofocus, explicit selection, returning without clicking, and route changes.
- Backend integration verifies authenticated event updates without phone polling.
- Recording API tests reject stale recording IDs across Pause, Resume, Stop, and Discard.
- Mobile Chromium fixtures cover dashboard navigation, composer opening, keyboard, attachment source selection, voice display, and four viewport sizes.

Chromium tests use mocked API and event transport. They do not validate actual ChatGPT, Windows audio, Android native pickers, or AudioRelay drivers.

## Remaining series

| Stage | Main work | Completion gate |
|---|---|---|
| 1 | Foreground authority, selection generations, event updates, and stale-operation guards. | This release's automated checks and real-device targeting checklist. |
| 2 | Per-context recording drafts, compact storage, safe audio workers, diagnostics, and recovery. | Long recordings, interruptions, and session ownership tests. |
| 3 | Verified website adapters and attachment automation with keyboard menu fallback. | Actual ChatGPT, Gemini, and WhatsApp workflow tests. |
| 4 | Global request coordination, expanded touchpad, visible essential keys, and transport isolation. | Concurrent recording/file flows and device interaction tests. |
| 5 | Complete combined regression and real-device release verification. | Recorded results for the documented use-case matrix. |

The detailed investigation remains in `docs/engineering/INVESTIGATION-3.12.md`. It contains the full defect and use-case registers.
