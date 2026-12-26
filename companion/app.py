import asyncio
import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from .input_control import Control
from .audio_control import WindowsAudio
from .extension_bridge import ExtensionBridge
from .context_bridge import ContextBridge
from .pc_tools import Files,WindowsApps,Browser,SCHEMAS,PendingFile
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

COOKIE = 'pc_session'
def digest(s): return hashlib.sha256(s.encode()).hexdigest()

class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')
class Pair(Body):
    code: str = Field(min_length=8, max_length=8, pattern=r'^\d{8}$')
    name: str = Field(min_length=1, max_length=60)
class ToolRequest(Body):
    tool:str = Field(max_length=50)
    payload:dict = Field(default_factory=dict)
class Grant(Body):
    path:str = Field(min_length=1,max_length=500)
class Claim(Body):
    receipt: str = Field(min_length=32, max_length=128)


def create_app(data_dir=None, origins=None, input_backend=None):
    root = Path(data_dir or os.getenv('PC_ASSISTANT_DATA', str(Path.home() / 'PC-Assistant-Data')))
    root.mkdir(parents=True, exist_ok=True)
    owner_file = root / 'owner.key'
    if not owner_file.exists():
        with owner_file.open('x') as f: f.write(secrets.token_urlsafe(48))
        try: owner_file.chmod(0o600)
        except OSError: pass
    owner = owner_file.read_text().strip()
    allowed = set(origins or os.getenv('PC_ASSISTANT_ORIGINS', 'http://127.0.0.1:8765,http://localhost:8765').split(','))
    dbfile = root / 'state.sqlite3'
    def db():
        c = sqlite3.connect(dbfile, timeout=5)
        c.row_factory = sqlite3.Row
        return c
    with db() as c:
        c.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS codes(hash TEXT PRIMARY KEY, expires REAL);
        CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, receipt TEXT UNIQUE, name TEXT, state TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY, name TEXT, token TEXT UNIQUE, csrf TEXT, expires REAL, revoked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at REAL, event TEXT, device TEXT);
        CREATE TABLE IF NOT EXISTS tool_permissions(device TEXT PRIMARY KEY, enabled INTEGER DEFAULT 0);
        PRAGMA user_version=2;
        ''')
    control = Control(input_backend)
    audio=WindowsAudio();files=Files(root);extension=ExtensionBridge(files); apps=WindowsApps(); browser=Browser(root,files)
    @asynccontextmanager
    async def lifespan(app):
        async def watchdog():
            while True:
                await asyncio.sleep(0.25)
                try: control.expire()
                except RuntimeError: pass
        task=asyncio.create_task(watchdog())
        try: yield
        finally:
            task.cancel()
            try: await task
            except asyncio.CancelledError: pass
            control.stop()
            await browser.stop()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.control=control
    rates = {}
    def rate(ip):
        now = time.time()
        for key in list(rates):
            if now-rates[key][0] > 60: del rates[key]
        start, n = rates.get(ip, (now, 0))
        if n >= 10: raise HTTPException(429, 'Too many pairing attempts. Wait one minute.')
        rates[ip] = (start, n+1)
    def admin(request):
        if request.client.host not in ('127.0.0.1', '::1', 'testclient') or not secrets.compare_digest(request.headers.get('x-owner-key',''), owner):
            raise HTTPException(403, 'Owner command required on the PC.')
    def device(token):
        with db() as c:
            r=c.execute('SELECT * FROM devices WHERE token=? AND revoked=0 AND expires>?', (digest(token or ''),time.time())).fetchone()
        if not r: raise HTTPException(401, 'Pair this device with your PC.')
        return dict(r)
    def audit(event, did=''):
        with db() as c: c.execute('INSERT INTO audit(at,event,device) VALUES(?,?,?)',(time.time(),event,did))
    @app.middleware('http')
    async def security(request, call_next):
        origin=request.headers.get('origin')
        if origin and origin not in allowed: return JSONResponse({'detail':'Origin not allowed'},status_code=403)
        host=request.headers.get('host','')
        if host not in {urlparse(o).netloc for o in allowed}: return JSONResponse({'detail':'Host not configured'},status_code=403)
        if request.method not in ('GET','HEAD') and request.url.path.startswith('/api/') and not origin:
            return JSONResponse({'detail':'Browser origin required'},status_code=403)
        try:
            if int(request.headers.get('content-length','0'))>(20*1024*1024 if request.url.path=='/api/files/upload' else 262144 if request.url.path=='/api/tools/run' else 4096): return JSONResponse({'detail':'Request too large'},status_code=413)
        except ValueError: return JSONResponse({'detail':'Invalid content length'},status_code=400)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
        if request.url.path.startswith(('/api/','/owner/','/extension/')): response.headers['Cache-Control']='no-store'
        return response
    @app.get('/api/health')
    def health(): return {'status':'online','phase':3,'release':'3.20','protocol_version':1,'capabilities':['pairing','connection_status','mouse','keyboard','files','apps','dedicated_browser'],'ai_required':False}
    def permitted(d):
        with db() as c:r=c.execute('SELECT enabled FROM tool_permissions WHERE device=?',(d['id'],)).fetchone()
        return bool(r and r['enabled'])
    def extension_authorized(did):
        with db() as c:
            r=c.execute('SELECT d.id FROM devices d JOIN tool_permissions t ON t.device=d.id WHERE d.id=? AND d.revoked=0 AND d.expires>? AND t.enabled=1',(did,time.time())).fetchone()
        return bool(r)
    extension.authorized=extension_authorized
    contexts=ContextBridge(extension_authorized)
    @app.post('/owner/grant')
    def grant_folder(body:Grant,request:Request):
        admin(request)
        try:return files.grant(body.path)
        except (ValueError,OSError) as e:raise HTTPException(400,str(e))
    @app.get('/api/tools/state')
    def tools_state(request:Request):
        d=device(request.cookies.get(COOKIE))
        snapshot=contexts.snapshot() if permitted(d) else {'website_contexts':[], 'website_context_state':{'protocol':2,'revision':0,'status':'permission_required','epoch':0,'active_context':None}}
        return {'enabled':permitted(d),'folders':[{'id':k,'path':v} for k,v in files.grants().items()] if permitted(d) else [],'windows_available':apps.available,**snapshot,'extension_pending':extension.pending() if permitted(d) else [],'pending_file':browser.pending_info() if permitted(d) else None,'file_bridge':bool(browser.file_hooks) if permitted(d) else False,'browser_running':browser.context is not None,'browser_mode':'visible' if browser.visible else 'background'}
    @app.post('/extension/message')
    async def extension_message(request:Request):
        keyfile=root/'extension.key'
        if request.client.host not in ('127.0.0.1','::1') or not keyfile.exists() or not secrets.compare_digest(request.headers.get('x-extension-key',''),keyfile.read_text().strip()):raise HTTPException(403,'Extension authorization required')
        raw=await request.body()
        if len(raw)>4096:raise HTTPException(413,'Extension message too large')
        try:
            data=json.loads(raw)
            if not isinstance(data,dict):raise ValueError('Invalid message')
            op=data.get('op');token=data.get('token','')
            if not isinstance(token,str) or len(token)>64:raise ValueError('Invalid token')
            if op in ('activate','context') and data.get('protocol')!=2:raise ValueError('Reload the PC Assistant extension. Browser bridge protocol 2 is required.')
            if op=='activate':return contexts.activate(data['session'],data['epoch'],data.get('tab'),data['status'])
            if op=='context':return contexts.sync(data['context'],data['url'],data['controls'],data.get('ack'),data.get('focus','0'),session=data['session'],epoch=data['epoch'],tab=data['tab'],status=data.get('status','ready'),observation=data.get('observation'))
            if op=='voice':raise ValueError('Audio copy transport was removed. Reload the extension.')
            if op=='create':return extension.create(data['url'],data.get('accept',''),data.get('source','phone'))
            if op=='status':return extension.status(token)
            if op=='chunk':return extension.chunk(token,int(data['offset']))
            if op=='cancel':return extension.cancel(token)
            raise ValueError('Unsupported operation')
        except (ValueError,KeyError,TypeError) as e:raise HTTPException(400,str(e))
    def voice_target(target):
        if not isinstance(target,dict) or set(target)!={'context','focus','epoch'} or type(target['epoch']) is not int or not all(isinstance(target[k],str) and len(target[k])<=80 for k in ('context','focus')):
            raise ValueError('Invalid website recording target')
        contexts.validate_target(target['context'],target['focus'],target['epoch'])
        return target['context']

    # Retired endpoints prevent cached phone clients from starting copy capture.
    @app.get('/api/voice/state')
    @app.get('/api/voice/history')
    @app.get('/api/voice/devices')
    @app.get('/api/voice/preview')
    def retired_voice_copy(request:Request):
        file_authorize(request)
        raise HTTPException(410,'Local voice copies were removed. Existing files remain in Workspace / Voice-notes.')

    @app.post('/api/voice/control')
    def retired_voice_control(request:Request,body:dict):
        file_authorize(request,True)
        raise HTTPException(410,'Local voice copies were removed. Use website voice controls.')

    @app.post('/api/extension/press')
    def extension_press(request:Request,body:dict):
        d=file_authorize(request,True)
        if not {'context','control','focus','epoch'}<=set(body) or set(body)-{'context','control','source','focus','epoch'} or type(body.get('epoch')) is not int or not all(isinstance(v,str) and len(v)<=80 for k,v in body.items() if k!='epoch'):raise HTTPException(400,'Invalid control request')
        try:return contexts.press(body['context'],body['control'],d['id'],body.get('source'),focus=body['focus'],epoch=body['epoch'])
        except ValueError as e:raise HTTPException(400,str(e))
    @app.post('/api/extension/attach')
    def extension_attach(body:PendingFile,request:Request):
        d=file_authorize(request,True)
        try:return extension.attach(body.token,body.folder,body.path,d['id'])
        except (ValueError,OSError) as e:raise HTTPException(400,str(e))
    @app.post('/api/extension/cancel')
    def extension_cancel(request:Request,body:dict):
        file_authorize(request,True)
        token=body.get('token')
        if not isinstance(token,str) or len(token)>64:raise HTTPException(400,'Invalid request token')
        return extension.cancel(token)
    @app.post('/api/tools/run')
    async def run_tool(body:ToolRequest,request:Request):
        def authorize():
            d=device(request.cookies.get(COOKIE))
            if not secrets.compare_digest(request.headers.get('x-csrf-token',''),d['csrf']):raise HTTPException(403,'CSRF check failed')
            if not permitted(d):raise HTTPException(403,'Tools disabled. Enable this device using Owner.ps1 tools-on on the PC.')
            return d
        d=authorize()
        if body.tool not in SCHEMAS:raise HTTPException(400,'Unsupported tool')
        try:a=SCHEMAS[body.tool].model_validate(body.payload).model_dump()
        except ValueError:raise HTTPException(400,'Invalid tool payload')
        audit('tool_started:'+body.tool,d['id'])
        try:
            if body.tool.startswith('audio.'):
                result=await asyncio.to_thread(audio.run,body.tool,a)
            elif body.tool.startswith('file.'):result=files.run(body.tool,a)
            elif body.tool.startswith('app.'):
                if body.tool!='app.list' and control.owner:raise ValueError('Release touchpad control before app actions')
                result=apps.run(body.tool,a)
            else:
                if (body.tool=='browser.show' or (body.tool=='browser.start' and a['visible'])) and control.owner:raise ValueError('Release touchpad control before starting visible Chrome')
                result=await asyncio.wait_for(browser.run(body.tool,a,authorize),timeout=55)
        except HTTPException:raise
        except (ValueError,OSError,UnicodeError) as e:
            audit('tool_failed:'+body.tool,d['id']);raise HTTPException(400,str(e))
        except Exception:
            audit('tool_failed:'+body.tool,d['id']);raise HTTPException(400,'Browser operation failed or timed out. Refresh its state before retrying.')
        authorize()
        audit('tool_completed:'+body.tool,d['id'])
        return {'tool':body.tool,'result':result}
    def file_authorize(request,mutation=False):
        d=device(request.cookies.get(COOKIE))
        if not permitted(d):raise HTTPException(403,'Tools are disabled for this device')
        if mutation and not secrets.compare_digest(request.headers.get('x-csrf-token',''),d['csrf']):raise HTTPException(403,'CSRF check failed')
        return d
    @app.get('/api/files/download')
    def file_download(request:Request,folder:str,path:str):
        d=file_authorize(request)
        try:
            p=files.path(folder,path)
            limit=256*1024*1024 if p.suffix.lower()=='.apk' else 20*1024*1024
            if not p.is_file() or p.stat().st_size>limit:raise ValueError('APK download limit is 256 MiB; other files are limited to 20 MiB')
        except (OSError,ValueError) as e:raise HTTPException(400,str(e))
        audit('file_download',d['id'])
        return FileResponse(p,filename=p.name,media_type='application/vnd.android.package-archive' if p.suffix.lower()=='.apk' else 'application/octet-stream',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    @app.post('/api/files/upload')
    async def file_upload(request:Request,folder:str,path:str):
        d=file_authorize(request,True)
        try:
            target=files.path(folder,path)
            if target.exists() or not target.parent.is_dir():raise ValueError('Choose a new filename in the current folder')
            tmp=target.with_name('.pc-upload-'+secrets.token_hex(8)+'.tmp');size=0
            try:
                with tmp.open('xb') as f:
                    async for block in request.stream():
                        file_authorize(request,True);size+=len(block)
                        if size>20*1024*1024:raise ValueError('Upload limit is 20 MiB')
                        f.write(block)
                with files.lock:
                    target=files.path(folder,path)
                    if os.name=='nt':tmp.rename(target)
                    else:os.link(tmp,target);tmp.unlink()
            finally:tmp.unlink(missing_ok=True)
        except (ValueError,OSError) as e:raise HTTPException(400,str(e))
        audit('file_upload',d['id']);return {'uploaded':True,'name':target.name,'bytes':size}
    @app.post('/owner/stop')
    async def owner_stop(request:Request):
        admin(request); control.stop(); audit('control_stopped_by_owner')
        return {'stopped':True}
    @app.post('/owner/code')
    def newcode(request:Request):
        admin(request)
        code=f'{secrets.randbelow(100000000):08d}'
        with db() as c:
            c.execute('DELETE FROM codes')
            c.execute('INSERT INTO codes VALUES(?,?)',(digest(code),time.time()+300))
        return {'code':code,'expires_in':300}
    @app.get('/owner/requests')
    def pending(request:Request):
        admin(request)
        with db() as c: rows=c.execute("SELECT id,name,state FROM requests WHERE state='pending' AND expires>?",(time.time(),)).fetchall()
        return [dict(r) for r in rows]
    @app.post('/owner/approve/{rid}')
    def approve(rid:str,request:Request):
        admin(request)
        with db() as c:
            cur=c.execute("UPDATE requests SET state='approved' WHERE id=? AND state='pending' AND expires>?",(rid,time.time()))
            if not cur.rowcount: raise HTTPException(404,'Pending request not found or expired')
        audit('pairing_approved',rid)
        return {'approved':True}
    @app.get('/owner/devices')
    def devices(request:Request):
        admin(request)
        with db() as c: return [dict(r) for r in c.execute('SELECT id,name,revoked FROM devices').fetchall()]
    @app.post('/owner/revoke/{did}')
    def revoke(did:str,request:Request):
        admin(request)
        with db() as c:
            cur=c.execute('UPDATE devices SET revoked=1 WHERE id=?',(did,))
            if not cur.rowcount: raise HTTPException(404,'Device not found')
        audit('device_revoked',did)
        return {'revoked':True}
    @app.post('/owner/{toggle}/{identity}')
    def tools_permission(toggle:str,identity:str,request:Request):
        # This route must not shadow existing approve/revoke paths.
        if toggle not in ('tools-on','tools-off'):raise HTTPException(404,'Unknown owner command')
        admin(request)
        with db() as c:
            rows=c.execute('SELECT id FROM devices WHERE (id=? OR name=?) AND revoked=0',(identity,identity)).fetchall()
            if len(rows)!=1:raise HTTPException(400,'Choose one unique device ID or exact device name')
            did=rows[0]['id']
            c.execute('INSERT OR REPLACE INTO tool_permissions(device,enabled) VALUES(?,?)',(did,int(toggle=='tools-on')))
        audit(toggle,did);return {'device_id':did,'tools_enabled':toggle=='tools-on'}
    @app.post('/api/pair/request')
    def request_pair(body:Pair,request:Request):
        rate(request.client.host)
        rid=secrets.token_hex(12); receipt=secrets.token_urlsafe(32)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT expires FROM codes WHERE hash=?',(digest(body.code),)).fetchone()
            if not row or row['expires']<=time.time(): raise HTTPException(400,'Invalid or expired pairing code')
            c.execute('DELETE FROM codes WHERE hash=?',(digest(body.code),))
            c.execute('INSERT INTO requests VALUES(?,?,?,?,?)',(rid,digest(receipt),body.name,'pending',time.time()+300))
        audit('pairing_requested',rid)
        return {'request_id':rid,'receipt':receipt}
    @app.post('/api/pair/claim')
    def claim(body:Claim,request:Request):
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT * FROM requests WHERE receipt=?',(digest(body.receipt),)).fetchone()
            if not r or r['expires']<=time.time(): raise HTTPException(410,'Pairing expired. Start again.')
            if r['state']=='pending': return {'state':'pending'}
            if r['state']!='approved': raise HTTPException(410,'Pairing receipt already used')
            token=secrets.token_urlsafe(48); csrf=secrets.token_urlsafe(32)
            c.execute('INSERT INTO devices(id,name,token,csrf,expires) VALUES(?,?,?,?,?)',(r['id'],r['name'],digest(token),csrf,time.time()+30*86400))
            c.execute("UPDATE requests SET state='claimed' WHERE id=?",(r['id'],))
        audit('device_paired',r['id'])
        response=JSONResponse({'state':'paired','device_id':r['id']})
        response.set_cookie(COOKIE,token,httponly=True,secure=request.headers.get('origin','').startswith('https://'),samesite='strict',max_age=30*86400,path='/')
        return response
    @app.get('/api/session')
    def session(request:Request):
        d=device(request.cookies.get(COOKIE))
        return {'device_id':d['id'],'name':d['name'],'csrf':d['csrf'],'phase':3,'release':'3.20'}
    @app.post('/api/logout')
    def logout(request:Request):
        d=device(request.cookies.get(COOKIE))
        if not secrets.compare_digest(request.headers.get('x-csrf-token',''),d['csrf']): raise HTTPException(403,'CSRF check failed')
        with db() as c: c.execute('UPDATE devices SET revoked=1 WHERE id=?',(d['id'],))
        response=JSONResponse({'signed_out':True}); response.delete_cookie(COOKIE)
        return response
    @app.websocket('/api/events')
    async def events(ws:WebSocket):
        if ws.headers.get('origin') not in allowed or ws.headers.get('host') not in {urlparse(o).netloc for o in allowed}:
            await ws.close(code=4403); return
        try: d=device(ws.cookies.get(COOKIE))
        except HTTPException:
            await ws.close(code=4401); return
        connection=secrets.token_hex(16)
        await ws.accept()
        changed=asyncio.Event()
        loop=asyncio.get_running_loop()
        def wake():
            if not loop.is_closed():loop.call_soon_threadsafe(changed.set)
        unsubscribe=contexts.subscribe(wake)
        receiving=None
        waking=None
        sent_revision=None
        try:
            while True:
                d=device(ws.cookies.get(COOKIE))
                control.expire()
                changed.clear()
                snapshot=contexts.snapshot() if permitted(d) else {'website_contexts':[], 'website_context_state':{'protocol':2,'revision':0,'status':'permission_required','epoch':0,'active_context':None}}
                stamp=(snapshot['website_context_state']['revision'],snapshot['website_context_state']['status'])
                update=snapshot if stamp!=sent_revision else {}
                await ws.send_json({'type':'status','protocol_version':1,'phase':3,'release':'3.20','device_id':d['id'],'at':time.time(),'status':'connected','input_available':control.backend.available,'control':{'mine':control.owner==connection,'owner':control.name},**update})
                sent_revision=stamp
                if receiving is None:receiving=asyncio.create_task(ws.receive_text())
                waking=asyncio.create_task(changed.wait())
                done,_=await asyncio.wait((receiving,waking),timeout=1,return_when=asyncio.FIRST_COMPLETED)
                waking.cancel()
                await asyncio.gather(waking,return_exceptions=True)
                waking=None
                if receiving not in done:continue
                message=receiving.result()
                receiving=None
                if len(message)>4096: await ws.close(code=1009); return
                data=json.loads(message)
                if data == {'type':'ping','protocol_version':1}:
                    control.heartbeat(connection); continue
                if not isinstance(data,dict) or data.get('protocol_version')!=1 or data.get('type') not in ('control.acquire','control.release','control.stop','input'):
                    await ws.close(code=1008); return
                if not secrets.compare_digest(str(data.get('csrf','')),d['csrf']):
                    await ws.close(code=4403); return
                try:
                    if data['type']=='control.acquire':
                        if control.owner==connection: raise ValueError('This connection already controls the PC')
                        control.acquire(connection,d['name']); audit('control_acquired',d['id'])
                        await ws.send_json({'type':'acquired'})
                    elif data['type']=='control.stop':
                        control.stop(); audit('control_stopped',d['id'])
                    elif data['type']=='control.release':
                        if control.owner==connection: control.stop()
                    else:
                        action=data.get('action')
                        if not isinstance(action,dict):raise ValueError('Invalid input action')
                        binding=action.get('target');action={k:v for k,v in action.items() if k!='target'}
                        def input_authorize():
                            device(ws.cookies.get(COOKIE))
                            if binding is not None:voice_target(binding)
                        input_authorize()
                        await control.action_async(connection,data.get('seq'),action,input_authorize)
                        await ws.send_json({'type':'input_ack','seq':data.get('seq')})
                except (ValueError,RuntimeError) as e:
                    if control.owner==connection: control.stop()
                    await ws.send_json({'type':'input_error','detail':str(e)})
        except HTTPException: await ws.close(code=4401)
        except (WebSocketDisconnect,RuntimeError): pass
        except (ValueError,TypeError): await ws.close(code=1008)
        finally:
            unsubscribe()
            for task in (receiving,waking):
                if task is not None:task.cancel()
            await asyncio.gather(*(task for task in (receiving,waking) if task is not None),return_exceptions=True)
            if control.owner==connection: control.stop()
    static=Path(__file__).resolve().parent.parent/'apps/web/out'
    if static.exists(): app.mount('/',StaticFiles(directory=static,html=True),name='dashboard')
    return app
