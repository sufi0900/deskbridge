# PC Assistant v3.15

Stage 3 implements website action semantics, observable outcomes, delayed attachment handling, and menu fallback.
Stages 1 and 2 remain included. Live website and device acceptance is still pending.

## Changes

- ChatGPT dictation, voice conversations, dictation completion, microphone mute, and message sending have separate action kinds.
- Gemini speech input and WhatsApp voice notes have separate recording, pause, resume, and completion semantics.
- Stop generating and Stop response are excluded from recording controls.
- Dictation completion is separate from submitting the resulting prompt.
- Finish dictation and send prompt waits for changed, nonempty transcription and a unique send control before submitting once.
- Finish dictation without sending completes the website recording and saves the local copy independently.
- Existing PC-started dictation can be completed through the selected input context.
- Recording state comes from supported visible controls. A click alone is reported as attempted or unconfirmed.
- Observed recording panels, changed pause controls, and new outgoing messages provide bounded outcome evidence.
- Unknown actions are not automatically retried. Review the PC before repeating submission.
- The phone opens its dedicated voice view when starting a website voice action.
- Observed PC recording state can open that view after an explicit input selection.
- Start local copy from now records future audio. It does not reconstruct audio recorded before capture started.
- Website state and local copy duration remain distinct. A website recording can work while the optional local input fails.
- Local capture pauses before finish processing. Its original recording ID remains bound through asynchronous tab changes.
- Explicit finish actions save their owned local copy even when website completion is unconfirmed.
- Unconfirmed website cancellation preserves the local draft. Another tab's draft remains untouched.
- Attachment readiness requires successful request creation. Failed request creation does not trigger an automatic retry.
- Attachment automation waits for delayed menus and delayed file inputs, including newly created portal inputs.
- Accessible names exclude keyboard shortcut decorations. Duplicate attachment entries trigger a manual menu fallback.
- Up and Down focus available items in the selected attachment menu. Enter activates the focused item.
- Enter refuses an unfocused item. Hover does not establish selection.
- Escape attempts to close the selected menu and reports whether closure was observed.
- Menu actions retain the selected input generation and foreground activation guards.
- Moving focus within the webpage no longer counts as losing the browser window.
- Actual window focus loss, tab changes, navigation, and permission changes still invalidate the target.
- Long dictation actions send bounded progress snapshots while waiting. Their server deadline is twenty seconds.
- Transcript text and typed input values remain outside bridge snapshots.

## Upgrade

1. Save active copies and stop the companion with Ctrl+C.
2. Back up `D:\PC-Assistant`. Replace project files using this archive's `PC-Assistant` folder.
3. Keep `D:\PC-Assistant-Data` intact.
4. Run Start, reload the existing Chrome extension, reload enabled website tabs, and refresh the phone dashboard.

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

If upgrading from v3.13 or earlier, run Setup first to install Stage 2's audio encoder dependency.
The built dashboard is included. Node is not needed for normal use.

The companion, extension, and dashboard should run this release together. Browser bridge protocol remains 2.

## Device acceptance checklist

| Workflow | Expected result |
|---|---|
| ChatGPT Dictate | The voice view opens. Supported website state becomes recording; optional local capture has its own timer. |
| ChatGPT voice conversation | Call controls remain separate from dictation completion and prompt submission. |
| Finish without sending | Transcription appears on the PC. The local copy saves without automatically sending the prompt. |
| Finish and send | Wait for transcription, submit once, and check the website's new user message. |
| Slow transcription | Show pending feedback. Preserve the local copy; do not retry or send before readiness. |
| PC-started recording | Select its input context, observe supported state, and optionally start a local copy from now. |
| Switch tabs during completion | Further website actions stop after invalidation. Finalize the original local draft, leaving other drafts untouched. |
| Local input error | Website actions remain available. Inspect the recording diagnostic in Media. |
| Gemini microphone | Supported speech controls remain separate from response-generation controls. |
| WhatsApp voice note | Start, pause, resume, review, and send within the selected conversation. |
| Add files from phone | Resolve the attachment entry, create its phone request, and bind the chosen file to that input. |
| Add files from PC | Request an approved PC file through the existing phone file interface. |
| Ambiguous menu | Show Up, Down, Enter, and Escape with the focused item's available label. |
| Missing accessible menu | Use the existing PC keyboard or touchpad to complete selection. |

## Verification

- Backend suite: 85 passed; one optional live-browser test skipped.
- UI and extension suite: eighteen scripts passed.
- TypeScript checking and production static export passed.
- Adapter fixtures cover PC-started dictation, transcription, voice calls, mute, recording transitions, and generation-stop exclusion.
- Additional fixtures cover target loss, unconfirmed clicks, replaced composers, delayed attachment portals, delayed inputs, and ambiguous menus.
- A coordination fixture verifies saving the original local draft after tab changes and unconfirmed website completion.
- Chromium checks cover mobile navigation, composer, keyboard, source choice, voice display, draft library, and the four-button menu controller.

Results are recorded in `docs/engineering/VALIDATION-3.15.json`.
Rendered fixtures are in `docs/mobile-preview-3.15`.

## Current boundaries

Website fixtures simulate accessible DOM layouts. They do not establish compatibility with every current signed-in website layout.
Actual Windows WASAPI, AudioRelay, Android pickers, and signed-in ChatGPT, Gemini, and WhatsApp require device acceptance.

Observed DOM transitions do not prove microphone audio reached the website or that a server accepted a submission.
The interface distinguishes observed transitions from unconfirmed clicks.

Adapters currently recognize supported English accessible labels. Unsupported layouts retain the existing keyboard and touchpad path.
Menu controls act within a bound accessible webpage menu. Complex submenus and native dialogs can still require desktop controls.

Automatic attachments observe an intercepted or discovered file input and request creation.
The final website preview and server-side file acceptance must still be checked before sending.

Phone file selection still requires tapping its picker. Browser security prevents silently opening a phone picker without user activation.
The existing 20 MiB attachment transfer limit remains. Stage 2's compressed PC audio copies have separate storage rules.

Global attachment coordination, expanded composer touchpad, visible essential keys, and transport isolation remain Stage 4.
Complete real-device regression remains Stage 5. Zero delay and universal error-free website automation are not claimed.

## Remaining stages

| Stage | Status |
|---|---|
| 1 | Implemented; real-device acceptance pending |
| 2 | Implemented; real-device audio acceptance pending |
| 3 | Implemented and fixture-tested; live website acceptance pending |
| 4 | Pending |
| 5 | Pending |

## Primary references

- [OpenAI dictation FAQ](https://help.openai.com/en/articles/12168547-voice-dictation-faq)
- [OpenAI ChatGPT Voice](https://help.openai.com/en/articles/20001274-chatgpt-voice)
- [Google Gemini usage help](https://support.google.com/gemini/answer/13275745?hl=en)
- [W3C menu interaction pattern](https://www.w3.org/WAI/ARIA/apg/patterns/menubar/)
