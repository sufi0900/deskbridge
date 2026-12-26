# PC Assistant 3.11: Android app transfer

This update transfers a PC-held Android APK to the paired phone. It does not run Windows executables on Android or silently install apps. A browser dashboard cannot promise to launch Android's installer automatically; after downloading, tap Open in the Android download notification or open the APK in the phone's Downloads folder. A future native Android client can hand a downloaded file to the package installer, with Android permission and user confirmation still required.

## Update

1. In Task Scheduler, select the PC Assistant task and choose End. If running Start.ps1 manually, stop it with Ctrl+C instead. Check http://127.0.0.1:8765 no longer responds before replacing files.
2. Extract the ZIP to a temporary folder. Copy the contents of its PC-Assistant folder into D:\PC-Assistant, replacing existing files. Keep your existing .venv and D:\PC-Assistant-Data.
3. Run the PC Assistant task again (or Start.ps1). No new Python dependencies or extension reinstall are required.
4. Reload the phone dashboard with Tailscale connected. Confirm v3.11.

## Test with RustDesk

1. Download the Android standalone .apk from RustDesk's official website on your PC. Choose the variant compatible with your phone. A Windows .exe or .msi cannot install on Android.
2. For the simplest test, COPY the APK into D:\PC-Assistant-Data\Workspace. Alternatively, approve your PC Downloads folder once in PowerShell:

   powershell -NoProfile -ExecutionPolicy Bypass -File .\Owner.ps1 grant "$env:USERPROFILE\Downloads"

   Folder approval gives paired devices with tools permission access to files in that folder. Use the workspace copy if you prefer a narrower scope.
3. On the phone, open PC Assistant > Files. Choose the approved location, refresh if needed, and tap the APK.
4. Tap Download APK to phone. The APK is copied over the existing authenticated private connection. The PC copy remains unchanged.
5. Open Chrome's completed download notification, or the phone's file manager > Downloads > the APK. If Android asks, grant that browser/file manager permission to install unknown apps, then return and confirm Install. Labels vary on Tecno Android 11.
6. Open RustDesk from the Android launcher after installation.

## Limits

- Single APK downloads: 256 MiB. Other file downloads: 20 MiB. Uploads and website attachment transfers remain 20 MiB.
- The APK extension selects transfer handling; it does not prove the file is safe or compatible. Android validates the package during installation.
- APKM, APKS, XAPK and AAB are not standalone APKs. Use the publisher's standalone APK or Google Play.
- Opening a file in the PC's own File Explorer still acts on the PC. Transfer to phone happens through PC Assistant's Files screen.
- A Windows installer shows a Windows-only notice; Open on phone reports that it cannot run on Android. Download file remains available as a byte transfer.
- APKs are not executed, unpacked or installed by the PC companion.
- Installation, launching the installed app, and Android permission prompts remain on the phone. The web dashboard does not claim success for those steps.

Validation: automated UI checks and backend authentication, folder scope, APK MIME/content, size-limit and revocation checks. Physical installation must be tested on the user's Android phone.
