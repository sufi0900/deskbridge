import json
from pathlib import Path
import sys
from companion import preflight


def project(tmp_path):
    (tmp_path / 'chrome-extension').mkdir()
    (tmp_path / 'chrome-extension/manifest.json').write_text(json.dumps({'version': '0.3.20'}))
    (tmp_path / 'apps/web/out').mkdir(parents=True)
    (tmp_path / 'apps/web/out/index.html').write_text('<html></html>')
    return tmp_path


def test_readiness_never_claims_live_acceptance(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, 'health', lambda: {'status': 'online', 'release': '3.20'})
    monkeypatch.setattr('companion.voice_codec.executable', lambda: 'local-encoder')
    report = preflight.collect(project(tmp_path), tmp_path)
    checks = {c['check']: c for c in report['checks']}
    assert checks['companion']['status'] == 'pass'
    assert checks['extension_files']['status'] == 'pass'
    assert checks['live_acceptance']['status'] == 'pending'
    assert 'key' not in json.dumps(report)


def test_release_mismatch_blocks_but_encoder_is_not_required(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, 'health', lambda: {'status': 'online', 'release': '3.16'})
    def failure():
        raise RuntimeError('private device host error should not appear')
    monkeypatch.setattr('companion.voice_codec.executable', failure)
    report = preflight.collect(project(tmp_path), tmp_path)
    checks = {c['check']: c for c in report['checks']}
    assert checks['companion']['status'] == 'fail'
    assert 'opus_encoder' not in checks
    assert report['blocking_failures'] >= 1
    assert 'private device' not in json.dumps(report)


def test_report_cli_writes_only_requested_output(tmp_path, monkeypatch, capsys):
    report = {'blocking_failures': 1, 'checks': [{'status': 'fail', 'check': 'companion', 'message': 'Start companion.'}]}
    monkeypatch.setattr(preflight, 'collect', lambda *_: report)
    target = tmp_path / 'report.json'
    monkeypatch.setattr(sys, 'argv', ['preflight', '--output', str(target)])
    assert preflight.main() == 1
    assert json.loads(target.read_text()) == report
    assert 'Live acceptance remains pending' in capsys.readouterr().out


def test_windows_checks_do_not_open_audio_or_expose_tailscale_identity(tmp_path, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(preflight, 'os', SimpleNamespace(name='nt', environ={}))
    monkeypatch.setattr(preflight, 'native_registration', lambda *_: None)
    monkeypatch.setattr(preflight, 'health', lambda: {'status': 'online', 'release': '3.20'})
    monkeypatch.setattr('companion.voice_codec.executable', lambda: 'encoder')
    monkeypatch.setitem(sys.modules, 'sounddevice', SimpleNamespace(query_devices=lambda: [{'max_input_channels': 1}]))
    monkeypatch.setattr(preflight.shutil, 'which', lambda _: 'tailscale')
    monkeypatch.setattr(preflight, 'run', lambda _: SimpleNamespace(returncode=0, stdout=b'{"BackendState":"Running","Self":{"DNSName":"private-name","ID":"private-id"}}'))
    report = preflight.collect(project(tmp_path), tmp_path)
    checks = {c['check']: c for c in report['checks']}
    assert 'audio_inputs' not in checks
    assert checks['tailscale']['status'] == 'pass'
    assert checks['live_acceptance']['status'] == 'pending'
    assert 'private-name' not in json.dumps(report)
    assert 'private-id' not in json.dumps(report)


def test_native_registration_validates_identity_without_reading_keys(tmp_path, monkeypatch):
    from types import SimpleNamespace
    data = tmp_path / 'data'
    data.mkdir()
    extension_id = 'a' * 32
    (data / 'chrome-extension.json').write_text(json.dumps({'extension_id': extension_id}))
    (data / 'chrome-native-host.cmd').write_text(str(tmp_path) + '\n' + str(tmp_path / '.venv/Scripts/python.exe'))
    manifest = {'name': preflight.HOST, 'type': 'stdio', 'path': str(data / 'chrome-native-host.cmd'),
                'allowed_origins': ['chrome-extension://' + extension_id + '/']}
    (data / 'chrome-native-host.json').write_text(json.dumps(manifest))
    (data / 'extension.key').write_text('private-key-content')
    class Key:
        def __enter__(self):return self
        def __exit__(self, *_):pass
    registry = SimpleNamespace(HKEY_CURRENT_USER=1, OpenKey=lambda *_: Key(),
                               QueryValueEx=lambda *_: (str(data / 'chrome-native-host.json'), 1))
    monkeypatch.setitem(sys.modules, 'winreg', registry)
    original = Path.read_text
    def read(path, *args, **kwargs):
        assert path.name != 'extension.key'
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'read_text', read)
    preflight.native_registration(data, tmp_path)
    manifest['allowed_origins'] = ['chrome-extension://' + 'b' * 32 + '/']
    (data / 'chrome-native-host.json').write_text(json.dumps(manifest))
    import pytest
    with pytest.raises(ValueError):preflight.native_registration(data, tmp_path)
