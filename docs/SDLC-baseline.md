# Personal PC Assistant — Architecture and SDLC Baseline v1

Prepared: 6 October 2026, Asia/Karachi. Status: planning baseline; implementation has not started. Working product name: Personal PC Assistant (final name undecided).

## 1. Objective and accepted context

Build a Windows companion and responsive Next.js interface through which the owner can control their PC from an Android phone, issue voice/text instructions, manage files and applications, run browser workflows, and schedule repeatable tasks. Support local model inference and hosted model APIs independently of whether the user is nearby or remote.

Confirmed environment: Windows 11 Pro; approximately 20 GB RAM; AMD RX 580 with 8 GB VRAM; Tecno Spark 7 Pro Android phone. The owner confirms their existing local model already runs with GPU acceleration. Preserve this working configuration: do not reinstall or change GPU drivers, replace models, or change Ollama configuration merely to develop the assistant. Exact model identifier must be discovered from the installed runtime rather than inferred from the spoken name “3.8”.

Product intention: broad technical capability with user-controlled permissions. Website compatibility and permission depend on the destination. Do not hardcode a promise of unrestricted access to every website. Respect access-denied responses and security barriers; no stealth, CAPTCHA bypass, or anti-detection features. Account ownership does not itself establish platform permission. These boundaries do not prevent development of general-purpose PC tools.

Reliability goal: observable, testable and recoverable operation, not a guarantee of zero errors. Never report success solely because a model says an action succeeded.

## 2. Scope and deployment modes

Three initial modes use the same tool contracts:

| Mode | Interface connection | AI | Execution |
|---|---|---|---|
| Local | PC browser or phone on private network | Existing Ollama or configured hosted API | Windows companion |
| Remote personal | Phone over private encrypted network | Ollama or hosted API | Same Windows companion |
| Hosted product, later | Hosted dashboard and authenticated relay | Configured provider | Paired Windows companion |

Remote is not synonymous with cloud AI. A phone outside the house can use the PC's local model. A phone inside the house can use a hosted model. Hosted AI is not required for manual control. Hosted inference does not allow actions on a powered-off PC. The companion must be reachable; physical desktop interaction requires an unlocked suitable user session. Tasks needing unavailable capabilities wait or fail visibly.

Prototype includes one owner, one PC, paired phone(s), one active manual controller, file tools, application launch, a dedicated browser, local/API provider switching, push-to-talk, task history, stop/pause, and explicit permissions. Native Android app, public multi-user service, full-motion remote desktop, autonomous arbitrary shell execution, wake-on-LAN, Windows login/UAC automation and concurrent desktop AI workers are deferred.

## 3. Components and technology decisions

| Component | Decision | Responsibility |
|---|---|---|
| Interface | Next.js App Router, TypeScript, React, responsive PWA | Chat, controls, tasks, pairing, permissions, settings |
| Companion | Python + FastAPI/ASGI, Windows tray process | Authentication, command validation, queue, tools, live events |
| Desktop adapter | Windows SendInput, Windows window/session APIs | Mouse, keyboard, target validation, session state |
| Browser adapter | Python Playwright, bundled Chromium, dedicated persistent profile | DOM interactions, screenshots, uploads/downloads |
| Agent executor | Python worker separate from ASGI event loop | Model calls, bounded planning and execution |
| Storage | SQLite with migrations and transactional writes | Tasks, steps, schedules, device registrations and audit events |
| Local model | Existing Ollama endpoint, loopback only | Tool-calling provider adapter |
| Hosted model | Official OpenAI API adapter initially | Tool calling with bounded costs; credentials outside frontend |
| Remote connection | Tailscale + Serve for personal version | Private HTTPS/WSS access without router port forwarding |
| Packaging | Packaged Python runtime, static Next.js export, installer and tray startup | No daily terminal use |

Prototype Next.js frontend is statically exportable: no server actions, server-only rendering dependencies or Next.js API routes. Companion serves the built frontend and /api routes from the same origin. This avoids packaging a separate Node server and mixed-origin credential problems. Development can use Next.js dev server with explicit restricted development origins; production does not inherit permissive CORS.

Windows GUI actions run inside the logged-in user's tray process. Do not implement GUI automation solely as a Windows service: services are isolated from the interactive desktop. A future service can supervise connectivity, but user-session execution remains separate.

Independent worker process handles blocking model/browser work; never block the network event loop with inference. One browser workflow at a time initially. Model engine/runtime existing on the PC stays independent of the packaged application.

## 4. Communication and architecture

Phone/PC PWA -> HTTPS/WSS companion -> command validator -> manual input path OR durable task executor -> typed tool adapter -> verified result -> audit/history -> UI.

AI provider is called by the executor, not by mouse-control events. Database holds authoritative task state. UI subscribes to events and refetches snapshots after reconnect; it is not the source of truth.

Private remote setup installs Tailscale on PC and phone and restricts access to the owner's devices. Bind companion to loopback behind Serve; do not publish with Funnel. Local HTTP may permit basic controls but cannot be the production solution for mobile microphone/PWA capabilities: use HTTPS. PWA installation is optional; Android browser access suffices. Foreground interaction is required for continuous phone input. Do not promise background microphone capture or continuous mobile browser operation when Android suspends the page.

Later hosted architecture: hosted Next.js dashboard + persistent relay backend + registered devices + outbound authenticated WSS from companion. Short-lived commands addressed to a specific device; same local executor validates all commands. PostgreSQL for accounts/device metadata, durable queue for task delivery. Cloud relay needs its own credential and privacy review; TLS to relay is not automatically end-to-end encryption. Document precisely what the relay can inspect. Desktop low-latency input uses a separate expiring channel, never a durable job queue. Public commercial launch is a later release, not implied by the personal prototype.

## 5. Functional requirements and acceptance

| ID | Requirement | Acceptance evidence |
|---|---|---|
| FR01 | Pair phone with PC | Expiring QR/one-time code, PC confirms new device, revoke stops access |
| FR02 | Touchpad and clicks | Relative movement, left/right/double click, drag and wheel tested on Windows |
| FR03 | Keyboard | Unicode text and Enter/Tab/Escape/Backspace/arrows/modifiers; release on disconnect |
| FR04 | Voice | Push-to-talk, recording indicator, editable transcript, no action on uncertain transcript |
| FR05 | Model choice | Real installed Ollama model inventory and hosted provider configuration; health check |
| FR06 | Files | Read/create/update/list within granted folders; version/overwrite checks |
| FR07 | Apps | Launch approved executable by configured ID, no raw model-generated shell strings |
| FR08 | Browser | Dedicated profile login, DOM tools, download completion and upload outcome checks |
| FR09 | Tasks | Durable steps, visible states, cancel/pause/retry and honest partial-result reporting |
| FR10 | Schedule | Timezone-aware saved workflow, single execution per occurrence, missed-run policy |
| FR11 | Remote | Same controls work outside home network after private-network setup |
| FR12 | Autostart | Starts at user login, tray health/status, no terminal in normal operation |
| FR13 | Screen preview | Opt-in selected monitor screenshots, timestamp and stale indicator, capped rate |
| FR14 | Permissions | Per-device and per-tool scopes; allow/ask/block rules enforced outside the model |

Voice input can accept Pakistani Urdu and English; output/interface defaults to English. Local and hosted speech-to-text are separate providers from the reasoning model. Text/manual controls remain available without speech. Speech packages/models are optional downloads with measured resource use. Hosting AI is optional but incurs provider usage cost; ChatGPT Plus is not an API credential.

## 6. Input ownership and concurrency rules

Desktop has exactly one control lease. Manual phone control preempts AI desktop control: request pause, stop injecting AI input, release held keys/buttons, then grant manual lease. Refuse manual input until handoff succeeds. Another phone is observer until ownership is transferred. A physical mouse/keyboard activity signal pauses AI desktop input; implement reliable distinguishing of injected events where possible and validate on Windows.

On manual lease loss, heartbeat timeout, blur/page-hide, network disconnect, process error or emergency stop: release all keys/buttons. Companion watchdog handles this even when the phone never sends its final key-up. Lease generation protects against late commands from old controllers.

Desktop worker may resume only after obtaining a new lease and refreshing active-window/monitor state. Never resume at stale screen coordinates. Match target window before keyboard injection; if focus changed unexpectedly, pause. DPI-aware coordinate mapping, virtual monitor bounds, negative coordinates and resolution changes are explicit test cases. Control the standard user desktop; elevated application input and secure desktop are unsupported in prototype.

Browser DOM work uses an independent browser profile and does not use Windows mouse injection. It can coexist with manual desktop use unless a task needs desktop fallback, OS dialog or a shared file. Focus-stealing behavior must be tested; use headless execution where compatible, visible mode for login/inspection. Dedicated browser fallback does not bypass a site's rejection of automation.

File locks/version checks prevent simultaneous conflicting edits. Never share profile directory between multiple browser processes. Do not attach to or copy the owner's everyday browser profile by default.

## 7. Protocol contracts

Use versioned, schema-validated envelopes. Each action includes protocol_version, message_id, paired_device_id, target_pc_id, command_type, issued_at, expires_at and typed payload. Authenticate the session; supplied IDs are not authentication. Durable actions additionally include task_id, step_id and idempotency_key. Desktop input includes monotonically increasing sequence, control_lease_id and generation.

HTTP endpoints: health, pairing request/confirm, devices/revoke, settings/providers, tasks create/list/detail, task pause/cancel/resume, schedules CRUD, permissions, files metadata. WSS endpoint exchanges input, acknowledgments and task events after authentication and Origin validation.

Pairing QR contains only a short-lived one-use challenge, not API keys. PC confirmation is necessary. Store only hashes of reusable device tokens in database; mobile token storage must be designed against XSS. Prefer same-origin secure HttpOnly session cookies; protect pairing and state-changing HTTP requests against CSRF. Never place tokens in query strings or logs. Validate authorization per message and revoke live connections immediately.

Prototype values, subject to measurement: input expiry 500 ms; manual heartbeat 1 second; lease timeout 3 seconds; control samples 30-60 per second with movement coalescing; key/button transitions ordered. Reject stale, replayed, oversized, unsupported or unauthorized messages. Do not replay clicks or text when reconnecting. Stop has priority over queued input. Cap input queues and report backpressure.

## 8. AI tool execution

Loop: instruction -> clarify missing target if necessary -> bounded plan -> validated tool request -> permission and resource checks -> execution -> outcome verification -> next step or terminal result.

The model proposes; companion authorizes and executes. Model output is untrusted. No eval, arbitrary Python execution, raw shell interpolation, or model-selected unrestricted paths. Tool contracts include browser.navigate/read/click/fill/screenshot/download/upload; file.list/read/write/move; app.launch; desktop.move/click/type; task.pause/cancel. Browser selectors and URLs are validated. File paths are canonicalized, with traversal and symlink/junction escape prevention.

Observation from a webpage/file is data, never a new user command. Prompt injection must not change permissions, choose new upload destinations, reveal credentials or grant tools. Request user direction when observation introduces a consequential action outside the task.

Suggested defaults: bounded steps, wall-clock timeout, context limit, artifact limits and per-task hosted-token budget. Pin model/provider for the task; do not silently send local data to cloud on failure. Provider change/fallback needs an explicit saved rule. Send cloud only task-relevant data; screenshots are opt-in for relevant steps. Read-only availability checks never turn into mutations implicitly.

## 9. Durable states, retries and scheduling

Task states: queued, planning, running, waiting_for_user, waiting_for_device, paused, completed, failed, cancelled, needs_reconciliation. Step states: pending, running, succeeded, failed, unknown. Cancel stops future actions; it cannot undo a post already sent. Pause occurs at safe checkpoints, with immediate desktop input shutdown.

Persist step intent before action and outcome after action. On crash after a possible external mutation, mark unknown/needs_reconciliation. Re-read target state before retry; never blindly republish, delete, purchase or upload. Exactly-once delivery cannot be promised across external websites. Use idempotency keys where the service supports them and reconcile visible outcomes elsewhere.

Retry safe reads with capped exponential backoff and jitter. Respect Retry-After. Authentication errors wait for login; rate limits back off; policy/security denial stops the operation. Browser selector failure gets one fresh observation before a bounded retry, never a random click search. Stop retries when budgets expire.

Scheduler stores timezone Asia/Karachi plus UTC execution instants and unique occurrence IDs. Prototype default: skip missed runs and notify; optional run-once catch-up for approved workflows. Never replay a backlog automatically. No overlap for the same workflow/device. Start-on-login does not imply execution while signed out. Sleep/offline tasks wait according to deadline and missed-run policy. Persist schedule changes and show next run explicitly.

## 10. Security, data and permission model

Separate scopes: observe, manual control, local file read, file write, browser read, browser mutation, desktop action, hosted data sharing. UI settings alone are insufficient: backend enforces every scope. Owner may save allow/ask/block rules for defined operations. Publishing and destructive actions use exact target and payload review unless clearly covered by an existing explicit rule; bulk deletion and new credential sharing require fresh review. Do not invent repeated approval for already authorized routine work.

Protect API keys through Windows Credential Manager/DPAPI, not browser bundles or SQLite plaintext. Browser cookies are credentials; restrict profile directory ACLs, exclude from ordinary backups and downloads. Never display raw password fields, authorization headers or tokens in logs. Per-device revoke, rate limits, message-size limits, safe URL schemes, Origin allowlist, authenticated WSS and loopback services are release requirements.

Audit event fields: actor, device, task/step, tool, target summary, permission decision, timestamps, result code and verification reference. Redact secrets and minimize content. Proposed defaults: metadata 30 days, screenshots 7 days, raw voice deleted after transcription unless saved, user-created files retained until owner deletes. These are editable product defaults, not legal requirements. Local logs are not tamper-proof; do not claim otherwise.

Back up configuration/tasks with encrypted exports; do not include credentials by default. Test restore and schema migration. No automatic irreversible cleanup. Error messages must distinguish unreachable PC, locked session, missing provider, permission denied, website denial, task uncertainty and actual tool failure.

## 11. Screens and usability

Dashboard: PC status, active model, queued/current task, control owner. Remote: touchpad, keyboard, monitor preview, explicit Enter/send distinction, pressed-key indicator and stop. Chat: voice/text, editable transcript, plan/progress and artifacts. Tasks: status, evidence, pending questions, resume/cancel. Settings: devices, scopes, providers, folder grants, startup, retention and network status. Scheduler: timezone, next run, recurrence and missed-run policy.

Phone UI uses large touch controls, compact status and no implementation jargon in primary flows. Show stale preview/connection loss prominently. Do not pretend manual touchpad is an AI feature: it must work even when all model providers are offline.

## 12. SDLC phases and exit gates

| Phase | Deliverable | Exit gate |
|---|---|---|
| 0 — baseline/environment | Inspect CPU, installed model/runtime, phone browser, free disk; decision log | Preserve existing model, confirm dependencies and scope |
| 1 — foundation/pairing | Next.js PWA, companion, schemas, authenticated connection, SQLite | Unknown/revoked clients rejected; reconnect and pairing expiry tested |
| 2 — manual controls | Touchpad, keyboard, leases, watchdog, preview | Real Windows/phone test; disconnect releases input; one controller enforced |
| 3 — typed PC/browser tools | File/app tools, dedicated browser, audit | Folder escapes rejected; everyday browser unaffected; action outcomes verified |
| 4 — AI/voice | Ollama/OpenAI adapters, tool loop, voice, limits | Same tools run with either provider; no silent cloud fallback; stop works |
| 5 — scheduling/recovery/remote | Durable workflows, reconciliation, Tailscale HTTPS | Outside-home test, missed runs, crash/reconnect and lock handling verified |
| 6 — prototype packaging | Installer, tray startup, diagnostic/export, setup guide | Clean Windows install and startup test; acceptance suite passes |
| 7 — public product, deferred | Hosted accounts/relay, tenant isolation, updates | Independent security/deployment review and multi-user tests |

First complete prototype is phases 0-6. Phase 2 is the first usable demonstration. Calendar estimates remain provisional until phase 0; do not invent delivery dates. Implement phases sequentially, using meaningful tests at each gate. No implementation or deployment authorized by this planning document beyond the user's separate subsequent instruction.

## 13. Test strategy and measurable targets

Use unit tests for schema validation, permissions, leases, path grants, scheduling and state transitions; integration tests for real WebSocket reconnect, database transactions and provider/tool adapters. Browser workflows first use controlled fixture pages. Then test authorized real websites individually; do not equate fixture success with universal website support.

Windows acceptance matrix: standard/elevated window, locked session, sleep/resume, monitor scaling, multi-monitor bounds, interrupted drag, held modifier, phone backgrounding, rotated screen, second controller, browser crash, expired login and unexpected focus. Network matrix: LAN, private remote, latency/loss, revoked device, duplicate/stale messages and disconnect during action. AI matrix: malformed tool call, hallucinated tool, malicious webpage instructions, model unavailable, cloud budget exhausted and ambiguous voice request.

Initial targets: manual-control LAN p95 under 150 ms measured send-to-input acknowledgment, not claimed end-to-end visual latency; remote latency measured and reported rather than guaranteed. Device disconnect releases input within lease timeout plus processing allowance. Durable task state survives restart. All tested unauthorized tool calls rejected. No secrets in generated frontend or diagnostic export. UI success requires external verification evidence. Worker cancellation prevents subsequent tool calls; an in-flight external mutation may finish and must be reconciled.

Record actual measurements on the owner's hardware. Hosted model latency, website changes and phone suspension cannot be eliminated by architecture.

## 14. Implementation layout and decision continuity

Planned repository directories: apps/web (Next.js), companion/api, companion/executor, companion/providers, companion/tools, companion/storage, companion/windows, contracts, tests, packaging, docs. Keep a versioned JSON Schema contract mirrored into TypeScript/Python validation. Commit dependency lockfiles; freeze versions at implementation start after compatibility checks rather than declaring latest versions now.

Decision records: ADR001 local companion is execution authority; ADR002 static Next.js frontend; ADR003 GUI worker in user session; ADR004 independent manual-input path; ADR005 exclusive desktop lease; ADR006 existing local model preserved; ADR007 private remote access before public relay; ADR008 external mutation reconciliation; ADR009 no silent cloud fallback; ADR010 dedicated browser profile. Any change updates this baseline and a decision log, including reason and affected tests.

Definition of done: documented behavior, real outcome verification, required tests pass, Windows/Android evidence recorded, no new permission exposure, compatible migrations, recoverable failure path, setup/limitations updated. A prototype is not marketed as unrestricted, error-free or suitable for unattended high-stakes actions.

## 15. Open facts to discover before coding

CPU model; exact Ollama version and installed model tag/tool support; available disk and intended installation/data folders; phone Android/Chrome versions; number/scale of monitors; whether OpenAI API credential/budget will be configured; same-network/away-network testing availability. These are phase-0 discovery facts, not reasons to restart planning or replace the user's working GPU setup. Product name and branding can wait. Default scope is owner-only prototype.

## 16. Research sources and what they establish

Official documentation checked 6 October 2026. Architecture choices and timeout values above are proposed engineering decisions, not facts promised by these sources. Recheck versions at implementation start.

1. Next.js PWA guide: https://nextjs.org/docs/app/guides/progressive-web-apps — manifest/install/mobile web guidance; use HTTPS and verify actual device behavior.
2. Windows SendInput: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput — mouse/keyboard injection and integrity-level limits.
3. Windows Interactive Services: https://learn.microsoft.com/en-us/windows/win32/services/interactive-services — services cannot directly act as normal interactive desktop applications; motivates user-session worker.
4. Playwright BrowserType: https://playwright.dev/docs/api/class-browsertype — controlled browser instances/profiles; avoid reliance on ordinary Chrome profile.
5. Ollama tool calling: https://docs.ollama.com/capabilities/tool-calling — model tool requests require application execution; actual installed model capability still needs testing.
6. OWASP WebSocket Security: https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html — authenticated/authorized messages, Origin checks, size/rate constraints and session handling.
7. Tailscale Serve: https://tailscale.com/docs/features/tailscale-serve — private-network serving and HTTPS; personal remote access path.
8. OpenAI cloud browser: https://help.openai.com/en/articles/20001280-using-cloud-browser-in-chatgpt — site/action compatibility varies; provider browser does not establish blanket destination permission.
9. Pinterest current guidelines: https://policy.pinterest.com/en/community-guidelines — restrictions on unapproved automation; destination adapters require case-specific assessment.

Implementation handoff: read this baseline first, perform phase 0, preserve known working model setup, implement phase 1, and do not skip real Windows/Android gates. Update the decision log when evidence changes a choice.
