import time
import base64
import pytest
from companion.pc_tools import Files
from companion.extension_bridge import ExtensionBridge

def test_bounded_transfer_and_expiry(tmp_path):
    files=Files(tmp_path);bridge=ExtensionBridge(files)
    with pytest.raises(ValueError):bridge.create('file:///private')
    token=bridge.create('https://example.com/path?private=secret','image/*')['token']
    assert bridge.pending()[0]['url']=='https://example.com'
    assert not bridge.status(token)['ready']
    files.path('workspace','photo.png').write_bytes(b'hello')
    bridge.attach(token,'workspace','photo.png')
    assert bridge.status(token)=={'ready':True,'name':'photo.png','size':5,'mime':'image/png'}
    assert base64.b64decode(bridge.chunk(token,0)['data'])==b'hello'
    with pytest.raises(ValueError):bridge.chunk(token,-1)
    bridge.requests[token]['expires']=time.monotonic()-1
    with pytest.raises(ValueError,match='expired'):bridge.status(token)

def test_scope_and_snapshot(tmp_path):
    files=Files(tmp_path);bridge=ExtensionBridge(files)
    token=bridge.create('https://example.com')['token']
    with pytest.raises(ValueError):bridge.attach(token,'workspace','../private')
    files.path('workspace','file.txt').write_bytes(b'original')
    bridge.attach(token,'workspace','file.txt')
    files.path('workspace','file.txt').write_bytes(b'changed')
    assert base64.b64decode(bridge.chunk(token,0)['data'])==b'original'
    bridge.cancel(token)
    with pytest.raises(ValueError):bridge.status(token)

def test_extension_endpoint_requires_secret(tmp_path):
    from companion.app import create_app
    from fastapi.testclient import TestClient
    app=create_app(tmp_path)
    with TestClient(app,base_url='http://127.0.0.1:8765',client=('127.0.0.1',40000)) as c:
        assert c.post('/extension/message',json={'op':'create','url':'https://example.com'}).status_code==403
        (tmp_path/'extension.key').write_text('local-secret')
        headers={'X-Extension-Key':'local-secret'}
        r=c.post('/extension/message',headers=headers,json={'op':'create','url':'https://example.com'})
        assert r.status_code==200
        assert c.post('/extension/message',headers=headers,json={'op':'status','token':r.json()['token']}).json()['ready'] is False
        assert c.post('/api/extension/attach',headers={'origin':'http://testserver'},json={'token':r.json()['token'],'folder':'workspace','path':'x'}).status_code in (401,403)

def test_revocation(tmp_path):
    files=Files(tmp_path);bridge=ExtensionBridge(files)
    token=bridge.create("https://example.com")["token"]
    files.path("workspace","a.txt").write_bytes(b"x")
    bridge.attach(token,"workspace","a.txt","phone")
    bridge.authorized=lambda did:False
    with pytest.raises(ValueError,match="revoked"):bridge.chunk(token,0)
