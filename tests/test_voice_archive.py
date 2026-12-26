import array
import sys
import types
import wave
from companion.pc_tools import Files
from companion.voice_archive import VoiceArchive

def fixture_archive(tmp_path,monkeypatch):
 callbacks=[];streams=[]
 class Stream:
  def __init__(self,**opts):callbacks.append(opts['callback']);streams.append(self);self.closed=False
  def start(self):pass
  def stop(self):pass
  def close(self):self.closed=True
 monkeypatch.setitem(sys.modules,'sounddevice',types.SimpleNamespace(WasapiSettings=lambda **opts:None,check_input_settings=lambda **opts:None,RawInputStream=Stream))
 archive=VoiceArchive(Files(tmp_path));monkeypatch.setattr(archive,'devices',lambda:[{'id':7,'name':'Mic','rate':48000,'channels':2}])
 return archive,callbacks,streams

def feed(archive,callback,count=100):
 data=array.array('h',[10000]*960).tobytes()
 for n in range(count):
  callback(data,960,None,None)
  if n%16==15:archive.ready.join()
 archive.ready.join()

def test_voice_copy_pause_save_and_retention(tmp_path,monkeypatch):
 import json
 from companion.voice_codec import duration
 archive,callbacks,streams=fixture_archive(tmp_path,monkeypatch)
 archive.start(7,'Mic');feed(archive,callbacks[-1])
 assert archive.state()['level']>0
 archive.pause(True);assert streams[-1].closed and archive.stream is None
 assert archive.state()['seconds']==2
 preview=archive.preview();assert preview.read_bytes().startswith(b'OggS')
 assert abs(duration(preview)-2)<.1
 archive.pause(False);feed(archive,callbacks[-1]);state=archive.stop()
 assert not state['recording'] and len(state['history'])==1
 note=archive.files.path('workspace',state['history'][0]['path'])
 assert abs(duration(note)-4)<.1 and note.stat().st_size<4*48000*2
 # Existing notes beyond the old twelve-note limit are not silently removed.
 for i in range(14):
  path=note.parent/f'note-old-{i}.wav';path.write_bytes(b'legacy')
  path.with_suffix('.json').write_text(json.dumps({'name':path.name,'seconds':1,'at':i,'device':'Legacy'}))
 archive._history_cache.clear()
 assert archive.history()['total']==15
 assert len(list(archive.root.rglob('*.wav')))==14



def test_discard_copy_and_preview_guard(tmp_path,monkeypatch):
 import pytest
 archive,callbacks,_=fixture_archive(tmp_path,monkeypatch)
 archive.start(7,'Mic');feed(archive,callbacks[-1])
 with pytest.raises(ValueError,match='Pause'):archive.preview()
 archive.pause(True)
 assert archive.preview().read_bytes().startswith(b'OggS')
 assert archive.state()['recording']
 assert archive.stop(False)['history']==[]
 assert not list(archive.root.rglob('*.ogg'))





def test_context_drafts_handoff_and_owner_guards(tmp_path,monkeypatch):
 import pytest
 archive,callbacks,streams=fixture_archive(tmp_path,monkeypatch)
 a=archive.start(7,'Mic','phone','context-a')['recording_id'];feed(archive,callbacks[-1])
 archive.tick(lambda owner:True,'context-b')
 assert archive.state('phone',a)['paused'] and streams[0].closed
 b=archive.start(7,'Mic','phone','context-b')['recording_id'];feed(archive,callbacks[-1],50)
 assert archive.state('phone',a)['seconds']==2
 with pytest.raises(ValueError):archive.pause(True,a,'intruder')
 with pytest.raises(ValueError):archive.start(7,'Mic','intruder')
 saved=archive.stop(True,a,'phone')
 assert saved['active_recording_id']==b and archive.capture==b
 archive.pause(True,b,'phone');assert archive.state('phone',b)['seconds']==1
 archive.close()

def test_restart_recovers_committed_draft_without_autocapture(tmp_path,monkeypatch):
 import json
 archive,callbacks,_=fixture_archive(tmp_path,monkeypatch)
 a=archive.start(7,'Mic','phone','context-a')['recording_id'];feed(archive,callbacks[-1]);archive.pause(True,a,'phone')
 item=archive.sessions[a];item['phase']='capturing';archive._persist(item)
 recovered=VoiceArchive(Files(tmp_path))
 state=recovered.state('phone',a)
 assert state['phase']=='interrupted' and state['seconds']==2 and recovered.stream is None
 recovered.rebind(a,'phone','context-new')
 recovered.stop(True,a,'phone');assert recovered.history('phone')['total']==1
 assert recovered.history('other')['total']==0

def test_device_error_keeps_diagnostic_and_owned_draft(tmp_path,monkeypatch):
 import pytest
 archive,_,_=fixture_archive(tmp_path,monkeypatch)
 class HostFailure(Exception):pass
 sys.modules['sounddevice'].RawInputStream=lambda **kwargs:(_ for _ in ()).throw(HostFailure('synthetic host error',-9999,('WASAPI',42,'synthetic detail')))
 with pytest.raises(HostFailure):archive.start(7,'Mic','phone')
 state=archive.state('phone');diag=state['diagnostic']
 assert state['phase']=='failed' and diag['portaudio_code']==-9999
 assert diag['host_error']==['WASAPI','42','synthetic detail']
 assert archive.stream is None and archive.capture is None
 archive.stop(False,state['recording_id'],'phone')

def test_six_minute_copy_is_compact_and_not_size_limited(tmp_path,monkeypatch):
 archive,callbacks,_=fixture_archive(tmp_path,monkeypatch)
 archive.start(7,'Mic');feed(archive,callbacks[-1],18000);state=archive.stop()
 note=archive.files.path('workspace',state['history'][0]['path'])
 assert state['history'][0]['seconds']==360
 assert note.stat().st_size<2*1024*1024
 assert archive.worker is None and archive.stream is None

def test_revoked_permission_pauses_and_preserves(tmp_path,monkeypatch):
 archive,callbacks,_=fixture_archive(tmp_path,monkeypatch)
 rid=archive.start(7,'Mic','phone')['recording_id'];feed(archive,callbacks[-1])
 archive.tick(lambda owner:False,None)
 assert archive.state('phone',rid)['paused'] and archive.state('phone',rid)['seconds']==2
 archive.close()

def test_partial_segment_recovery_and_corrupt_preservation(tmp_path,monkeypatch):
 archive,callbacks,_=fixture_archive(tmp_path,monkeypatch)
 rid=archive.start(7,'Mic','phone')['recording_id'];feed(archive,callbacks[-1]);archive.pause(True,rid,'phone')
 item=archive.sessions[rid];folder=archive._folder(item)
 source=folder/item['segments'][0]['name'];source.write_bytes(source.read_bytes()[:-20]);source.rename(source.with_suffix('.part'))
 item['segments']=[];item['seconds']=0;item['recovery_pending']=True;archive._persist(item)
 recovered=archive.recover(rid,'phone')
 assert not recovered['drafts'][0]['recovery_pending'] and 1.5<recovered['seconds']<=2.1
 corrupt=folder/'seg-000002.part';corrupt.write_bytes(b'not audio')
 state=archive.recover(rid,'phone')
 assert state['drafts'][0]['recovery_pending'] and corrupt.read_bytes()==b'not audio'
 archive.stop(False,rid,'phone')

def test_capture_overflow_preserves_committed_audio(tmp_path,monkeypatch):
 archive,callbacks,_=fixture_archive(tmp_path,monkeypatch)
 rid=archive.start(7,'Mic','phone')['recording_id'];feed(archive,callbacks[-1],450)
 callbacks[-1](bytes(65537),1,None,None)
 archive.tick(lambda owner:True,None)
 state=archive.state('phone',rid)
 assert state['phase']=='failed' and state['seconds']>=8
 assert state['diagnostic']['stage']=='capture_buffer'
 assert archive.stream is None
 archive.stop(True,rid,'phone')


