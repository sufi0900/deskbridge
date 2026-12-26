# PC Assistant v3.14

Stage 2 implements recording drafts, compact storage, diagnostics, and recovery.
Stage 1 foreground targeting remains included. Stages 3, 4, and 5 remain pending.

## What changed

- Each paired device owns its recording drafts. Every operation specifies the exact recording ID.
- Website-linked drafts also carry the selected document context. Different ChatGPT tabs retain separate local copies.
- One physical PC input records at a time. Starting or resuming another owned draft pauses the previous local copy.
- Pausing releases the capture device. Committed audio remains available for preview, resuming, saving, or discarding.
- The backend pauses a linked copy when its selected context disappears, even while the phone dashboard is closed.
- Website recording remains independent. This stage does not confirm that a website actually paused or submitted.
- Media shows draft duration, state, input device, recovery warnings, and structured audio diagnostics.
- Failed input opening retains the draft and available PortAudio and host error information.
- A recovered draft can explicitly link to the currently selected PC input. It never resumes automatically after restart.
- Recording uses local mono Opus at a 24 kbps target, packaged in Ogg files.
- The previous five-minute and 20 MiB limits are removed from PC input copies.
- Saved copies are no longer automatically deleted after twelve notes. History supports additional pages.
- Legacy WAV notes remain listed and downloadable. They are not converted or deleted.
- Preview audio streams from the PC and supports HTTP byte ranges. The phone does not download an entire preview blob first.
- Capture uses a fixed 4 MiB audio buffer pool. Encoding, level measurement, and file writing run outside the capture callback.
- Completed segments commit approximately every eight seconds. Graceful pause drains queued audio and completes the current segment.
- Startup recovers completed segments and attempts to remux interrupted Ogg pages. Unreadable partial files remain preserved.
- Media provides Retry recovery for interrupted segments. Saving and resuming are blocked while unresolved partial audio remains.
- Disk-space and encoder failures stop capture while preserving committed segments and diagnostics.

## Upgrade

1. Save active recordings and stop the companion with Ctrl+C.
2. Back up `D:\PC-Assistant`. Extract this archive and replace its project files.
3. Keep `D:\PC-Assistant-Data` intact. Pairing, permissions, and saved files are stored there.
4. Run Setup again. This release adds a bundled local FFmpeg dependency inside the project environment.
5. Run Start, reload the existing Chrome extension, reload enabled website tabs, and refresh the phone dashboard.

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

The production dashboard is included. Node is not required for normal use.
No AudioRelay, Tailscale, driver, model, or Open WebUI configuration changes are included.

## Check on your devices

1. Choose the same PC recording input used by the website and AudioRelay.
2. Record, pause, listen, resume, save, and download a local copy in Media.
3. Try a recording longer than five minutes. Confirm playback and available disk space.
4. Start a linked copy in ChatGPT tab A. Select a different tab and confirm the local draft pauses.
5. Start another copy in tab B. Verify its timer differs from tab A's retained timer.
6. Save paused draft A while B records. Verify B remains active.
7. Close the phone dashboard, switch the PC target, then reopen Media. Verify the draft remains paused and available.
8. Restart the companion with a paused draft. Confirm it appears without capturing automatically.
9. Select its PC input. Resume the matching draft, or explicitly relink a recovered draft when document identity changed.
10. Disconnect the input device. Review the audio diagnostics and confirm committed segments remain available.
11. Preview and download on Android Chrome. Actual Ogg playback and AudioRelay operation need device acceptance.

A website recording started directly on the PC has no retrospective local copy.
The local timer begins only when PC Assistant actually captures audio.
Relinking or switching local drafts does not move website transcripts or control a background website recording.

## Validation and limits

See `docs/engineering/VALIDATION-3.14.json` for test results and environment limits.
Automated capture tests simulate input devices while using real FFmpeg encoding and decoding.
Mobile Chromium tests use mocked API and event transport.

Recording duration is bounded by disk space and system reliability, not an unlimited-storage guarantee.
The service reserves 128 MiB of free disk space and permits at most 64 unfinished drafts per paired device.
A hard crash can lose unflushed samples or part of the current eight-second segment.
Recovery preserves originals when decoding fails. This is not a guarantee against power loss or damaged storage.
The bounded callback still uses Python queues. It does not claim hard real-time scheduling.

Standalone phone microphone recordings in Media retain their existing browser recording and upload limits.
They are a separate workflow from these PC input copies.

Actual Windows WASAPI, Android playback, AudioRelay, and signed-in website workflows remain unverified here.
The previously reported host error needs its actual structured diagnostic on the target PC.
Cloud storage is not added. These copies stay on the PC and stream through the existing private connection.

## Remaining stages

| Stage | Status | Work |
|---|---|---|
| 1 | Implemented, device acceptance pending | Foreground authority, fresh input selection, event updates, stale-operation guards |
| 2 | Implemented, device acceptance pending | Owned drafts, compressed storage, bounded capture, diagnostics, recovery |
| 3 | Pending | Verified ChatGPT, Gemini, and WhatsApp adapters; attachment automation and menu keys |
| 4 | Pending | Global file requests, expanded composer touchpad, visible essential keys, transport isolation |
| 5 | Pending | Combined real-device regression against the documented use cases |

Earlier implementation guides describe historical releases. Use this guide for v3.14 installation.
The complete investigation remains in `docs/engineering/INVESTIGATION-3.12.md`.

## Audio references

- https://www.ffmpeg.org/ffmpeg-codecs.html
- https://github.com/imageio/imageio-ffmpeg
- https://python-sounddevice.readthedocs.io/en/0.5.1/api/streams.html
