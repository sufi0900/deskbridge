import pytest
from companion.input_control import Control,validate_action
from companion.app import create_app
from fastapi.testclient import TestClient

class FakeInput:
    available=True
    def __init__(self): self.actions=[]; self.releases=0
    def perform(self,a): self.actions.append(a)
    def release(self): self.releases+=1

def test_lease_sequence_and_expiry():
    now=[0]; b=FakeInput(); c=Control(b,lambda:now[0])
    c.acquire('a','Phone')
    with pytest.raises(ValueError): c.acquire('b','Other')
    with pytest.raises(ValueError): c.action('b',1,{'op':'move','dx':1,'dy':1})
    c.action('a',1,{'op':'drag','down':True})
    with pytest.raises(ValueError): c.action('a',1,{'op':'drag','down':True})
    now[0]=7; c.expire()
    assert c.owner is None and b.releases==1
    with pytest.raises(ValueError): c.action('a',2,{'op':'move','dx':1,'dy':1})

@pytest.mark.parametrize('a',[{'op':'move','dx':201,'dy':0},{'op':'move','dx':True,'dy':0},{'op':'key','key':'RunShell'},{'op':'text','text':'a'*501},{'op':'click','button':'left','count':True},{'op':'drag','down':1},{'op':'scroll','steps':1,'shell':'x'}])
def test_bounds(a):
    with pytest.raises(ValueError):validate_action(a)

def ready(client,owner):
    code=client.post('/owner/code',headers=owner).json()['code']
    r=client.post('/api/pair/request',json={'code':code,'name':'Phone'},headers={'origin':'http://testserver'}).json()
    client.post('/owner/approve/'+r['request_id'],headers=owner)
    client.post('/api/pair/claim',json={'receipt':r['receipt']},headers={'origin':'http://testserver'})
    return client.get('/api/session').json()['csrf']

def test_socket_input_stop_disconnect(tmp_path):
    b=FakeInput();app=create_app(tmp_path,['http://testserver'],b)
    o={'x-owner-key':(tmp_path/'owner.key').read_text()}
    with TestClient(app) as c:
        csrf=ready(c,o)
        with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as ws:
            ws.receive_json()
            ws.send_json({'type':'control.acquire','protocol_version':1,'csrf':csrf})
            assert ws.receive_json()['type']=='acquired'
            assert ws.receive_json()['control']['mine']
            ws.send_json({'type':'input','protocol_version':1,'csrf':csrf,'seq':1,'action':{'op':'drag','down':True}})
            assert ws.receive_json()['type']=='input_ack'
            ws.receive_json();assert b.actions==[{'op':'drag','down':True}]
            assert c.post('/owner/stop',headers=o).json()['stopped']
            ws.send_json({'type':'input','protocol_version':1,'csrf':csrf,'seq':2,'action':{'op':'move','dx':2,'dy':3}})
            assert ws.receive_json()['type']=='input_error';ws.receive_json()
            assert len(b.actions)==1
            ws.send_json({'type':'control.acquire','protocol_version':1,'csrf':csrf})
            ws.receive_json();ws.receive_json()
        assert app.state.control.owner is None

def test_socket_csrf_rejected(tmp_path):
    b=FakeInput(); app=create_app(tmp_path,['http://testserver'],b)
    with TestClient(app) as c:
        ready(c,{'x-owner-key':(tmp_path/'owner.key').read_text()})
        with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as ws:
            ws.receive_json();ws.send_json({'type':'control.acquire','protocol_version':1,'csrf':'wrong'})
            with pytest.raises(Exception):ws.receive_json()
        assert not b.actions and app.state.control.owner is None

def test_two_connections_and_watchdog(tmp_path):
    import time
    b=FakeInput(); app=create_app(tmp_path,['http://testserver'],b)
    with TestClient(app) as c:
        csrf=ready(c,{'x-owner-key':(tmp_path/'owner.key').read_text()})
        with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as a, c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as other:
            a.receive_json();other.receive_json()
            acquire={'type':'control.acquire','protocol_version':1,'csrf':csrf}
            a.send_json(acquire);a.receive_json();a.receive_json()
            other.send_json(acquire)
            assert other.receive_json()['type']=='input_error';other.receive_json()
            assert app.state.control.owner is not None
            app.state.control.deadline=0
            time.sleep(.35)
            assert app.state.control.owner is None and b.releases>=1
            other.send_json(acquire)
            # A status frame can have arrived from the timeout first.
            while other.receive_json()['type']!='acquired': pass
            other.receive_json()
            other.send_json({'type':'control.stop','protocol_version':1,'csrf':csrf})
            assert other.receive_json()['control']['owner'] is None


def test_paced_typing_edit_and_cancellation():
    import asyncio
    async def run():
        b=FakeInput(); c=Control(b);c.acquire('a','Phone')
        await c.action_async('a',1,{'op':'edit','backspaces':0,'text':'Sufian'})
        assert ''.join(a['text'] for a in b.actions)=='Sufian'
        await c.action_async('a',2,{'op':'edit','backspaces':2,'text':'AN'})
        assert b.actions[6:8]==[{'op':'key','key':'Backspace'}]*2
        task=asyncio.create_task(c.action_async('a',3,{'op':'edit','backspaces':0,'text':'Good'*20}))
        await asyncio.sleep(.025);c.stop()
        with pytest.raises(ValueError):await task
        assert len(b.actions)<90
    asyncio.run(run())

@pytest.mark.parametrize('a',[{'op':'edit','backspaces':-1,'text':''},{'op':'edit','backspaces':129,'text':''},{'op':'edit','backspaces':0,'text':'a'*129}])
def test_live_edit_bounds(a):
    with pytest.raises(ValueError):validate_action(a)

def test_windows_text_prefers_virtual_keys_and_unicode_fallback():
    from companion.input_control import WindowsInput
    class User:
        def GetForegroundWindow(self):return 1
        def GetWindowThreadProcessId(self,*a):return 1
        def GetKeyboardLayout(self,*a):return 1
        def VkKeyScanExW(self,c,layout):return ord(c.upper())|(256 if c.isupper() else 0)
    b=WindowsInput.__new__(WindowsInput);b.user=User();sent=[]
    b.key=lambda vk,up=False,scan=0:(vk,up,scan)
    b.send=lambda items:sent.extend(items)
    b.perform({'op':'text','text':'Su\nΩ'})
    assert sent[:4]==[(16,False,0),(83,False,0),(83,True,0),(16,True,0)]
    assert (85,False,0) in sent
    assert (13,False,0) in sent
    assert (0,False,ord('Ω')) in sent
