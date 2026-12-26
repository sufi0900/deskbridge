"""Read-only local checks. Never starts capture, changes registration, or reads key contents."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

HOST = 'com.pcassistant.attachments'
RELEASE = '3.20'


def run(command):
    return subprocess.run(command, capture_output=True, timeout=10,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)


def health():
    request = urllib.request.Request('http://127.0.0.1:8765/api/health')
    # Local companion only. Ignore proxy settings and never send credentials.
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=3) as response:
        return json.load(response)


def native_registration(data, project):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r'Software\Google\Chrome\NativeMessagingHosts' + '\\' + HOST) as key:
        registered = Path(winreg.QueryValueEx(key, '')[0])
    expected = data / 'chrome-native-host.json'
    if registered.resolve() != expected.resolve():
        raise ValueError('Registration points to another installation.')
    manifest = json.loads(expected.read_text())
    config = json.loads((data / 'chrome-extension.json').read_text())
    from .install_extension import extension_ids
    identities = extension_ids(config)
    if not identities:
        raise ValueError('Extension identity is invalid.')
    if (manifest.get('name') != HOST or manifest.get('type') != 'stdio'
            or set(manifest.get('allowed_origins', [])) != {'chrome-extension://' + identity + '/' for identity in identities}
            or Path(manifest.get('path', '')).resolve() != (data / 'chrome-native-host.cmd').resolve()
            or not (data / 'chrome-native-host.cmd').is_file()
            or not (data / 'extension.key').is_file()):
        raise ValueError('Native registration is incomplete.')
    launcher = (data / 'chrome-native-host.cmd').read_text()
    valid_targets = (str(project / '.venv/Scripts/python.exe'), str(project / 'DeskBridgeNativeHost.exe'))
    if str(project) not in launcher or not any(target in launcher for target in valid_targets):
        raise ValueError('Native launcher points to another project.')


def collect(project, data):
    checks = []

    def add(name, status, message):
        checks.append({'check': name, 'status': status, 'message': message})

    windows = os.name == 'nt'
    add('windows', 'pass' if windows else 'pending',
        'Windows host detected.' if windows else 'Run this check on the Windows PC for device acceptance.')
    expected = project / '.venv' / 'Scripts' / 'python.exe'
    add('project_python', 'pass' if windows and Path(sys.executable).resolve() == expected.resolve() else 'pending',
        'Project interpreter selected.' if windows and Path(sys.executable).resolve() == expected.resolve()
        else 'Use Test-Readiness.ps1 with the installed project environment.')
    for package in ('fastapi', 'uvicorn', 'playwright'):
        try:
            version = importlib.metadata.version(package)
            add('package_' + package, 'pass', 'Installed version: ' + version)
        except importlib.metadata.PackageNotFoundError:
            add('package_' + package, 'fail', 'Missing package. Run Setup.ps1.')
    try:
        d = health()
        if d.get('status') != 'online' or d.get('release') != RELEASE:
            add('companion', 'fail', 'Companion release differs or is offline. Restart this release with Start.ps1.')
        else:
            add('companion', 'pass', 'Local companion is online with release ' + RELEASE + '.')
    except Exception:
        add('companion', 'fail', 'Local companion did not respond. Keep Start.ps1 running and retry.')
    try:
        manifest = json.loads((project / 'chrome-extension' / 'manifest.json').read_text())
        ok = manifest.get('version') == '0.' + RELEASE
        add('extension_files', 'pass' if ok else 'fail',
            'Extension files match this release.' if ok else 'Replace the extension files with this release.')
    except Exception:
        add('extension_files', 'fail', 'Extension manifest is missing or invalid.')
    add('dashboard_files', 'pass' if (project / 'apps/web/out/index.html').is_file() else 'fail',
        'Built dashboard found.' if (project / 'apps/web/out/index.html').is_file() else 'Built dashboard missing.')
    existing = data
    while not existing.exists() and existing != existing.parent:
        existing = existing.parent
    try:
        free = shutil.disk_usage(existing).free
        add('disk_reserve', 'pass' if free >= 128 * 1024 * 1024 else 'fail',
            'Available space: ' + str(free // (1024 * 1024)) + ' MiB. File operations require a 128 MiB reserve.')
    except OSError:
        add('disk_reserve', 'fail', 'Data disk space could not be checked.')
    if windows:
        try:
            native_registration(data, project)
            add('native_registration', 'pass', 'Native host registration and extension identity match.')
        except Exception:
            add('native_registration', 'fail', 'Native registration is incomplete. Run Install-Chrome-Bridge.ps1 for this installation.')
        executable = shutil.which('tailscale')
        if not executable:
            candidate = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Tailscale/tailscale.exe'
            if candidate.is_file():
                executable = str(candidate)
        try:
            if not executable:
                raise ValueError('Not installed')
            result = run([executable, 'status', '--json'])
            connected = result.returncode == 0 and json.loads(result.stdout).get('BackendState') == 'Running'
            add('tailscale', 'pass' if connected else 'fail',
                'Tailscale is running. Phone connectivity still requires a live check.' if connected
                else 'Tailscale is not running. Connect it before testing the phone.')
        except Exception:
            add('tailscale', 'fail', 'Tailscale status unavailable. Check the installation and sign-in.')
    else:
        for name in ('native_registration', 'tailscale'):
            add(name, 'pending', 'Requires the Windows installation.')
    add('live_acceptance', 'pending',
        'Pairing, enabled website tabs, website voice, attachments, and Android gestures require manual device tests.')
    return {'schema': 1, 'release': RELEASE, 'at': datetime.now(timezone.utc).isoformat(),
            'scope': 'Local readiness only; not end-to-end acceptance.',
            'blocking_failures': sum(c['status'] == 'fail' for c in checks), 'checks': checks}


def main():
    from .paths import default_data_dir, install_root
    parser = argparse.ArgumentParser(description='Read-only DeskBridge readiness checks.')
    parser.add_argument('--data', type=Path, default=default_data_dir())
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = collect(install_root(), args.data)
    for check in report['checks']:
        print(check['status'].upper() + ' ' + check['check'] + ': ' + check['message'])
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print('Report saved. Live acceptance remains pending.')
    return 1 if report['blocking_failures'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
