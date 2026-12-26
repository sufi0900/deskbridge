# PC Assistant v3.16

Stage 4 adds global attachment coordination, an expanded composer touchpad, visible PC keys, and independent native transport lanes.
Stages 1 through 3 remain included. Stage 5 requires live Windows and Android acceptance.

## Changes

- Attachment requests appear above every dashboard section, including the voice composer.
- The global chooser uses a body portal, escaping the composer's inert background siblings.
- Background controls become inert while choosing a file. Keyboard focus stays inside the chooser.
- Opening a request exits the expanded touchpad and releases an active drag.
- The voice provider stays mounted. Opening or cancelling a file request does not itself stop capture.
- Existing context watchdog rules still pause capture when its selected PC input disappears.
- Multiple pending requests retain separate tokens and website URLs. Cancelling one leaves others available.
- Phone uploads and PC selections bind to their original request, independent of the current foreground tab.
- The chooser polls once per second with no overlapping polls. This is bounded polling, not zero latency.
- Native context and activation messages use a dedicated persistent port.
- Attachment create, status, chunk, and cancellation messages use another persistent port.
- Each port serializes replies, enforces its own queue bound, and isolates failures.
- Slow file transfer replies no longer block the browser's context queue.
- Composer Touchpad opens the expanded workspace rather than an embedded movement surface.
- The expanded surface fills available height, including portrait and landscape layouts.
- Exiting restores the composer. Hidden pads do not consume page gestures.
- Enter, Tab, Escape, deletion, arrows, Home, End, and page keys remain directly visible when the keyboard opens.
- Additional shortcuts remain grouped under More shortcuts.

## Upgrade

1. Save unfinished copies and stop the companion with Ctrl+C.
2. Back up `D:\PC-Assistant`. Replace project files using the archive's `PC-Assistant` folder.
3. Keep `D:\PC-Assistant-Data` intact.
4. Start the companion, reload the existing Chrome extension, reload enabled website tabs, and refresh the phone dashboard.

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

If upgrading from v3.13 or earlier, run Setup first for the audio encoder dependency.
The built dashboard is included. Normal use does not require Node.

## Verification

- Backend: 85 passed; one optional live browser test skipped.
- UI and extension: 19 test scripts passed.
- TypeScript and production static export passed.
- Blocked file transfer fixtures verify independent context progress and isolated disconnect failures.
- Global chooser fixtures cover concurrent requests, exact-token cancellation, portal placement, and preserved voice content.
- Expanded touchpad fixtures cover movement, cancelled gestures, exit, and visible essential keys.
- Chromium checks cover navigation, composer, expanded touchpad, global attachment during capture, voice controls, and four viewport sizes.
- Browser API, website controls, and audio capture are mocked in these checks.
- Screenshots are included in `docs/mobile-preview-3.16`.

## Stage 5 acceptance

| Real-device workflow | Expected behavior |
|---|---|
| Phone request while viewing Files or Media | Global chooser appears without manual navigation. |
| Another tab requests a file during voice capture | Chooser becomes prominent; existing draft follows its own context watchdog. |
| Two pending website requests | Each URL and token remain distinct; selecting or cancelling one leaves the other intact. |
| Request arrives during touchpad movement or drag | Expanded pad exits, drag releases, chooser receives focus. |
| Slow or interrupted file transfer | Context updates continue; only the file lane reports its transfer failure. |
| Return from file choice | Previous composer remains available; voice copies are retained. |
| Portrait and landscape typing | Essential PC keys remain visible and tappable. |
| Live ChatGPT, Gemini, WhatsApp | Test current accessible controls, recording transitions, attachments, and target invalidation. |
| AudioRelay and Windows input | Confirm input selection, host diagnostics, capture levels, pause, preview, and archive recovery. |

Live device acceptance remains pending. No cloud service was added.
Attachment limits remain 20 MiB. Long PC voice copies retain the Stage 2 Opus archive path.
There is no guarantee of zero delay or compatibility with every website.
