import json
import pytest
from companion.install_extension import prepare_install, extension_ids


def test_registration_preserves_other_profile_and_native_key(tmp_path):
    first='a'*32;second='b'*32
    manifest=prepare_install(first,tmp_path/'project',tmp_path/'data')
    key=tmp_path/'data/extension.key';original=key.read_text()
    prepare_install(second,tmp_path/'project',tmp_path/'data')
    d=json.loads(manifest.read_text())
    assert set(d['allowed_origins'])=={'chrome-extension://'+first+'/','chrome-extension://'+second+'/'}
    assert key.read_text()==original
    prepare_install(first,tmp_path/'project',tmp_path/'data')
    assert len(json.loads(manifest.read_text())['allowed_origins'])==2


def test_legacy_identity_remains_allowed_and_invalid_input_refused(tmp_path):
    data=tmp_path/'data';data.mkdir()
    (data/'chrome-extension.json').write_text(json.dumps({'extension_id':'a'*32}))
    prepare_install('b'*32,tmp_path,data)
    config=json.loads((data/'chrome-extension.json').read_text())
    assert extension_ids(config)==['a'*32,'b'*32]
    with pytest.raises(ValueError):prepare_install('not-an-extension',tmp_path,data)
    with pytest.raises(ValueError):extension_ids({'extension_ids':['bad']})


@pytest.mark.parametrize('identity',['a'*32,'b'*32])
def test_native_host_accepts_both_registered_origins(tmp_path,monkeypatch,identity):
    import io,struct,sys
    from types import SimpleNamespace
    from companion import native_host
    data=tmp_path/'data'
    prepare_install('a'*32,tmp_path,data);prepare_install('b'*32,tmp_path,data)
    monkeypatch.setattr(native_host,'ROOT',data)
    payload=json.dumps({'op':'status','token':'test'}).encode()
    source=io.BytesIO(struct.pack('=I',len(payload))+payload);output=io.BytesIO()
    monkeypatch.setattr(sys,'argv',['native_host','chrome-extension://'+identity+'/'])
    monkeypatch.setattr(sys,'stdin',SimpleNamespace(buffer=source));monkeypatch.setattr(sys,'stdout',SimpleNamespace(buffer=output))
    class Response(io.BytesIO):
        def __enter__(self):return self
        def __exit__(self,*_):self.close()
    class Opener:
        def open(self,request,timeout):return Response(b'{"ready":false}')
    monkeypatch.setattr(native_host.urllib.request,'build_opener',lambda *_:Opener())
    native_host.main()
    packet=output.getvalue();size=struct.unpack('=I',packet[:4])[0]
    assert json.loads(packet[4:4+size])=={'ready':False}


def test_native_host_refuses_unregistered_origin(tmp_path,monkeypatch):
    import io,sys
    from types import SimpleNamespace
    from companion import native_host
    data=tmp_path/'data';prepare_install('a'*32,tmp_path,data)
    monkeypatch.setattr(native_host,'ROOT',data)
    monkeypatch.setattr(sys,'argv',['native_host','chrome-extension://'+'c'*32+'/'])
    monkeypatch.setattr(sys,'stdin',SimpleNamespace(buffer=io.BytesIO()))
    output=io.BytesIO();monkeypatch.setattr(sys,'stdout',SimpleNamespace(buffer=output))
    native_host.main();assert output.getvalue()==b''
