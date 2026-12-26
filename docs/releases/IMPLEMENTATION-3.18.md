# PC Assistant v3.18

This repair addresses the reported Chrome profile conflict, ChatGPT attachment fallback, missing voice encoder, and duplicate startup confusion.

## Confirmed findings

| Report | Finding | Repair |
|---|---|---|
| Profile A stops after profile B connects | The bridge permanently retired another session. Inactive profile heartbeats could replace the selected profile. | Per-session activation generations, inactive-profile exclusion, and repeatable profile handoff. |
| Installing a second extension affects the first | Registration replaced one allowed extension ID and regenerated the native authorization key. | Preserve existing IDs and the key; allow registered profiles through one native host. |
| ChatGPT reports multiple file inputs without arrows | Input ambiguity raised an error before menu discovery. | Discover the menu first; retain arrow fallback while refusing ambiguous input selection. |
| No local timer, animation, or preview | The screenshot reports a missing `imageio_ffmpeg` package. | Setup installs the dependency; startup verifies the encoder and voice errors explain recovery. |
| Voice view is unclear after copy failure | Input settings remained collapsed and website activity was not reflected in the animation. | Show voice setup, a copy action, observed website pulse, and a truthful no-copy status. |
| Manual Start fails with port 8765 occupied | Another process already owns the port. The screenshot also shows the PC Assistant scheduled task running. | Startup reports an existing companion and refuses a second instance. |
| Readiness script is blocked | Direct script execution is restricted by the current PowerShell policy. | A CMD wrapper applies the bypass only to that PowerShell process. |

The running task is the likely cause of the port conflict. The screenshot does not independently identify the port owner's process.

## Upgrade in this order

1. Save unfinished recordings.
2. Open Task Scheduler. Select the running **PC Assistant** task and click **End**.
3. Stop any separately running companion terminal with Ctrl+C.
4. Back up `D:\PC-Assistant` and replace project files from this archive's `PC-Assistant` folder.
5. Keep `D:\PC-Assistant-Data` intact.
6. Run Setup. This step is required for the missing encoder reported in your screenshot.

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
```

Wait for **Setup complete**. Then start the companion:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

If Start says an older release is running, end its scheduled task or stop its existing terminal first.
Do not run the scheduled task and another manual Start concurrently.
For automatic startup, stop the manual instance before running the existing task again.

## Register both Chrome profiles

Keep both existing extensions. Removing and readding them is unnecessary for this update.

1. In each Chrome profile, open `chrome://extensions` and note the PC Assistant extension ID.
2. Run the bridge installer with the first profile's ID.
3. If the second profile has a different ID, run the installer again with that ID.
4. If both IDs match, one installer run covers them.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Chrome-Bridge.ps1
```

The installer now preserves earlier registrations and the authorization key.
Reload PC Assistant in both profiles, refresh enabled website tabs, and refresh the phone dashboard.
Enable the website separately in each profile if needed.

Bring profile A's window forward and click its input. Repeat with profile B, then return to profile A and select its input again.
Only the foreground profile's selected input receives website controls.
Background profiles retain registration without controlling the shared desktop.
This repair targets Chrome profiles under one Windows account. Separate Windows accounts require separate account-specific registration and permissions.

## Restore voice copies

1. Keep AudioRelay connected.
2. Open Voice settings in the phone composer.
3. Select the Windows input that carries your phone microphone and matches the website input.
4. Keep **Save a copy with website voice actions** enabled.
5. Start website dictation or choose **Start local copy from now** for an existing website recording.

The local copy supplies measured levels, its own timer, pause/resume, preview, and archived audio.
A website recording without a local copy shows an observed activity pulse, not invented audio levels or duration.
Copy controls remain distinct from website controls. Pausing a local copy does not add unsupported pause behavior to ChatGPT.

## ChatGPT attachments

Multiple hidden upload inputs no longer prevent menu discovery.
A unique new input can be used directly. Otherwise a recognized menu remains available through Up, Down, Enter, and Escape.
Existing equal candidates are not selected by position.
Known paired Cancel and Submit dictation controls are recognized separately from message submission.
Unknown website transitions remain unconfirmed and are not automatically replayed.

## Readiness

Use this command to avoid the direct PowerShell script restriction:

```powershell
.\Test-Readiness.cmd
```

Or run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Test-Readiness.ps1
```

The report saves to `D:\PC-Assistant-Data\Diagnostics\readiness-3.18.json`.
The wrapper does not change the machine's global execution policy.

## Validation

- Backend: 98 passed, including actual browser integration against isolated local pages.
- UI and extension: 20 scripts passed, including voice setup and existing adapter regressions.
- TypeScript checking and production static export passed.
- Mobile Chromium checks passed with mocked website and companion transport.
- Profile regression covers A to B to A, inactive heartbeats, stale generations, matching document keys, and fresh input selection.
- Native host tests accept both registered origins and refuse an unregistered origin.
- Installer tests preserve prior identities and the native authorization key.
- ChatGPT fixtures cover multiple preexisting inputs with a usable menu and paired generic dictation labels.
- Missing encoder tests verify actionable Setup and restart guidance.
- PowerShell scripts were reviewed but not executed on a Windows host here.
- Actual Android, Windows audio drivers, and signed-in website acceptance remain pending.

The earlier 32-case device checklist remains applicable. Add the following cases during live acceptance:

| Case | Expected result |
|---|---|
| Two Chrome profiles, A to B to A | Each foreground input opens its own controls after selection. |
| Background profile refresh | Foreground controls remain selected. |
| Different extension IDs | Both profiles connect after additive registration. |
| Existing task plus manual Start | Clear existing-instance guidance instead of another server launch. |
| Missing encoder | Setup guidance appears before new startup; copies work after installation and restart. |
| ChatGPT with multiple upload inputs | A recognized attachment menu exposes navigation controls rather than the prior ambiguity error. |
