"""Owned audio drafts with bounded capture, compact segments and crash recovery."""
import array
from datetime import datetime
import json
import math
import os
from pathlib import Path
import queue
import secrets
import shutil
import threading
import time
from .browser_voice import BrowserVoiceMixin
from .voice_codec import OpusSegment, assemble, recover_part, executable, duration

DRAFT_PHASES={'starting','capturing','pausing','finalizing','paused','interrupted','failed'}
SEGMENT_SECONDS=8
BUFFER_COUNT=64
BUFFER_BYTES=65536
MIN_FREE_BYTES=128*1024*1024

class VoiceArchive(BrowserVoiceMixin):
    def __init__(self,files):
        self.files=files
        self.root=files.path('workspace','Voice-notes')
        self.root.mkdir(exist_ok=True)
        self.lock=threading.RLock()
        self.operations=threading.RLock()
        self.sessions={}
        self.selected={}
        self.stream=None
        self.capture=None
        self.accepting=False
        self.worker=None
        self.encoder=None
        self.fault=None
        self.level=0.
        self._history_cache={}
        self._recover()

    def _folder(self,item):
        path=self.root/item['folder']
        if path.is_symlink() or not path.resolve().is_relative_to(self.root.resolve()):
            raise ValueError('Recording storage changed')
        return path

    def _persist(self,item):
        folder=self._folder(item)
        target=folder/'manifest.json'
        temp=folder/'manifest.tmp'
        data={k:v for k,v in item.items() if not k.startswith('_')}
        with temp.open('w',encoding='utf-8') as out:
            json.dump(data,out);out.flush();os.fsync(out.fileno())
        os.replace(temp,target)

    def _recover(self):
        for manifest in self.root.glob('*/draft-note-*/manifest.json'):
            try:
                if manifest.is_symlink() or not manifest.resolve().is_relative_to(self.root.resolve()):continue
                item=json.loads(manifest.read_text())
                if item.get('schema')!=2 or not isinstance(item.get('id'),str) or not isinstance(item.get('owner'),str):continue
                if item.get('folder')!=manifest.parent.relative_to(self.root).as_posix():continue
                folder=self._folder(item)
                # A completed metadata commit wins if shutdown happened before draft cleanup.
                saved=folder.parent/(item['id']+'.json')
                if saved.is_file() and not saved.is_symlink():
                    note=json.loads(saved.read_text())
                    if note.get('owner')==item['owner'] and note.get('name')==item['id']+'.ogg' and saved.with_suffix('.ogg').is_file():
                        continue
                segments=[]
                # Recover completed segments even if the crash preceded manifest replacement.
                known={s['name']:s for s in item.get('segments',[])}
                for p in sorted(folder.glob('seg-*.ogg')):
                    if p.is_symlink():continue
                    if p.name in known:segments.append(known[p.name])
                    else:
                        seconds=duration(p)
                        if seconds>0:segments.append({'name':p.name,'seconds':seconds})
                partials=list(folder.glob('seg-*.part'))
                for raw in sorted(folder.glob('browser-*.webm')):
                    item['recovery_pending']=True
                for p in partials:
                    if p.is_symlink():continue
                    try:segments.append(recover_part(p))
                    except Exception:item['recovery_pending']=True
                segments=sorted({s['name']:s for s in segments}.values(),key=lambda s:s['name'])
                item['segments']=segments
                item['seconds']=sum(s['seconds'] for s in segments)
                if item.get('phase') in ('starting','capturing','pausing','finalizing'):
                    item['phase']='interrupted';item['error']='Recording interrupted. Committed audio recovered; resume or save this draft.'
                elif item.get('phase')=='saving':item['phase']='interrupted'
                item['revision']=item.get('revision',0)+1
                if item.get('phase') in DRAFT_PHASES:
                    if item.get('source')=='browser':
                        item['command']=None
                        item['phase']='interrupted'
                        item['error']='Browser copy interrupted. Save or recover received audio. Reload and restart the website microphone for a new copy.'
                    self.sessions[item['id']]=item
                    self._persist(item)
            except (OSError,ValueError,KeyError,TypeError):continue

    def devices(self):
        if os.name!='nt':return []
        import sounddevice as sd
        result=[]
        for i,d in enumerate(sd.query_devices()):
            api=sd.query_hostapis(d['hostapi'])['name']
            if d['max_input_channels']>0 and 'WASAPI' in api:
                result.append({'id':i,'name':d['name'],'rate':int(d['default_samplerate']),
                               'channels':min(2,d['max_input_channels']),'host_api':api})
        return result

    def _diagnostic(self,item,stage,error):
        details={'stage':stage,'exception_type':type(error).__name__,'message':str(error)[:240],
                 'sample_rate':item.get('rate'),'channels':item.get('channels'),
                 'device':item.get('device'),'recoverable':True,'at':time.time()}
        args=getattr(error,'args',())
        if len(args)>1 and type(args[1]) is int:details['portaudio_code']=args[1]
        if len(args)>2 and isinstance(args[2],tuple):details['host_error']=[str(v)[:160] for v in args[2]]
        item['diagnostic']=details;item['error']=details['message'];item['phase']='failed';item['revision']+=1

    def history(self,owner=None,offset=0,limit=20):
        cached=self._history_cache.get(owner)
        if cached and time.monotonic()-cached[0]<2:
            result=cached[1]
            return {'notes':result[offset:offset+limit],'total':len(result),'next_offset':offset+limit if offset+limit<len(result) else None}
        result=[]
        for p in self.root.rglob('note-*.json'):
            try:
                if p.is_symlink() or not p.resolve().is_relative_to(self.root.resolve()):continue
                item=json.loads(p.read_text())
                if owner and item.get('owner') not in (None,owner):continue
                name=item.get('name','')
                if Path(name).name!=name or not name.endswith(('.wav','.ogg')):continue
                audio=p.parent/name
                if not audio.is_file() or audio.is_symlink():continue
                item['path']='Voice-notes/'+audio.relative_to(self.root).as_posix()
                result.append(item)
            except (OSError,ValueError,KeyError,TypeError):pass
        result.sort(key=lambda i:i.get('at',0),reverse=True)
        self._history_cache[owner]=(time.monotonic(),result)
        return {'notes':result[offset:offset+limit],'total':len(result),
                'next_offset':offset+limit if offset+limit<len(result) else None}

    def _public(self,item):
        return {'recording_id':item['id'],'context_id':item.get('context_id'),
                'phase':item['phase'],'paused':item['phase']!='capturing',
                'seconds':round(item['seconds'],1),'device':item['device'],'at':item['at'],
                'error':item.get('error',''),'diagnostic':item.get('diagnostic'),
                'revision':item['revision'],'recovery_pending':item.get('recovery_pending',False),'source':item.get('source','wasapi')}

    def state(self,owner=None,recording_id=None):
        with self.lock:
            drafts=[self._public(i) for i in self.sessions.values() if i['phase'] in DRAFT_PHASES and (owner is None or i['owner']==owner)]
            selected=recording_id or self.selected.get(owner or 'local')
            item=next((i for i in drafts if i['recording_id']==selected),None)
            capturing=self.sessions.get(self.capture)
            active_id=self.capture if capturing and (owner is None or capturing['owner']==owner) else None
            data={'recording':bool(item and item['phase'] in ('starting','capturing','pausing','finalizing','paused')),'recording_id':item['recording_id'] if item else None,
                  'context_id':item['context_id'] if item else None,'capturing':bool(item and item['phase']=='capturing'),
                  'active_recording_id':active_id,'active_level':round(capturing.get('copy_level',self.level),3) if active_id else 0,'capture_busy':bool(capturing and owner is not None and capturing['owner']!=owner),
                  'paused':item['paused'] if item else False,'seconds':item['seconds'] if item else 0,
                  'level':round(capturing.get('copy_level',self.level),3) if item and item['recording_id']==active_id else 0,
                  'error':item['error'] if item else '', 'diagnostic':item['diagnostic'] if item else None,
                  'phase':item['phase'] if item else 'idle','drafts':sorted(drafts,key=lambda i:i['at'],reverse=True)}
        history=self.history(owner)
        data.update(history=history['notes'],history_count=history['total'])
        return data

    def get(self,recording_id,owner):
        item=self.sessions.get(recording_id)
        if not item or item['owner']!=owner or item['phase'] not in DRAFT_PHASES:
            raise ValueError('Local recording changed or unavailable. Refresh before continuing.')
        return item

    def start(self,index,name,owner='local',context_id=None):
        with self.operations:
            executable()  # Validate encoder before opening a capture device.
            if self.capture:
                if self.sessions[self.capture]['owner']!=owner:raise ValueError('Another device owns the capture input')
                self._pause(self.sessions[self.capture],reason='Another copy started; this draft is preserved.')
                if self.capture:raise ValueError('Previous browser copy is pausing. Wait for its acknowledgement.')
            if context_id and any(i['owner']==owner and i.get('context_id')==context_id and i['phase'] in DRAFT_PHASES for i in self.sessions.values()):
                raise ValueError('This website already has a draft. Resume or save that draft first.')
            if sum(i['owner']==owner and i['phase'] in DRAFT_PHASES for i in self.sessions.values())>=64:
                raise ValueError('Save or discard an existing draft before creating another.')
            sid='note-'+str(int(time.time()*1000))+'-'+secrets.token_hex(4)
            date=datetime.now().strftime('%Y-%m-%d')
            folder=self.root/date/('draft-'+sid);folder.mkdir(parents=True)
            item={'schema':2,'id':sid,'owner':owner,'context_id':context_id,'at':time.time(),
                  'folder':folder.relative_to(self.root).as_posix(),'phase':'paused','seconds':0.,
                  'segments':[],'device':name,'device_id':index,'revision':1,'error':'','diagnostic':None}
            with self.lock:
                self.sessions[sid]=item;self.selected[owner]=sid
            self._persist(item)
            self._open(item)
            return self.state(owner,sid)

    def _open(self,item):
        import sounddevice as sd
        stage='device_validation'
        try:
            choices=self.devices()
            d=next((d for d in choices if d['id']==item['device_id'] and d['name']==item['device']),None)
            if not d:
                matches=[d for d in choices if d['name']==item['device']]
                if len(matches)!=1:raise ValueError('Recording input changed or ambiguous. Refresh inputs before resuming.')
                d=matches[0];item['device_id']=d['id']
            rate=d['rate'];item['rate']=rate;item['channels']=1;settings=sd.WasapiSettings(exclusive=False,auto_convert=True)
            channels=1
            try:sd.check_input_settings(device=d['id'],channels=1,dtype='int16',samplerate=rate,extra_settings=settings)
            except Exception:
                channels=d.get('channels',1);item['channels']=channels
                sd.check_input_settings(device=d['id'],channels=channels,dtype='int16',samplerate=rate,extra_settings=settings)
            item.update(rate=rate,channels=channels,error='',diagnostic=None)
            if shutil.disk_usage(self.root).free<MIN_FREE_BYTES:raise OSError('Low disk space. Existing draft audio remains preserved.')
            self.free=queue.Queue(maxsize=BUFFER_COUNT);self.ready=queue.Queue(maxsize=BUFFER_COUNT)
            for _ in range(BUFFER_COUNT):self.free.put(bytearray(BUFFER_BYTES))
            self.capture=item['id'];self.fault=None;self.finishing=threading.Event();self.level=0.
            item['phase']='capturing';item['revision']+=1;self._persist(item)
            self.worker=threading.Thread(target=self._write,args=(item,self.free,self.ready,self.finishing),daemon=True,name='voice-encoder')
            self.worker.start();self.accepting=True
            def callback(data,frames,info,status):
                if not self.accepting:return
                if len(data)>BUFFER_BYTES:
                    self.fault=('capture_buffer','Audio callback exceeded the bounded buffer');self.accepting=False;return
                try:buffer=self.free.get_nowait()
                except queue.Empty:
                    self.fault=('capture_buffer','Audio encoder fell behind. The committed draft is preserved.');self.accepting=False;return
                memoryview(buffer)[:len(data)]=data
                self.ready.put_nowait((buffer,len(data),frames,status))
            stage='device_open'
            self.stream=sd.RawInputStream(device=d['id'],samplerate=rate,channels=channels,dtype='int16',
                extra_settings=settings,blocksize=0,latency='high',callback=callback)
            self.stream.start()
        except Exception as e:
            if self.capture==item['id']:self._end_capture(item)
            self._diagnostic(item,stage,e);self._persist(item)
            raise

    def _write(self,item,free,ready,finishing):
        encoder=None;segment_seconds=0.;part=None;last_disk_check=0.
        try:
            while not finishing.is_set() or not ready.empty():
                try:buffer,size,frames,status=ready.get(timeout=.1)
                except queue.Empty:continue
                try:
                    if self.fault:continue
                    if encoder is None:
                        if time.monotonic()-last_disk_check>1:
                            if shutil.disk_usage(self.root).free<MIN_FREE_BYTES:raise OSError('Low disk space. Committed audio remains recoverable.')
                            last_disk_check=time.monotonic()
                        number=len(item['segments'])+1
                        part=self._folder(item)/f'seg-{number:06d}.part'
                        if part.exists():raise OSError('An interrupted segment requires recovery before resume')
                        encoder=OpusSegment(part,item['rate'],item['channels']);self.encoder=encoder
                    encoder.write(memoryview(buffer)[:size])
                    duration=frames/item['rate'];segment_seconds+=duration
                    samples=array.array('h');samples.frombytes(memoryview(buffer)[:size])
                    level=min(1.,math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))/32768.)
                    with self.lock:
                        item['seconds']+=duration;self.level=level
                        if status:item['error']='Capture reported '+str(status)
                    if segment_seconds>=SEGMENT_SECONDS:
                        self._commit(item,encoder,part,segment_seconds)
                        encoder=None;self.encoder=None;segment_seconds=0.
                finally:free.put_nowait(buffer);ready.task_done()
            if encoder:
                self._commit(item,encoder,part,segment_seconds)
                encoder=None;self.encoder=None
        except Exception as e:
            if encoder:encoder.abort()
            self.encoder=None;self.fault=('encoder',str(e));self.accepting=False
            self._diagnostic(item,'encoder',e)
            # Failed output stays on disk for explicit startup recovery.
            try:self._persist(item)
            except OSError:pass
            while True:
                try:buffer,_,_,_=ready.get_nowait();free.put_nowait(buffer);ready.task_done()
                except queue.Empty:break

    def _commit(self,item,encoder,part,seconds):
        encoder.finish();completed=part.with_suffix('.ogg')
        os.replace(part,completed)
        with self.lock:
            item['segments'].append({'name':completed.name,'seconds':seconds});item['revision']+=1
        self._persist(item)

    def _end_capture(self,item):
        self.accepting=False
        stream=self.stream;self.stream=None
        if stream:
            try:stream.stop()
            except Exception as e:item['error']='Capture device disconnected while stopping: '+str(e)[:160]
            try:stream.close()
            except Exception:pass
        if self.worker:
            self.finishing.set();self.worker.join(timeout=12)
            if self.worker.is_alive():
                if self.encoder:self.encoder.abort()
                self.worker.join(timeout=5)
                self.fault=('encoder','Audio worker timed out. Recovery files were preserved.')
            if self.worker.is_alive():raise RuntimeError('Audio worker is still closing. Draft files remain preserved.')
            self.worker=None
        self.capture=None;self.level=0.
        # Duration must describe committed audio, not samples lost in a failed encoder.
        item['seconds']=sum(s['seconds'] for s in item['segments'])
        item['recovery_pending']=any(self._folder(item).glob('seg-*.part'))

    def _pause(self,item,reason=''):
        if item.get('source')=='browser':
            self.browser_pause(item,True)
            if reason:item['error']=reason
            return
        if self.capture==item['id']:self._end_capture(item)
        if item['phase']!='failed':item['phase']='paused'
        if reason:item['error']=reason
        item['revision']+=1;self._persist(item)

    def pause(self,paused,recording_id=None,owner='local'):
        with self.operations:
            item=self.get(recording_id or self.selected.get(owner),owner)
            self.selected[owner]=item['id']
            if item.get('source')=='browser':return self.browser_pause(item,paused)
            if paused:self._pause(item)
            elif item['phase']!='capturing':
                if self.capture:
                    if self.sessions[self.capture]['owner']!=owner:raise ValueError('Another device owns the capture input')
                    self._pause(self.sessions[self.capture],reason='Another draft resumed; this copy is preserved.')
                    if self.capture:raise ValueError('Previous browser copy is pausing. Wait for its acknowledgement.')
                if item.get('recovery_pending'):raise ValueError('Recover the interrupted segment before resuming this draft')
                self._open(item)
            return self.state(owner,item['id'])

    def preview(self,recording_id=None,owner='local'):
        with self.operations:
            item=self.get(recording_id or self.selected.get(owner),owner)
            if item['phase'] not in ('paused','interrupted','failed'):raise ValueError('Pause the local copy before previewing it')
            destination=self._folder(item)/'preview.ogg'
            if destination.is_file() and item.get('_preview_revision')==item['revision']:return destination
            result=assemble(self._folder(item),item['segments'],destination)
            item['_preview_revision']=item['revision']
            return result

    def stop(self,save=True,recording_id=None,owner='local'):
        with self.operations:
            sid=recording_id or self.selected.get(owner)
            if sid is None:return self.state(owner)
            item=self.get(sid,owner)
            if item.get('source')=='browser':
                pending=self.browser_stop(item,save)
                if pending is not None:return pending
            if self.capture==sid:self._pause(item)
            folder=self._folder(item)
            if save:
                if item.get('recovery_pending'):raise ValueError('Interrupted audio needs recovery before finalizing this draft')
                if not item['segments']:raise ValueError('This copy has no committed audio. Resume or discard it.')
                item['phase']='saving';self._persist(item)
                destination=folder.parent/(sid+'.ogg')
                try:
                    assemble(folder,item['segments'],destination)
                    note={'name':destination.name,'seconds':round(item['seconds'],1),'at':item['at'],
                          'device':item['device'],'owner':owner,'context_id':item.get('context_id'),
                          'codec':'opus','size':destination.stat().st_size}
                    temp=destination.with_suffix('.json.tmp')
                    with temp.open('w',encoding='utf-8') as out:
                        json.dump(note,out);out.flush();os.fsync(out.fileno())
                    os.replace(temp,destination.with_suffix('.json'))
                except Exception as e:
                    self._diagnostic(item,'save',e);self._persist(item);raise
                item['phase']='saved';self._history_cache.clear()
            else:item['phase']='discarded'
            item['revision']+=1;self._persist(item)
            # Only generated storage for this exact draft is removed after a durable save/discard.
            shutil.rmtree(folder)
            with self.lock:
                self.sessions.pop(sid,None)
                if self.selected.get(owner)==sid:self.selected.pop(owner,None)
            return self.state(owner)

    def recover(self,recording_id,owner):
        with self.operations:
            item=self.get(recording_id,owner)
            if item.get('source')=='browser':return self.browser_recover(item)
            if item['phase'] not in ('paused','interrupted','failed'):raise ValueError('Pause the copy before recovery')
            folder=self._folder(item);failed=False
            for part in sorted(folder.glob('seg-*.part')):
                if part.is_symlink():failed=True;continue
                try:
                    recovered=recover_part(part)
                    if not any(s['name']==recovered['name'] for s in item['segments']):item['segments'].append(recovered)
                except Exception:failed=True
            item['segments'].sort(key=lambda s:s['name'])
            item['seconds']=sum(s['seconds'] for s in item['segments'])
            item['recovery_pending']=failed;item['revision']+=1
            item['phase']='interrupted' if failed else 'paused'
            item['error']='An interrupted segment remains unreadable. Its original file is preserved.' if failed else ''
            self._persist(item);self.selected[owner]=recording_id
            return self.state(owner,recording_id)

    def rebind(self,recording_id,owner,context_id):
        with self.operations:
            item=self.get(recording_id,owner)
            if item['phase'] not in ('paused','interrupted','failed'):raise ValueError('Pause the copy before linking another input')
            if any(i is not item and i['owner']==owner and i.get('context_id')==context_id and i['phase'] in DRAFT_PHASES for i in self.sessions.values()):
                raise ValueError('The selected input already has another draft')
            item['context_id']=context_id;item['revision']+=1;self._persist(item)
            self.selected[owner]=recording_id
            return self.state(owner,recording_id)

    def tick(self,authorized,current_context):
        with self.operations:
            self.browser_tick(authorized,current_context)
            item=self.sessions.get(self.capture)
            if item and item.get('source')=='browser':return
            if not item:return
            if not authorized(item['owner']):
                self._pause(item,reason='Permission withdrawn. Audio draft preserved.')
            elif self.fault:
                stage,message=self.fault
                self._pause(item)
                self._diagnostic(item,stage,RuntimeError(message));self._persist(item)
            elif item.get('context_id') and item['context_id']!=current_context:
                self._pause(item,reason='Website target changed. Copy paused; website recording is independent.')

    def close(self):
        with self.operations:
            if self.capture:self._pause(self.sessions[self.capture],reason='Companion closed. Draft preserved for resume or save.')
