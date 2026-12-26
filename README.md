# DeskBridge

**Private phone-to-PC remote control and browser attachment bridge for Windows.**

Control your Windows PC privately from your Android phone (or local browser) — including touchpad & keyboard input, approved file & APK transfers, app window controls, a dedicated browser, and **direct phone-to-PC website attachments & voice controls** (e.g., send photos or files straight from your phone into ChatGPT, Gemini, or WhatsApp Web on your PC).

> **Local-first & private by design:** DeskBridge listens on `127.0.0.1:8765` only — no third-party cloud relay sees your screen, files, or sessions. Remote phone access uses your own private **Tailscale** HTTPS network (`tailscale serve`).

---

## Features

- **Secure Device Pairing:** Single-use 8-digit pairing codes (5-minute expiry), explicit PC approval, per-device tools permission, and instant revocation.
- **Desktop Remote Control:** Touchpad/mouse gestures, keyboard input, and app window management.
- **File Transfers & APK Handoff:** Browse approved folders, upload/download files, and transfer Android APKs (up to 256 MiB).
- **Phone-to-PC Chrome Attachments (`chrome-extension/`):** Click "Add file" on supported PC websites (like ChatGPT) and choose **From phone** to pick a file directly from your Android gallery and attach it automatically.
- **Direct Website Voice Controls:** Control website microphone capture, mute/unmute, finish, and cancel from your phone without creating duplicate local recordings.
- **Zero-Node Runtime:** Includes the prebuilt web dashboard (`apps/web/out`), so end users only need Python 3.12 on Windows.

---

## Requirements

- **Windows 10 / 11**
- **Python 3.12** (with the Windows `py` launcher)
- **Tailscale** (optional, for private HTTPS access from your phone)
- **Google Chrome** (optional, for the website attachment & voice extension)

---

## Quick Start (Windows)

### 1. Clone or Download
```powershell
git clone https://github.com/sufi0900/deskbridge.git
cd deskbridge
```

### 2. Run One-Time Setup
Creates a private `.venv` and a user-protected data folder at `%LOCALAPPDATA%\PC-Assistant-Data` (override anytime with `$env:PC_ASSISTANT_DATA`):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
```

### 3. Start DeskBridge
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```
Keep this window open (`Ctrl+C` stops it). Health check: `http://127.0.0.1:8765/api/health`.

### 4. Pair Your Browser or Phone
Open `http://127.0.0.1:8765` on your PC. In a second PowerShell window:
```powershell
.\Owner.ps1 code
```
Enter the 8-digit code on the dashboard and click **Request connection**, then approve it on your PC:
```powershell
.\Owner.ps1 pending
.\Owner.ps1 approve REQUEST_ID
```
To enable file/app/website tools (required for phone-to-PC attachments) on a paired device:
```powershell
.\Owner.ps1 devices
.\Owner.ps1 tools-on DEVICE_ID
```

---

## Connect Your Android Phone Privately (Tailscale)

1. Install **Tailscale** on both your Windows PC and Android phone and sign in to the same account.
2. On your PC, run:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\Enable-Private-Access.ps1
   ```
3. Restart `Start.ps1`, then open the printed `https://<your-pc>.ts.net` URL in Chrome on your Android phone.
4. Generate a fresh pairing code with `.\Owner.ps1 code`, submit it on your phone, keep the **"Waiting for approval"** page open, and approve + enable tools on your PC (`.\Owner.ps1 approve <ID>` and `.\Owner.ps1 tools-on <ID>`).

---

## Chrome Extension (Phone-to-PC Website Attachments & Voice)

1. Open `chrome://extensions` in Google Chrome, enable **Developer mode**, click **Load unpacked**, and select `chrome-extension/`.
2. Copy the 32-letter Extension ID shown on the card.
3. Register the native messaging bridge for your Windows account:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Chrome-Bridge.ps1
   ```
4. Visit a website (e.g., ChatGPT), click the **DeskBridge** toolbar icon → **Enable this website**, and reload the tab.
5. Verify local readiness anytime:
   ```powershell
   .\Test-Readiness.ps1
   ```

---

## Managing Devices

```powershell
.\Owner.ps1 devices              # List paired devices
.\Owner.ps1 tools-on DEVICE_ID   # Grant file/app/attachment tools permission
.\Owner.ps1 tools-off DEVICE_ID  # Revoke tools permission
.\Owner.ps1 revoke DEVICE_ID     # Immediately revoke device access
```

---

## Development & Testing

### Backend Tests (Python)
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
```

### Frontend Dashboard (`apps/web`)
Requires Node.js only if you modify the dashboard UI:
```powershell
cd apps\web
npm ci
npm run typecheck
npm run build
```

---

## Project Structure

- `companion/` — Python FastAPI backend, pairing/auth, native messaging host, input/app/file tools
- `apps/web/` — Next.js dashboard source and static export (`apps/web/out`)
- `chrome-extension/` — Manifest V3 extension for opt-in website attachments & voice controls
- `tests/` — Automated backend and UI tests
- `docs/` — Architecture notes, release history, and validation docs

---

## License

MIT License — see [LICENSE](LICENSE).
