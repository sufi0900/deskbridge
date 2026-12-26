# DeskBridge — Agent & Maintainer Guide

## Overview
**DeskBridge** (`https://github.com/sufi0900/deskbridge`) is a private, local-first Windows PC remote control and phone-to-PC Chrome attachment bridge.

## Repository Layout
- `companion/` — Python 3.12 FastAPI backend (`app.py`), Windows System Tray & Control Panel (`tray.py`), Chrome Native Messaging host (`native_host.py`, `native_host_main.py`, `install_extension.py`), portable path helpers (`paths.py`), and preflight checks (`preflight.py`).
- `apps/web/` — Next.js dashboard source and prebuilt static export (`apps/web/out`, bundled into `DeskBridge.exe` so end users don't need Node.js).
- `chrome-extension/` — Manifest V3 extension (`DeskBridge - Phone Attachments`) for opt-in website attachments & voice controls.
- `installer/` — PyInstaller spec (`deskbridge.spec`), Inno Setup 6 script (`deskbridge.iss`), icon generator (`make_icon.py`), local build script (`Build-Installer.ps1`), and 1-command release helper (`Release.ps1`).
- `.github/workflows/` — `ci.yml` (runs `pytest` on Ubuntu on every push/PR to `main`) and `release.yml` (builds `DeskBridge-Setup-<version>.exe` + `SHA256SUMS.txt` on Windows and publishes the GitHub Release on every `v*.*.*` tag push).

## Key Rules for Future Updates
1. **Keep user data portable:** Never hardcode drive letters like `D:\`. Always use `companion/paths.py` (`default_data_dir()`, `resource_root()`, `install_root()`).
2. **Never commit runtime secrets/artifacts:** `.venv/`, `.build-venv/`, `build/`, `dist/`, `installer/Output/`, `*.key`, `*.sqlite3`, `connection.json`, and `chrome-extension.json` must stay ignored.
3. **If you modify `apps/web/` frontend code:** Rebuild the static export (`cd apps/web && npm run build`) before releasing so `apps/web/out` stays in sync.
4. **Shipping a new production release:**
   - Commit all changes cleanly on `main`.
   - Run `.\installer\Release.ps1 <X.Y.Z>` (bumps `companion/paths.py`, `installer/deskbridge.iss`, and `README.md`, commits, tags `v<X.Y.Z>`, and pushes to `origin`).
   - GitHub Actions (`release.yml`) automatically builds `DeskBridge-Setup-<X.Y.Z>.exe` + `SHA256SUMS.txt` and publishes the GitHub Release, which installed DeskBridge tray apps detect via their built-in update checker.
