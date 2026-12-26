# Version 3.8: normal Chrome attachment choices

This is a prototype extension for your everyday Chrome, separate from assistant Chrome. It does not copy your profile, enable remote debugging, or require you to log in again.

## Install once

1. Stop the existing server with Ctrl+C. Replace project files under D:\PC-Assistant while preserving .venv and your existing data. Start Start.ps1 again. No additional Python dependency is needed when upgrading from 3.7.
2. In normal PC Chrome, open chrome://extensions. Enable Developer mode, click Load unpacked, and select D:\PC-Assistant\chrome-extension.
3. Copy the extension's ID shown there.
4. In PowerShell run:

```powershell
cd D:\PC-Assistant
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Chrome-Bridge.ps1
```

Paste the ID when asked. This registers a native messaging host only for that extension in your Windows user account. Keep the project at its installed path.
5. Reload the website. Click the extension toolbar icon to enable attachment choices for that tab. Clicking again disables them. Enable again after a page reload/navigation.
6. Keep your paired phone's private HTTPS dashboard open, with tools permission enabled.

## Use

Click a website's photo/file attachment button in the enabled PC tab. From PC opens Chrome's ordinary file picker ON THE PC. It does not open a mobile file explorer. From phone creates a request in the phone dashboard's Normal Chrome attachments section. Tap Choose phone file there to open Android's picker. Select a file; transfer and attachment are automatic. Verify the website preview before sending.

Android requires that phone tap: a remote PC click cannot silently open Android's gallery. Websites may upload immediately on selection; this bridge never clicks Send/Publish. A copy remains in the PC workspace, under a generated filename. Cancel dismisses the pending request. Requests expire after two minutes. Restarting the server invalidates outstanding requests.

## Limits and diagnosis

One file per request, non-empty, maximum 20 MiB. Folder selection works From PC only. Main-frame ordinary HTML file inputs are supported. Custom pickers, cross-origin frames, closed shadow roots, sites that reject synthetic file-change events, native desktop apps and browser-internal pages are not supported. This is not a universal website guarantee.

If the extension reports a missing native host, rerun the installer with its current ID and check that the original project and .venv paths still exist. If no phone request appears, check pairing/tools permission and keep the dashboard open. If the PC choice fails, try Chrome's original picker with the extension disabled. Do not disable browser security.

For updates, replace files, restart the server, then click Reload on the extension card and reload the website. If you move the extension folder, its ID may change; register its new ID. To uninstall, remove the Chrome extension and delete only HKCU\Software\Google\Chrome\NativeMessagingHosts\com.pcassistant.attachments using Registry Editor. Other application data can remain.

## Security and verification

The native host accepts a narrow operation list, uses a local secret that never enters the website, and contacts loopback only. Requests are bound to Chrome tab/document identity and expire. Phone transfer requires paired-device permission and CSRF authorization. Transfer snapshots are bounded; device revocation or tools withdrawal blocks subsequent downloads. No arbitrary filesystem reads or shell commands are exposed to the extension.

Automated backend and DOM checks cover authorization, file scoping, snapshot transfer, expiry, revocation and the From PC picker route. The actual Windows registry/native host/Android end-to-end flow still requires your device acceptance test; it has not been validated on Windows in this build environment.
