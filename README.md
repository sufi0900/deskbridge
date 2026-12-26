# DeskBridge

**Private phone-to-PC remote control and browser attachment bridge for Windows.**

Control your Windows PC privately from your Android phone (or local browser) — including touchpad & keyboard input, approved file & APK transfers, app window controls, a dedicated browser, and **direct phone-to-PC website attachments & voice controls** (e.g., send photos or files straight from your phone into ChatGPT, Gemini, or WhatsApp Web on your PC).

> **Local-first & private by design:** DeskBridge listens on `127.0.0.1:8765` only — no third-party cloud relay sees your screen, files, or sessions. Remote phone access uses your own private **Tailscale** HTTPS network (`tailscale serve`).

---

## Features

- **Windows Installer & System Tray App:** Double-click `DeskBridge-Setup.exe` — no Python install or PowerShell commands required. Includes a dark-theme Control Panel, system tray icon, optional auto-start on login, and built-in GitHub update checker.
- **Secure Device Pairing:** Single-use 8-digit pairing codes (5-minute expiry), explicit PC approval, per-device tools permission, and instant revocation.
- **Desktop Remote Control:** Touchpad/mouse gestures, keyboard input, and app window management.
- **File Transfers & APK Handoff:** Browse approved folders, upload/download files, and transfer Android APKs (up to 256 MiB).
- **Phone-to-PC Chrome Attachments (`chrome-extension/`):** Click "Add file" on supported PC websites (like ChatGPT) and choose **From phone** to pick a file directly from your Android gallery and attach it automatically.
- **Direct Website Voice Controls:** Control website microphone capture, mute/unmute, finish, and cancel from your phone without creating duplicate local recordings.

---

## Quick Start (Windows Installer — Recommended)

1. Download **`DeskBridge-Setup-1.2.0.exe`** from the [Latest GitHub Release](https://github.com/sufi0900/deskbridge/releases/latest).
2. Run the installer (no admin prompt required) and launch **DeskBridge**.
3. In the **DeskBridge Control Panel** (or system tray icon):
   - Click **Open Dashboard** to open `http://127.0.0.1:8765` on your PC.
   - Click **Generate 8-Digit Code**, enter it in the dashboard, and click **Approve** (Tools permission is enabled automatically).
4. **For Android phone access:**
   - Install **Tailscale** on both your Windows PC and Android phone and sign in to the same account.
   - Click **Setup Tailscale** in the DeskBridge Control Panel, then open your private `https://<your-pc>.ts.net` URL on your phone.
5. **For Phone-to-PC Chrome Attachments (ChatGPT, Gemini, etc.):**
   - Click **Register Chrome Extension** in the DeskBridge Control Panel.
   - Load the `chrome-extension/` folder in `chrome://extensions` (Developer mode → Load unpacked), paste the 32-letter Extension ID, then click the DeskBridge toolbar icon on any website tab to enable it.

*(Your paired devices and settings are stored separately in `%LOCALAPPDATA%\PC-Assistant-Data`, so future updates never wipe your pairings.)*

---

## Build the Windows Installer Yourself

Requires **Windows 10/11**, **Python 3.12**, and **Inno Setup 6** (`winget install --id JRSoftware.InnoSetup --exact`):

```powershell
git clone https://github.com/sufi0900/deskbridge.git
cd deskbridge
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\Build-Installer.ps1
```

Outputs:
- Portable app bundle: `dist\DeskBridge\DeskBridge.exe`
- Windows installer: `installer\Output\DeskBridge-Setup-1.2.0.exe`

### Publishing Future Releases Automatically (GitHub Actions)
Push any `v*.*.*` tag — or run the 1-command release helper — and GitHub Actions automatically builds `DeskBridge-Setup-<version>.exe`, generates `SHA256SUMS.txt`, and publishes the GitHub Release:
```powershell
.\installer\Release.ps1 1.1.1
```

---

## Run From Source (Developer Mode)

```powershell
git clone https://github.com/sufi0900/deskbridge.git
cd deskbridge
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start.ps1
```

Or launch the System Tray Control Panel directly from source:
```powershell
.\.venv\Scripts\python.exe -m companion.tray
```

Terminal owner commands remain supported via `Owner.ps1`:
```powershell
.\Owner.ps1 code
.\Owner.ps1 pending
.\Owner.ps1 approve REQUEST_ID
.\Owner.ps1 devices
.\Owner.ps1 tools-on DEVICE_ID
.\Owner.ps1 revoke DEVICE_ID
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

- `companion/` — Python FastAPI backend, pairing/auth, Windows tray app (`tray.py`), native messaging host, input/app/file tools
- `apps/web/` — Next.js dashboard source and static export (`apps/web/out`)
- `chrome-extension/` — Manifest V3 extension for opt-in website attachments & voice controls
- `installer/` — PyInstaller spec (`deskbridge.spec`), Inno Setup script (`deskbridge.iss`), and build script (`Build-Installer.ps1`)
- `tests/` — Automated backend and UI tests
- `docs/` — Architecture notes, release history, and validation docs

---

## Code Signing Policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org). *(Application pending — releases are unsigned until approval.)*

- **Committers and reviewers:** [sufi0900](https://github.com/sufi0900)
- **Approvers:** [sufi0900](https://github.com/sufi0900)
- Only binaries built by GitHub Actions from this public repository are signed.

**Privacy policy:** This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. The only automatic request is a read-only update check to the GitHub Releases API. Full policy: https://deskbridge-web.vercel.app/privacy

---

## License

MIT License — see [LICENSE](LICENSE).
