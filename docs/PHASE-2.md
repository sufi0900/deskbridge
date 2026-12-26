# Phase 2 technical contract

- Existing SQLite schema, owner key and 30-day browser sessions are preserved.
- Windows adapter uses ctypes SendInput with pointer-sized extra info and the complete mouse/keyboard INPUT union. Non-Windows hosts reject acquisition.
- All desktop mutation messages use the existing origin/host allowlist, cookie authentication and per-session CSRF. No arbitrary shell, paths, URLs or key codes are accepted.
- Lease belongs to a WebSocket connection, not just a device. Acquire is explicit, never automatic on reconnect. Heartbeat every two seconds; six-second monotonic timeout; lifespan watchdog checks every 250 ms.
- Input sequence starts at 1 after acquisition and must increase by exactly one. Max 80 actions/second, 4096-character message, 500-character text, ±200 relative mouse delta, ±5 scroll notches, fixed named keys/shortcuts. Phone pointer events are throttled to 30/second.
- Stop clears remote ownership and releases tracked drag state. Disconnect, revocation and server shutdown also release. No raw text is written to audit logs.
- Owner stop endpoint runs on the event loop with lease mutation; input actions do not yield during ownership check/execution. Run one server worker only.
- Status protocol retains version 1 with phase 2 and additive control fields. Phase 1 pairing remains compatible.
- The physical mouse/keyboard is not locked or isolated. No promise of conflict-free concurrent physical desktop use. Independent browser worker is a later phase.
- Secure desktop/elevated applications are outside scope. SendInput can fail, and desktop application handling of Unicode varies. A returned send count is not proof that a target app accepted text.

## 2.1 transport and typing changes

Input actions now return input_ack with their sequence. Live keyboard waits for one acknowledgement at a time and computes the changed suffix. Bounded edit transactions use up to 128 backspaces and 128 characters. Character sends yield to the event loop every 12 ms; ownership and device authorization are checked between each input. Stop/revoke from another paired connection or the PC command can interrupt a transaction. The issuing socket processes messages sequentially, so its own stop can wait for the current bounded transaction. Old Phase 2 text packets still work, using the paced path. No typed text is logged.

Expanded touchpad uses browser fullscreen where available with a fixed viewport fallback. Rotation is permitted; OS navigation is not disabled. Tap threshold is 8 CSS pixels / 300 ms; pointer cancellation does not click. Live typing composition is committed before transmission. Cursor synchronization is a session assumption, not desktop document readback.

## 2.2 UI stability

Typing-in-flight remains a ref used to serialize actions; it no longer toggles control disabled styling or dynamic helper text. Remote is memoized and send/edit callbacks are stable for the session. Identical control statuses retain object identity. These changes address repeated opacity changes and mobile layout shifts without changing the text-input adapter.
