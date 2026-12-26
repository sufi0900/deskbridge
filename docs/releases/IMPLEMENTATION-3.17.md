# PC Assistant v3.17

This release prepares Stage 5 device acceptance. Stages 1 through 4 remain included.
Live Windows, Android, AudioRelay, and signed-in website acceptance is not yet complete.

## Added

- `Test-Readiness.ps1` runs read-only checks using the project's Python environment.
- The report checks the local companion release, dashboard, extension files, registered native host, Opus encoder, disk reserve, audio inputs, and Tailscale.
- Native host checks verify registration, extension identity, and launcher project paths.
- Audio checks enumerate inputs without opening a recording stream.
- Key contents, website text, recordings, Tailscale identities, and device addresses are excluded from reports.
- Local readiness never marks live acceptance as passed.
- The expanded touchpad regression now verifies that attachment priority releases an active drag.
- The formerly skipped browser integration runs with the isolated test Chromium executable.
- Real local-page tests cover typing, clicking, download, upload, screenshots, and tab selection.

## Upgrade

1. Save unfinished recordings and stop the companion with Ctrl+C.
2. Back up `D:\PC-Assistant`. Replace its project files using this archive's `PC-Assistant` folder.
3. Keep `D:\PC-Assistant-Data` intact.
4. Start the companion. Reload the existing Chrome extension, enabled website tabs, and phone dashboard.

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

If upgrading from v3.13 or earlier, run Setup first for the audio encoder dependency.
Node is not needed for normal use. The built dashboard is included.

## Run readiness checks

Keep Start running. Open another PowerShell window:

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Test-Readiness.ps1
```

The report saves to `D:\PC-Assistant-Data\Diagnostics\readiness-3.17.json`.
The command exits with 1 for local blockers and 0 when none are detected.
A zero exit code does not certify phone connectivity, recording quality, or live website compatibility.

| Result | Action |
|---|---|
| Companion fails | Keep Start running and restart the matching release. |
| Package or encoder fails | Run Setup, then repeat readiness. |
| Native registration fails | Run Install-Chrome-Bridge for this installation and existing extension ID. |
| No audio inputs | Check Windows input devices and AudioRelay before selecting a recording input. |
| Tailscale fails | Confirm it is installed and connected on the PC and phone. |
| Low disk reserve | Free space before recording. |
| Pending live acceptance | Follow the included device checklist. |

## Validation

- Backend suite: 91 passed, including the real local-browser integration. No tests skipped in this run.
- UI and extension suite: 19 scripts passed.
- TypeScript checking and production static export passed.
- Chromium mobile checks passed with mocked companion and website transport.
- An isolated production companion passed real loopback health, release matching, and bundled encoder readiness.
- Windows preflight branches were checked using controlled fixtures, not a physical Windows host.
- Native registration checks refuse mismatched extension origins without reading key contents.
- Audio readiness tests enumerate devices without opening capture.
- Device acceptance remains pending in `docs/engineering/DEVICE-ACCEPTANCE-3.17.md`.

## Scope

The project still uses private Tailscale access and AudioRelay. No cloud service was added.
Attachment limits remain 20 MiB. PC voice copies use the existing segmented Opus archive.
Live website layouts and audio drivers require actual device checks. Local fixtures cannot establish their compatibility.
