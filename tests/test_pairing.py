import sqlite3
import pytest
from fastapi.testclient import TestClient
from companion.app import create_app

@pytest.fixture
def setup(tmp_path):
    app=create_app(tmp_path,origins=['http://testserver'])
    client=TestClient(app)
    owner={'x-owner-key':(tmp_path/'owner.key').read_text()}
    return client,owner,tmp_path

def pair(client,owner):
    code=client.post('/owner/code',headers=owner).json()['code']
    request=client.post('/api/pair/request',json={'code':code,'name':'Android'},headers={'origin':'http://testserver'}).json()
    return code,request

def claim(client,request):
    return client.post('/api/pair/claim',json={'receipt':request['receipt']},headers={'origin':'http://testserver'})

def test_approval_replay_revocation(setup):
    c,o,p=setup
    assert c.get('/api/session').status_code==401
    code,r=pair(c,o)
    assert claim(c,r).json()['state']=='pending'
    assert c.post('/api/pair/request',json={'code':code,'name':'Replay'},headers={'origin':'http://testserver'}).status_code==400
    assert c.post('/owner/approve/'+r['request_id'],headers=o).status_code==200
    assert claim(c,r).json()['state']=='paired'
    assert claim(c,r).status_code==410
    assert c.get('/api/session').json()['name']=='Android'
    with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as ws:
        assert ws.receive_json()['status']=='connected'
        c.post('/owner/revoke/'+r['request_id'],headers=o)
        with pytest.raises(Exception): ws.receive_json()
    assert c.get('/api/session').status_code==401

def test_origin_owner_expiry(setup):
    c,o,p=setup
    assert c.post('/owner/code').status_code==403
    assert c.post('/owner/code',headers={**o,'origin':'http://evil.invalid'}).status_code==403
    code=c.post('/owner/code',headers=o).json()['code']
    with sqlite3.connect(p/'state.sqlite3') as db: db.execute('UPDATE codes SET expires=0')
    assert c.post('/api/pair/request',json={'code':code,'name':'Expired'},headers={'origin':'http://testserver'}).status_code==400
    assert c.post('/api/pair/request',json={'code':code,'name':'No Origin'}).status_code==403

def test_claim_expiry_csrf_and_restart(setup):
    c,o,p=setup
    _,r=pair(c,o)
    c.post('/owner/approve/'+r['request_id'],headers=o)
    claim(c,r)
    assert c.post('/api/logout',json={},headers={'origin':'http://testserver'}).status_code==403
    restarted=TestClient(create_app(p,origins=['http://testserver']))
    restarted.cookies.update(c.cookies)
    assert restarted.get('/api/session').status_code==200
    csrf=c.get('/api/session').json()['csrf']
    assert c.post('/api/logout',json={},headers={'origin':'http://testserver','x-csrf-token':csrf}).status_code==200
    assert restarted.get('/api/session').status_code==401

def test_protocol_and_rate_limit(setup):
    c,o,p=setup
    for _ in range(10):
        assert c.post('/api/pair/request',json={'code':'00000000','name':'Attempt'},headers={'origin':'http://testserver'}).status_code==400
    assert c.post('/api/pair/request',json={'code':'00000000','name':'Attempt'},headers={'origin':'http://testserver'}).status_code==429

def test_expired_pending_receipt(setup):
    c,o,p=setup
    _,r=pair(c,o)
    with sqlite3.connect(p/'state.sqlite3') as db: db.execute('UPDATE requests SET expires=0')
    assert claim(c,r).status_code==410
    assert c.post('/owner/approve/'+r['request_id'],headers=o).status_code==404

def test_websocket_and_static(setup):
    from starlette.websockets import WebSocketDisconnect
    c,o,p=setup
    assert c.get('/').status_code==200
    assert 'PC Assistant' in c.get('/').text
    assert c.get('/manifest.json').status_code==200
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}): pass
    _,r=pair(c,o); c.post('/owner/approve/'+r['request_id'],headers=o); claim(c,r)
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect('/api/events',headers={'origin':'https://evil.invalid'}): pass
    with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as ws:
        ws.receive_json()
        ws.send_json({'type':'desktop.click'})
        with pytest.raises(WebSocketDisconnect): ws.receive_json()
