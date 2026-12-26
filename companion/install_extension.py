"""Install one native host while preserving registrations for other Chrome profiles."""
import json
from pathlib import Path
import re
import secrets
import sys


def extension_ids(config):
    values = list(config.get('extension_ids', []))
    if config.get('extension_id'):
        values.append(config['extension_id'])
    if any(not isinstance(value, str) or not re.fullmatch('[a-p]{32}', value) for value in values):
        raise ValueError('Invalid registered extension identity')
    return sorted(set(values))


def prepare_install(extension_id, project, data):
    if not re.fullmatch('[a-p]{32}', extension_id):
        raise ValueError('Invalid Chrome extension ID')
    root = Path(data)
    project = Path(project).resolve()
    root.mkdir(parents=True, exist_ok=True)
    config_path = root / 'chrome-extension.json'
    existing = json.loads(config_path.read_text()) if config_path.exists() else {}
    identities = sorted(set(extension_ids(existing) + [extension_id]))
    if len(identities) > 32:
        raise ValueError('Too many registered extensions')
    key = root / 'extension.key'
    if not key.exists():
        key.write_text(secrets.token_urlsafe(48))
    config_path.write_text(json.dumps({'extension_id': extension_id, 'extension_ids': identities}))
    batch = root / 'chrome-native-host.cmd'
    native_exe = project / 'DeskBridgeNativeHost.exe'
    if native_exe.is_file():
        cmd_line = '"' + str(native_exe) + '" %*\r\n'
    else:
        cmd_line = '"' + str(project / '.venv/Scripts/python.exe') + '" -m companion.native_host %*\r\n'
    batch.write_text('@echo off\r\nset "PC_ASSISTANT_DATA=' + str(root) + '"\r\ncd /d "' + str(project)
                     + '"\r\n' + cmd_line, newline='')
    manifest = root / 'chrome-native-host.json'
    manifest.write_text(json.dumps({'name': 'com.pcassistant.attachments',
        'description': 'DeskBridge profile-aware attachment transport', 'path': str(batch),
        'type': 'stdio', 'allowed_origins': ['chrome-extension://' + identity + '/' for identity in identities]}))
    return manifest


def main():
    import winreg
    extension_id, project, data = sys.argv[1:]
    manifest = prepare_install(extension_id, project, data)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                         r'Software\Google\Chrome\NativeMessagingHosts\com.pcassistant.attachments') as key:
        winreg.SetValueEx(key, '', 0, winreg.REG_SZ, str(manifest))
    print('Chrome native bridge installed. Existing profile registrations were preserved.')


if __name__ == '__main__':
    main()
