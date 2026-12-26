"""Owned browser-stream copy transport. Bounded, ordered fragments; durable disk spool."""
import base64
import hashlib
import math
import os
import secrets
import shutil
import threading
import time
from datetime import datetime
from .voice_codec import executable, run, duration

class BrowserVoiceMixin:
    def browser_start(self, owner, context_id, binding):
        executable()
        with self.operations:
            if self.capture:
                previous=self.sessions[self.capture]
                if previous['owner']!=owner:raise ValueError('Another device owns the capture input')
                self._pause(previous,reason='Target changed. Previous draft preserved.')
                raise ValueError('Previous copy is pausing. Wait for its acknowledgement before starting another.')
            if any(i['owner']==owner and i.get('context_id')==context_id for i in self.sessions.values()):
                raise ValueError('This input already has a draft. Resume or save it first.')
            if sum(i['owner']==owner for i in self.sessions.values())>=64:raise ValueError('Save an existing draft first')
            sid='note-'+str(int(time.time()*1000))+'-'+secrets.token_hex(4)
            folder=self.root/datetime.now().strftime('%Y-%m-%d')/('draft-'+sid);folder.mkdir(parents=True)
            item={'schema':2,'id':sid,'owner':owner,'context_id':context_id,'at':time.time(),
                  'folder':folder.relative_to(self.root).as_posix(),'phase':'starting','seconds':0.,'segments':[],
                  'device':'Website browser stream','device_id':-1,'source':'browser','binding':binding,
                  'revision':1,'error':'','diagnostic':None,'generation':0,'copy_level':0.}
            self.sessions[sid]=item;self.selected[owner]=sid
            self._browser_queue(item,'start');return self.state(owner,sid)

    def _browser_queue(self,item,op):
        if op in ('start','resume'):
            item['generation']+=1;item['next_seq']=0;item['bytes']=0
            item['phase']='starting';self.capture=item['id']
        elif op=='pause':item['phase']='pausing'
        else:item['phase']='finalizing';item['save_requested']=True
        item['command']={'id':secrets.token_hex(16),'op':op,'recording_id':item['id'],'generation':item['generation'],'base_seconds':sum(s['seconds'] for s in item['segments'])}
        item['command_at']=time.monotonic();item['_last_audio']=time.monotonic();item['revision']+=1;self._persist(item)

    def browser_pause(self,item,paused):
        with self.operations:
            if paused:
                if item['phase'] in ('capturing','starting'):self._browser_queue(item,'pause')
            elif item['phase']!='capturing':
                if item['phase'] not in ('paused','interrupted','failed'):raise ValueError('Copy is still closing. Wait before resuming.')
                if item.get('recovery_pending'):raise ValueError('Interrupted browser audio requires recovery before resume')
                if self.capture and self.capture!=item['id']:raise ValueError('Pause the other copy before resuming')
                self._browser_queue(item,'resume')
            return self.state(item['owner'],item['id'])

    def browser_stop(self,item,save):
        with self.operations:
            if not save:
                if item['phase'] not in ('paused','failed','interrupted'):raise ValueError('Pause and finish processing before deleting this draft')
                return None
            if item['phase'] in ('capturing','starting'):self._browser_queue(item,'stop')
            elif item['phase'] in ('pausing','finalizing'):
                item['save_requested']=True;self._persist(item)
            else:return None
            return self.state(item['owner'],item['id'])

    def browser_message(self,data,authorized=lambda owner:True):
        binding=data.get('binding')
        if not isinstance(binding,dict) or set(binding)!={'session','context'}:raise ValueError('Invalid audio binding')
        with self.operations:
            if data.get('event')=='poll':
                candidates=[i for i in self.sessions.values() if i.get('source')=='browser' and i.get('binding')==binding]
                return {'commands':[i['command'] for i in candidates if i.get('command')]}
            item=self.sessions.get(data.get('recording_id'))
            if not item or item.get('source')!='browser' or item.get('binding')!=binding:raise ValueError('Audio recording target changed')
            if type(data.get('generation')) is not int or data['generation']!=item['generation']:raise ValueError('Audio generation changed')
            item['_last_audio']=time.monotonic()
            event=data.get('event');folder=self._folder(item);raw=folder/f"browser-{item['generation']:06d}.webm"
            if event=='begin':
                if not authorized(item['owner']):raise ValueError('Recording owner permission was withdrawn')
                if item['phase']=='starting':item['phase']='capturing';item['command']=None;item['revision']+=1;self._persist(item)
                return {'accepted':True}
            if event=='chunk':
                if item['phase'] not in ('capturing','pausing','finalizing'):raise ValueError('Audio copy is not accepting fragments')
                seq=data.get('seq');payload=data.get('data')
                if type(seq) is not int or not isinstance(payload,str) or len(payload)>1800:raise ValueError('Invalid audio fragment')
                chunk=base64.b64decode(payload,validate=True)
                if not chunk or len(chunk)>1200:raise ValueError('Invalid audio fragment size')
                digest=hashlib.sha256(chunk).hexdigest()
                if seq==item['next_seq']-1 and digest==item.get('last_digest'):return {'accepted':True,'next_seq':item['next_seq']}
                if seq!=item['next_seq']:raise ValueError('Audio fragment sequence gap')
                if shutil.disk_usage(self.root).free<128*1024*1024:raise ValueError('Low disk space. Existing audio preserved')
                with raw.open('ab') as out:out.write(chunk);out.flush();os.fsync(out.fileno())
                item['next_seq']+=1;item['bytes']+=len(chunk);item['last_digest']=digest
                value=data.get('seconds',item['seconds']);level=data.get('level',0.)
                if isinstance(value,(int,float)) and math.isfinite(value):item['seconds']=max(item['seconds'],min(value,24*60*60.))
                if isinstance(level,(int,float)) and math.isfinite(level):item['copy_level']=max(0.,min(1.,level))
                item['_last_audio']=time.monotonic();return {'accepted':True,'next_seq':item['next_seq']}
            if event=='error':
                item['command']=None;item['phase']='failed';item['error']=str(data.get('message','Browser capture failed'))[:240]
                item['recovery_pending']=raw.exists();item['copy_level']=0.
                if self.capture==item['id']:self.capture=None
                self._persist(item);return {'accepted':True}
            if event=='end':
                if item.get('_converting') or item['phase']=='paused':return {'accepted':True}
                item['command']=None;item['_converting']=True;item['phase']='finalizing' if item.get('save_requested') else 'pausing'
                if self.capture==item['id']:self.capture=None
                self._persist(item)
                threading.Thread(target=self._browser_commit,args=(item,raw),daemon=True,name='browser-audio-export').start()
                return {'accepted':True}
            raise ValueError('Unsupported audio event')

    def _browser_commit(self,item,raw):
        try:
            with self.operations:number=len(item['segments'])+1
            segment=self._folder(item)/f'seg-{number:06d}.ogg'
            temp=segment.with_suffix('.browser.tmp')
            if not raw.exists() or raw.stat().st_size<64:raise ValueError('The website provided no audio. Restart its microphone and retry the copy.')
            run(['-i',str(raw),'-ac','1','-ar','48000','-c:a','libopus','-b:a','24000','-application','voip','-f','ogg','-y',str(temp)],timeout=120)
            seconds=duration(temp)
            if seconds<=0:raise ValueError('Browser audio has no playable samples')
            os.replace(temp,segment)
            with self.operations:
                item['segments'].append({'name':segment.name,'seconds':seconds})
                item['seconds']=sum(s['seconds'] for s in item['segments']);item['phase']='paused';item['copy_level']=0.
                item['revision']+=1;item['recovery_pending']=any(p!=raw for p in self._folder(item).glob('browser-*.webm'));item.pop('_converting',None);self._persist(item)
                raw.unlink(missing_ok=True)
                if item.get('save_requested'):self.stop(True,item['id'],item['owner'])
        except Exception as exc:
            with self.operations:
                item['phase']='failed';item['error']=str(exc)[:240];item['recovery_pending']=raw.exists();item.pop('_converting',None);self._persist(item)

    def browser_tick(self,authorized,current_context):
        for item in list(self.sessions.values()):
            if item.get('source')!='browser':continue
            if item['phase'] in ('starting','capturing') and (not authorized(item['owner']) or item['context_id']!=current_context):
                self._browser_queue(item,'pause');item['error']='Target changed. Copy and delivered audio are pausing; draft preserved.'
            if item['phase']=='capturing' and time.monotonic()-item.get('_last_audio',0)>20:
                self._browser_queue(item,'pause');item['error']='Browser audio stopped arriving. Copy is pausing; received audio remains preserved.'
            if item.get('command') and time.monotonic()-item.get('command_at',0)>15:
                item['command']=None;item['phase']='interrupted';item['error']='Browser copy did not acknowledge. Reopen the original tab before resuming.'
                item['recovery_pending']=any(self._folder(item).glob('browser-*.webm'))
                if self.capture==item['id']:self.capture=None
                self._persist(item)

    def browser_recover(self,item):
        with self.operations:
            if item.get('_converting'):raise ValueError('Audio recovery is already running')
            raw=next(iter(sorted(self._folder(item).glob('browser-*.webm'))),None)
            if raw is None:
                item['recovery_pending']=False;item['phase']='paused';self._persist(item)
                return self.state(item['owner'],item['id'])
            item['command']=None;item['_converting']=True;item['phase']='pausing';item.pop('save_requested',None)
            threading.Thread(target=self._browser_commit,args=(item,raw),daemon=True,name='browser-audio-recovery').start()
            return self.state(item['owner'],item['id'])
