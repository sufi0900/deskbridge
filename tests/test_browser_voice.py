import base64
import time
import pytest
from companion.pc_tools import Files
from companion.voice_archive import VoiceArchive

BIND={'session':'profile-a','context':'7:document-a'}

def archive(tmp_path):return VoiceArchive(Files(tmp_path))
def message(a,rid,event,**kw):
 return a.browser_message({'event':event,'recording_id':rid,'generation':a.sessions[rid]['generation'],'binding':BIND,**kw})

def test_browser_copy_start_requires_ack_and_scopes_profiles(tmp_path):
 a=archive(tmp_path);s=a.browser_start('phone','target',BIND);rid=s['recording_id']
 assert s['phase']=='starting' and not s['capturing']
 assert a.browser_message({'event':'poll','binding':{'session':'profile-b','context':BIND['context']}})=={'commands':[]}
 command=a.browser_message({'event':'poll','binding':BIND})['commands'][0]
 assert command['recording_id']==rid and command['op']=='start'
 message(a,rid,'begin');assert a.state('phone')['capturing']
 assert not a.browser_message({'event':'poll','binding':BIND})['commands']
 with pytest.raises(ValueError,match='target changed'):
  a.browser_message({'event':'chunk','binding':{'session':'profile-b','context':BIND['context']},'recording_id':rid,'generation':1,'seq':0,'data':'AA=='})


def test_browser_chunks_order_dedupe_and_size_bound(tmp_path):
 a=archive(tmp_path);rid=a.browser_start('phone','target',BIND)['recording_id'];message(a,rid,'begin')
 chunk=base64.b64encode(b'abc').decode();assert message(a,rid,'chunk',seq=0,data=chunk,seconds=2,level=.5)['next_seq']==1
 assert message(a,rid,'chunk',seq=0,data=chunk)['next_seq']==1
 with pytest.raises(ValueError,match='sequence gap'):message(a,rid,'chunk',seq=0,data='ZGVm')
 with pytest.raises(ValueError,match='sequence gap'):message(a,rid,'chunk',seq=2,data=chunk)
 with pytest.raises(ValueError,match='fragment'):message(a,rid,'chunk',seq=1,data='A'*1804)
 assert (a._folder(a.sessions[rid])/'browser-000001.webm').read_bytes()==b'abc'
 assert a.state('phone')['active_level']==.5


def test_browser_pause_handoff_cancel_keeps_audio_and_timeout(tmp_path):
 a=archive(tmp_path);rid=a.browser_start('phone','target',BIND)['recording_id'];message(a,rid,'begin')
 a.tick(lambda owner:True,'other-target');assert a.sessions[rid]['command']['op']=='pause'
 assert a.state('phone')['phase']=='pausing'
 with pytest.raises(ValueError,match='closing'):a.pause(False,rid,'phone')
 a.sessions[rid]['command_at']=time.monotonic()-20
 a.tick(lambda owner:True,'other-target');assert a.state('phone')['phase']=='interrupted'
 assert not a.state('phone')['recording'];assert rid in a.sessions


def test_browser_error_not_active_restart_does_not_replay(tmp_path):
 a=archive(tmp_path);rid=a.browser_start('phone','target',BIND)['recording_id']
 message(a,rid,'error',message='No stream found')
 assert not a.state('phone')['recording'];assert not a.state('phone')['capturing']
 b=archive(tmp_path);assert b.sessions[rid]['phase']=='interrupted'
 assert not b.browser_message({'event':'poll','binding':BIND})['commands']
 assert b.stop(False,rid,'phone')['recording_id'] is None


def test_browser_stale_generation_and_wrong_owner_rejected(tmp_path):
 a=archive(tmp_path);rid=a.browser_start('phone','target',BIND)['recording_id']
 with pytest.raises(ValueError,match='generation'):
  a.browser_message({'event':'begin','binding':BIND,'recording_id':rid,'generation':0})
 with pytest.raises(ValueError):a.pause(True,rid,'other-phone')
 with pytest.raises(ValueError):a.start(7,'Mic','other-phone')
 assert rid in a.sessions


def test_voice_copy_routes_retired_and_existing_files_preserved(tmp_path):
 from fastapi.testclient import TestClient
 from companion.app import create_app
 from test_pc_tools import setup_paired
 folder=tmp_path/'Workspace'/'Voice-notes';folder.mkdir(parents=True)
 existing=folder/'keep.ogg';existing.write_bytes(b'previous audio')
 with TestClient(create_app(tmp_path,['http://testserver']),client=('127.0.0.1',44444)) as c:
  owner,h,_=setup_paired(c,tmp_path)
  assert c.post('/api/voice/control',headers=h,json={'op':'start','device':-1,'name':'Browser'}).status_code==403
  c.post('/owner/tools-on/My%20Android%20phone',headers=owner)
  for op in ('start','resume','pause','stop','recover','discard'):
   assert c.post('/api/voice/control',headers=h,json={'op':op}).status_code==410
  for route in ('state','history','devices','preview'):
   assert c.get('/api/voice/'+route).status_code==410
  assert existing.read_bytes()==b'previous audio'
