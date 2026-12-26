import time
import pytest
from companion.context_bridge import ContextBridge
C=[{'id':'mic-1','label':'Dictate','kind':'microphone'}]

@pytest.fixture
def b():
    bridge=ContextBridge(lambda did:did=='phone')
    bridge.activate('browser',1,1,'enabled')
    return bridge

def sync(b,key='tab:doc',controls=C,ack=None,focus='1',epoch=1,tab=1,status='ready'):
    return b.sync(key,'https://example.com/private',controls,ack,focus,session='browser',epoch=epoch,tab=tab,status=status)

def press(b,control='mic-1',focus='1',epoch=1):
    return b.press(b.state()[0]['id'],control,'phone',focus=focus,epoch=epoch)

def test_exact_action_once_ack(b):
    sync(b);assert b.state()[0]['origin']=='https://example.com'
    press(b)
    action=sync(b)['action'];assert action['control']=='mic-1'
    assert sync(b)['action'] is None
    sync(b,controls=[],ack={'id':action['id'],'clicked':True,'message':'Clicked Dictate'})
    assert b.state()[0]['result']['outcome']=='attempted'
    assert not b.state()[0]['pending']

def test_changed_stale_revoked_controls(b):
    sync(b)
    with pytest.raises(ValueError):press(b,control='other')
    press(b);b.authorized=lambda did:False
    assert sync(b)['action'] is None
    b.authorized=lambda did:True;press(b)
    assert sync(b,controls=[])['action'] is None
    cid=b.state()[0]['id'];b.items['browser:tab:doc']['at']=time.monotonic()-9
    with pytest.raises(ValueError):b.press(cid,'mic-1','phone',focus='1',epoch=1)

def test_schema_rejects_arbitrary_operations(b):
    with pytest.raises(ValueError):b.sync('doc','file:///etc',C,session='browser',epoch=1,tab=1)
    with pytest.raises(ValueError):sync(b,controls=[{'id':'x','label':'execute','kind':'shell'}])
    with pytest.raises(ValueError):b.activate('browser',True,1,'enabled')

def test_switch_clears_old_target_and_rejects_late_snapshots(b):
    sync(b);old=b.state()[0]['id'];press(b)
    b.activate('browser',2,2,'enabled')
    assert b.snapshot()['website_context_state']['active_context'] is None
    assert sync(b)['accepted'] is False
    with pytest.raises(ValueError):b.press(old,'mic-1','phone',focus='1',epoch=1)
    sync(b,key='other:doc',epoch=2,tab=2)
    snapshot=b.snapshot()
    assert [i['id'] for i in snapshot['website_contexts'] if i['active']] != [old]
    assert sum(i['active'] for i in snapshot['website_contexts'])==1
    assert b.state()[0]['result']['outcome']=='cancelled'

def test_return_requires_fresh_input_selection(b):
    sync(b)
    b.activate('browser',2,None,'unfocused')
    b.activate('browser',3,1,'enabled')
    sync(b,epoch=3,focus='0')
    assert b.snapshot()['website_context_state']['status']=='awaiting_input'
    with pytest.raises(ValueError):press(b,epoch=3)
    sync(b,epoch=3,focus='2')
    press(b,epoch=3,focus='2')

def test_discovery_and_input_generation_guards(b):
    sync(b,controls=[],status='discovering')
    assert b.snapshot()['website_context_state']['status']=='discovering'
    sync(b)
    with pytest.raises(ValueError):press(b,focus='old')
    press(b)
    sync(b,focus='2',ack={'id':b.items['browser:tab:doc']['queue']['id'],'clicked':True})
    assert b.state()[0]['result']['outcome']=='cancelled'

def test_dispatched_switch_is_unknown_not_safe_to_replay(b):
    sync(b);press(b);assert sync(b)['action']
    b.activate('browser',2,None,'disabled')
    assert b.state()[0]['result']['outcome']=='unknown'

def test_unrelated_control_change_does_not_cancel_exact_command(b):
    sync(b);press(b)
    result=sync(b,controls=C+[{'id':'send','label':'Send','kind':'send'}])
    assert result['action']['control']=='mic-1'

def test_document_change_invalidates_previous_document(b):
    sync(b);press(b)
    sync(b,key='tab:newdoc',focus='0')
    assert b.snapshot()['website_context_state']['active_context'] is None
    assert b.state()[0]['result']['outcome']=='cancelled'

def test_bridge_timeout_and_returning_profile(b):
    sync(b);b.active['at']=time.monotonic()-9
    assert b.snapshot()['website_context_state']['status']=='disconnected'
    assert sync(b)['accepted'] is False
    b.activate('replacement',1,1,'enabled')
    assert b.activate('browser',100,1,'enabled')['accepted'] is True

def test_subscriber_and_revision(b):
    seen=[];remove=b.subscribe(lambda:seen.append(b.revision))
    sync(b);assert seen
    count=len(seen);sync(b);assert len(seen)==count
    press(b);assert len(seen)>count
    remove();count=len(seen);b.activate('browser',2,None,'disabled');assert len(seen)==count

def test_attachment_source_and_web_authorization(tmp_path):
    from fastapi.testclient import TestClient
    from companion.app import create_app
    from test_pc_tools import setup_paired
    (tmp_path/'extension.key').write_text('bridge-key')
    app=create_app(tmp_path,['http://testserver'])
    with TestClient(app,client=('127.0.0.1',44444)) as c:
        owner,h,_=setup_paired(c,tmp_path)
        native={'X-Extension-Key':'bridge-key'}
        activation={'op':'activate','protocol':2,'session':'browser','epoch':1,'tab':1,'status':'enabled'}
        assert c.post('/extension/message',headers=native,json=activation).status_code==200
        controls=[{'id':'attach','label':'Upload files','kind':'attachment'}]
        payload={'op':'context','protocol':2,'session':'browser','epoch':1,'tab':1,'focus':'1','context':'tab:doc','url':'https://example.com','controls':controls}
        assert c.post('/extension/message',headers=native,json=payload).status_code==200
        assert c.get('/api/tools/state').json()['website_contexts']==[]
        c.post('/owner/tools-on/My%20Android%20phone',headers=owner)
        cid=c.get('/api/tools/state').json()['website_contexts'][0]['id']
        action={'context':cid,'control':'attach','source':'phone','epoch':1,'focus':'1'}
        assert c.post('/api/extension/press',headers={'origin':'http://testserver'},json=action).status_code==403
        assert c.post('/api/extension/press',headers=h,json={**action,'source':'shell'}).status_code==400
        assert c.post('/api/extension/press',headers=h,json=action).json()['queued']
        dispatched=c.post('/extension/message',headers=native,json=payload).json()['action']
        assert dispatched['source']=='phone'
        assert c.post('/extension/message',headers=native,json=payload).json()['action'] is None
        assert c.post('/extension/message',headers=native,json={**activation,'epoch':2,'tab':None,'status':'disabled'}).status_code==200
        assert c.post('/api/extension/press',headers=h,json=action).status_code==400
        assert c.post('/extension/message',headers=native,json={**payload,'protocol':1}).status_code==400

def test_context_changes_push_without_phone_polling(tmp_path):
    from fastapi.testclient import TestClient
    from companion.app import create_app
    from test_pc_tools import setup_paired
    (tmp_path/'extension.key').write_text('bridge-key')
    with TestClient(create_app(tmp_path,['http://testserver']),client=('127.0.0.1',1234)) as c:
        owner,_,_=setup_paired(c,tmp_path)
        c.post('/owner/tools-on/My%20Android%20phone',headers=owner)
        with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as ws:
            first=ws.receive_json()
            assert first['website_context_state']['status']=='disconnected'
            started=time.monotonic()
            response=c.post('/extension/message',headers={'X-Extension-Key':'bridge-key'},json={
                'op':'activate','protocol':2,'session':'browser','epoch':1,'tab':1,'status':'enabled'})
            assert response.status_code==200
            for _ in range(3):
                frame=ws.receive_json()
                if frame.get('website_context_state',{}).get('status')=='awaiting_input':break
            else:pytest.fail('Context update was not pushed')
            assert time.monotonic()-started<0.9


def test_timeout_requires_new_activation(b):
    sync(b);b.active['at']=time.monotonic()-9
    assert not b.activate('browser',1,1,'enabled')['accepted']
    assert b.activate('browser',2,1,'enabled')['accepted']
    assert not b.state()[0]['active']

def test_context_identity_survives_snapshot_expiry_but_not_route_change(b):
    sync(b);original=b.state()[0]['id']
    b.items['browser:tab:doc']['at']=time.monotonic()-9
    sync(b);assert b.state()[0]['id']==original
    b.activate('browser',2,1,'enabled')
    b.sync('tab:doc','https://example.com/another-chat',C,focus='2',session='browser',epoch=2,tab=1)
    assert b.state()[0]['id']!=original

def test_browser_tracking_does_not_revoke_general_desktop_control(tmp_path):
    from fastapi.testclient import TestClient
    from companion.app import create_app
    from test_control import FakeInput, ready
    (tmp_path/'extension.key').write_text('bridge-key')
    with TestClient(create_app(tmp_path,['http://testserver'],FakeInput()),client=('127.0.0.1',1234)) as c:
        csrf=ready(c,{'x-owner-key':(tmp_path/'owner.key').read_text()})
        with c.websocket_connect('/api/events',headers={'origin':'http://testserver'}) as ws:
            ws.receive_json()
            ws.send_json({'type':'control.acquire','protocol_version':1,'csrf':csrf})
            assert ws.receive_json()['type']=='acquired'
            assert ws.receive_json()['control']['mine']
            c.post('/extension/message',headers={'X-Extension-Key':'bridge-key'},json={
                'op':'activate','protocol':2,'session':'browser','epoch':1,'tab':None,'status':'unfocused'})
            assert ws.receive_json()['control']['mine']

def test_observations_are_bounded_and_exclude_private_content(b):
    observation={'adapter':'chatgpt','voice':'recording','mode':'dictation','menu_open':False,'menu_label':''}
    b.sync('tab:doc','https://example.com/private',C,focus='1',session='browser',epoch=1,tab=1,observation=observation)
    assert b.state()[0]['observation']==observation
    with pytest.raises(ValueError):
        b.sync('tab:doc','https://example.com/private',C,focus='1',session='browser',epoch=1,tab=1,observation={**observation,'transcript':'private words'})
    with pytest.raises(ValueError):
        b.sync('tab:doc','https://example.com/private',C,focus='1',session='browser',epoch=1,tab=1,observation={**observation,'menu_label':'x'*121})

def test_observed_ack_survives_dispatched_control_transition(b):
    sync(b);press(b);action=sync(b)['action']
    sync(b,controls=[])
    assert b.state()[0]['pending']
    sync(b,controls=[],ack={'id':action['id'],'clicked':True,'outcome':'observed','message':'Recording panel appeared'})
    assert b.state()[0]['result']['outcome']=='observed'
    assert not b.state()[0]['pending']

def test_combined_finish_has_bounded_progress_window(b):
    controls=[{'id':'finish','label':'Finish dictation and send prompt','kind':'finish_send'}]
    sync(b,controls=controls);press(b,control='finish');action=sync(b,controls=controls)['action']
    b.items['browser:tab:doc']['queue']['at']=time.monotonic()-9
    sync(b,controls=[],ack=None)
    assert b.state()[0]['pending']
    b.items['browser:tab:doc']['queue']['at']=time.monotonic()-21
    sync(b,controls=[],ack={'id':action['id'],'clicked':True,'outcome':'observed'})
    assert b.state()[0]['result']['outcome']=='unknown'


def test_menu_actions_reject_stale_input_and_source_injection(b):
    controls=[{'id':'menu-enter','label':'Enter','kind':'menu_enter'}]
    sync(b,controls=controls)
    with pytest.raises(ValueError):b.press(b.state()[0]['id'],'menu-enter','phone',focus='old',epoch=1)
    with pytest.raises(ValueError):b.press(b.state()[0]['id'],'menu-enter','phone','phone',focus='1',epoch=1)
    press(b,control='menu-enter');action=sync(b,controls=controls)['action']
    sync(b,controls=controls,ack={'id':action['id'],'clicked':False,'outcome':'observed','message':'Focused item changed'})
    assert b.state()[0]['result']['outcome']=='observed'


def test_multiple_profiles_focus_handoff_and_background_heartbeat():
    b=ContextBridge(lambda _:True)
    b.activate('profile-a',1,1,'enabled')
    a=b.sync('same-tab:doc','https://chatgpt.com/a',C,focus='1',session='profile-a',epoch=1,tab=1)
    first=b.state()[0]['id']
    assert b.activate('profile-b',1,None,'unfocused')['selected'] is False
    assert b.snapshot()['website_context_state']['active_context']==first
    b.activate('profile-a',2,None,'unfocused')
    b.activate('profile-b',2,1,'enabled')
    b.sync('same-tab:doc','https://chatgpt.com/b',C,focus='1',session='profile-b',epoch=2,tab=1)
    second=next(c['id'] for c in b.state() if c['active'])
    assert first!=second
    b.activate('profile-a',2,None,'unfocused')
    assert b.snapshot()['website_context_state']['active_context']==second
    assert b.activate('profile-a',1,1,'enabled')['accepted'] is False
    b.activate('profile-b',3,None,'unfocused')
    assert b.activate('profile-a',3,1,'enabled')['accepted'] is True
    b.sync('same-tab:doc','https://chatgpt.com/a',C,focus='0',session='profile-a',epoch=3,tab=1)
    assert b.snapshot()['website_context_state']['active_context'] is None
    b.sync('same-tab:doc','https://chatgpt.com/a',C,focus='2',session='profile-a',epoch=3,tab=1)
    assert b.snapshot()['website_context_state']['active_context']==first
    with pytest.raises(ValueError):b.press(second,'mic-1','phone',focus='1',epoch=2)
