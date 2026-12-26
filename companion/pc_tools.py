"""Owner-scoped file tools, explicit Windows targets, independent browser profile."""
import asyncio
import base64
import ctypes
import hashlib
import json
import io
import os
import secrets
import subprocess
import threading
import time
from ctypes import wintypes as w
from pathlib import Path
from urllib.parse import urlsplit
from pydantic import BaseModel,ConfigDict,Field

class Payload(BaseModel):model_config=ConfigDict(extra='forbid')
class Empty(Payload):pass
class AudioMute(Payload):
    device:str=Field(min_length=1,max_length=512)
    muted:bool=Field(strict=True)
class PageButton(Payload):
    name:str=Field(min_length=1,max_length=300)
    url:str=Field(min_length=1,max_length=2000)
    confirm:bool=False
class FilePath(Payload):
    folder:str=Field(min_length=1,max_length=40)
    path:str=Field(default='',max_length=240)
class PendingFile(FilePath):
    token:str=Field(min_length=16,max_length=64)
class PendingToken(Payload):token:str=Field(min_length=16,max_length=64)
class FileWrite(FilePath):
    text:str=Field(max_length=65536)
    version:str|None=Field(default=None,max_length=64)
class FileCreate(FilePath):
    kind:str=Field(pattern='^(text|docx|xlsx|pdf|empty)$')
class FileRename(FilePath):
    destination:str=Field(min_length=1,max_length=240)
    fingerprint:str=Field(min_length=64,max_length=64)
class FileMove(FilePath):
    destination:str=Field(min_length=1,max_length=240)
    version:str=Field(min_length=64,max_length=64)
class Window(Payload):
    handle:int=Field(gt=0)
    pid:int=Field(gt=0)
    title:str=Field(max_length=1024)
    confirm:bool=False
class Launch(Payload):app:str=Field(pattern='^notepad$')
class BrowserStart(Payload):
    visible:bool=True
    confirm_restart:bool=False
class Tab(Payload):
    tab:str=Field(min_length=1,max_length=40)
    confirm:bool=False
class Navigate(Payload):url:str=Field(min_length=1,max_length=2000)
class Selector(Payload):selector:str=Field(min_length=1,max_length=300)
class Fill(Selector):value:str=Field(max_length=2000)
class Transfer(Selector):
    folder:str=Field(min_length=1,max_length=40)
    path:str=Field(min_length=1,max_length=240)
SCHEMAS={'audio.list':Empty,'audio.mute':AudioMute,'browser.buttons':Empty,'browser.press_button':PageButton,'file.mkdir':FilePath,'file.create':FileCreate,'file.info':FilePath,'file.rename':FileRename,'file.list':FilePath,'file.read':FilePath,'file.write':FileWrite,'file.move':FileMove,'app.list':Empty,'app.launch':Launch,'app.minimize':Window,'app.restore':Window,'app.focus':Window,'app.close':Window,'browser.diagnostics':Empty,'browser.arm_files':Empty,'browser.disarm_files':Empty,'browser.attach_pending':PendingFile,'browser.cancel_file':PendingToken,'browser.tabs':Empty,'browser.new_tab':Empty,'browser.select':Tab,'browser.close_tab':Tab,'browser.start':BrowserStart,'browser.stop':Empty,'browser.minimize':Empty,'browser.show':Empty,'browser.navigate':Navigate,'browser.read':Empty,'browser.click':Selector,'browser.fill':Fill,'browser.screenshot':Empty,'browser.download':Transfer,'browser.upload':Transfer}

def version(data):return hashlib.sha256(data).hexdigest()
def safe_url(url):
    u=urlsplit(url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password:raise ValueError('Use an http(s) URL without credentials')
    return url

class Files:
    def __init__(self,root):
        self.root=Path(root);self.config=self.root/'folders.json';self.lock=threading.RLock()
        workspace=self.root/'Workspace';workspace.mkdir(exist_ok=True)
        if not self.config.exists():self.config.write_text(json.dumps({'workspace':str(workspace.resolve())}))
    def grants(self):return json.loads(self.config.read_text())
    def grant(self,path):
        p=Path(path).resolve(strict=True)
        if p.is_relative_to(self.root.resolve()) or self.root.resolve().is_relative_to(p):raise ValueError('Private assistant data cannot be granted; use its workspace or another folder')
        if not p.is_dir():raise ValueError('Grant an existing folder')
        if p==Path(p.anchor):raise ValueError('Grant a specific folder, not a whole drive')
        with self.lock:
            grants=self.grants();key='folder-'+version(str(p).encode())[:10];grants[key]=str(p)
            tmp=self.config.with_suffix('.tmp');tmp.write_text(json.dumps(grants));os.replace(tmp,self.config)
        return {'id':key,'path':str(p)}
    def path(self,folder,relative):
        grants=self.grants()
        if folder not in grants:raise ValueError('Folder is not granted')
        granted=Path(grants[folder])
        if granted.is_symlink() or (hasattr(granted,'is_junction') and granted.is_junction()):raise ValueError('Granted folder was replaced by a link')
        root=granted.resolve(strict=True)
        # No alternate stream syntax, drive-relative paths, traversal or UNC paths.
        raw=relative.replace('\\','/')
        if raw.startswith('/') or ':' in raw or any(x=='..' for x in raw.split('/')):raise ValueError('Unsafe relative path')
        target=(root/raw).resolve()
        if not target.is_relative_to(root):raise ValueError('Path escapes approved folder')
        # Reject reparse/symlink components, including junctions, within the grant.
        current=root
        for part in Path(raw).parts:
            current=current/part
            if current.is_symlink() or (hasattr(current,'is_junction') and current.is_junction()):raise ValueError('Links/junctions are not supported')
        return target
    def fingerprint(self,p):
        stat=p.stat();return version(f'{stat.st_size}:{stat.st_mtime_ns}:{stat.st_ino}'.encode())
    def read(self,p):
        if not p.is_file() or p.stat().st_size>65536:raise ValueError('Read supports text files up to 64 KiB')
        data=p.read_bytes();return {'text':data.decode('utf-8'),'version':version(data)}
    def run(self,tool,a):
        with self.lock:
            p=self.path(a['folder'],a['path'])
            if tool=='file.list':
                if not p.is_dir():raise ValueError('Not a folder')
                entries=[]
                for item in sorted(p.iterdir(),key=lambda x:x.name.lower()):
                    if len(entries)>=200:break
                    if item.is_symlink() or (hasattr(item,'is_junction') and item.is_junction()):continue
                    entries.append({'name':item.name,'directory':item.is_dir(),'size':None if item.is_dir() else item.stat().st_size})
                return {'entries':entries,'limit':200}
            if tool=='file.mkdir':
                p.mkdir();return {'created':True,'path':a['path'],'directory':True}
            if tool=='file.info':
                if not p.is_file():raise ValueError('Choose a file')
                stat=p.stat()
                return {'name':p.name,'size':stat.st_size,'fingerprint':self.fingerprint(p),'text_preview':p.suffix.lower() in ('.txt','.md','.json','.csv','.yaml','.yml','.xml','.html','.css','.js','.ts','.py','.log') and stat.st_size<=65536}
            if tool=='file.create':
                kind=a['kind'];data=b''
                expected={'text':'.txt','docx':'.docx','xlsx':'.xlsx','pdf':'.pdf'}
                if kind in expected and p.suffix.lower()!=expected[kind]:raise ValueError('Use '+expected[kind]+' for this file type')
                output=io.BytesIO()
                if kind=='docx':
                    from docx import Document
                    doc=Document();doc.add_paragraph('');doc.save(output);data=output.getvalue()
                elif kind=='xlsx':
                    from openpyxl import Workbook
                    Workbook().save(output);data=output.getvalue()
                elif kind=='pdf':
                    from reportlab.pdfgen import canvas
                    c=canvas.Canvas(output);c.showPage();c.save();data=output.getvalue()
                elif kind=='empty' and p.suffix.lower() in ('.doc','.docx','.xlsx','.xls','.pdf','.png','.jpg','.jpeg','.zip'):
                    raise ValueError('This format needs real file content. Use its supported template or upload an existing file.')
                with p.open('xb') as f:f.write(data)
                return {'created':True,'path':a['path'],'kind':kind}
            if tool=='file.rename':
                if not p.is_file() or self.fingerprint(p)!=a['fingerprint']:raise ValueError('File changed. Open it again.')
                dest=self.path(a['folder'],a['destination'])
                if dest.exists() or not dest.parent.is_dir():raise ValueError('Choose a new name in an existing folder')
                if os.name=='nt':p.rename(dest)
                else:os.link(p,dest);p.unlink()
                return {'renamed':True,'path':a['destination']}
            if tool=='file.read':return self.read(p)
            if tool=='file.write':
                if p==Path(self.grants()[a['folder']]).resolve():raise ValueError('Choose a file name')
                existing=p.exists()
                if existing and (a['version'] is None or self.read(p)['version']!=a['version']):raise ValueError('File changed or overwrite not approved. Read again.')
                if not existing and a['version'] is not None:raise ValueError('File no longer exists')
                if not p.parent.is_dir():raise ValueError('Parent folder must exist')
                data=a['text'].encode('utf-8')
                if len(data)>65536:raise ValueError('Text save limit is 64 KiB')
                if existing:
                    tmp=p.with_name('.pc-assistant-'+secrets.token_hex(8)+'.tmp')
                    try:
                        with tmp.open('xb') as f:f.write(data)
                        if self.read(p)['version']!=a['version']:raise ValueError('File changed during save')
                        os.replace(tmp,p)
                    finally:tmp.unlink(missing_ok=True)
                else:
                    with p.open('xb') as f:f.write(data)
                return {'saved':True,'version':version(data),'path':a['path']}
            if tool=='file.move':
                if self.read(p)['version']!=a['version']:raise ValueError('File changed. Read again.')
                dest=self.path(a['folder'],a['destination'])
                if dest.exists() or not dest.parent.is_dir():raise ValueError('Destination must be a new name in an existing folder')
                # Windows rename refuses overwrite; retain that behavior cross-platform.
                if os.name!='nt':
                    os.link(p,dest);p.unlink()
                else:p.rename(dest)
                return {'moved':True,'path':a['destination']}
        raise ValueError('Unsupported file tool')

def ordinary_window(style,owner):
    # Taskbar-style candidates, not an inventory of notification-area icons.
    return not (style & (0x80|0x08000000)) and (not owner or bool(style & 0x40000))

class WindowsApps:
    def __init__(self):
        self.available=os.name=='nt'
        if not self.available:return
        self.u=ctypes.WinDLL('user32',use_last_error=True)
        self.callback=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        self.u.EnumWindows.argtypes=[self.callback,w.LPARAM]
        self.u.IsWindowVisible.argtypes=[w.HWND]
        self.get_style=self.u.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p)==8 else self.u.GetWindowLongW
        self.get_style.argtypes=[w.HWND,ctypes.c_int]
        self.get_style.restype=ctypes.c_ssize_t
        self.u.GetWindow.argtypes=[w.HWND,w.UINT]
        self.u.GetWindow.restype=w.HWND
        self.u.GetWindowTextLengthW.argtypes=[w.HWND]
        self.u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,ctypes.c_int]
        self.u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
        self.u.ShowWindow.argtypes=[w.HWND,ctypes.c_int]
        self.u.GetForegroundWindow.restype=w.HWND
        self.u.SetForegroundWindow.argtypes=[w.HWND]
        self.u.SetForegroundWindow.restype=w.BOOL
        self.u.IsIconic.argtypes=[w.HWND]
        self.u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
    def windows(self):
        if not self.available:raise ValueError('App tools require Windows')
        rows=[]
        def visit(hwnd,_):
            n=self.u.GetWindowTextLengthW(hwnd)
            if n and self.u.IsWindowVisible(hwnd) and ordinary_window(self.get_style(hwnd,-20),self.u.GetWindow(hwnd,4)):
                text=ctypes.create_unicode_buffer(n+1);self.u.GetWindowTextW(hwnd,text,n+1)
                pid=w.DWORD();self.u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
                rows.append({'handle':int(hwnd),'pid':pid.value,'title':text.value,'minimized':bool(self.u.IsIconic(hwnd))})
            return True
        if not self.u.EnumWindows(self.callback(visit),0):raise ValueError('Windows could not enumerate open windows. Check that the PC session is unlocked.')
        return rows[:100]
    def run(self,tool,a):
        if not self.available:raise ValueError('App tools require Windows')
        if tool=='app.list':return {'windows':self.windows(),'apps':['notepad']}
        if tool=='app.launch':
            executable=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/notepad.exe'
            proc=subprocess.Popen([str(executable)],shell=False)
            return {'launched':True,'pid':proc.pid,'app':'notepad'}
        match=next((x for x in self.windows() if x['handle']==a['handle'] and x['pid']==a['pid'] and x['title']==a['title']),None)
        if not match:raise ValueError('Window changed. Refresh the list and select it again.')
        if tool=='app.close':
            if not a['confirm']:raise ValueError('Confirm closing this selected window')
            if not self.u.PostMessageW(a['handle'],0x10,0,0):raise ValueError('Windows refused the close request')
            return {'close_requested':True,'title':a['title'],'note':'An unsaved-work prompt may keep the window open. Refresh to verify.'}
        if tool=='app.focus':
            if match['minimized']:self.u.ShowWindow(a['handle'],9)
            self.u.SetForegroundWindow(a['handle'])
            if self.u.GetForegroundWindow()!=a['handle']:raise ValueError('Windows blocked foreground activation. Unlock the PC and retry; Windows may restrict focus changes.')
            return {'verified':True,'note':'Selected window is now in front.'}
        self.u.ShowWindow(a['handle'],6 if tool=='app.minimize' else 9)
        minimized=bool(self.u.IsIconic(a['handle']))
        if minimized!=(tool=='app.minimize'):raise ValueError('Window state did not change as requested')
        return {'verified':True,'minimized':minimized,'title':a['title']}

def chrome_executable():
    if os.name!='nt':return None
    candidates=[Path(os.environ.get(key,''))/'Google/Chrome/Application/chrome.exe' for key in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA') if os.environ.get(key)]
    return next((str(p) for p in candidates if p.is_file()),None)

class Browser:
    def __init__(self,root,files,channel='chrome'):
        self.root=Path(root);self.files=files;self.channel=channel;self.visible=None;self.last_error=None;self.lock=asyncio.Lock();self.context=None;self.driver=None;self.page=None;self.tabs={};self.saved_pages=[];self.saved_index=0;self.pending_file=None;self.file_hooks={}
    def pending_info(self):
        item=self.pending_file
        if not item or item['expires']<time.monotonic() or item['page'].is_closed() or item['page'].url!=item['url']:self.pending_file=None;return None
        return {k:item[k] for k in ('token','url')}
    def hook_file(self,page):
        if page in self.file_hooks:return
        def requested(chooser):
            self.pending_file={'token':secrets.token_hex(16),'url':page.url,'page':page,'chooser':chooser,'expires':time.monotonic()+120}
        page.on('filechooser',requested);self.file_hooks[page]=requested
    def disarm_files(self):
        for page,handler in self.file_hooks.items():page.remove_listener('filechooser',handler)
        self.file_hooks={};self.pending_file=None
        if self.context and getattr(self,'new_file_page',None):self.context.remove_listener('page',self.new_file_page)
        self.new_file_page=None
    def remember_pages(self):
        if not self.context:return
        pages=[p for p in self.context.pages if not p.is_closed()]
        self.saved_pages=[p.url for p in pages]
        self.saved_index=pages.index(self.page) if self.page in pages else 0
    async def stop(self):
        self.disarm_files()
        self.remember_pages()
        context,driver=self.context,self.driver
        self.context=None;self.page=None;self.tabs={};self.driver=None
        try:
            if context:await context.close()
        finally:
            if driver:await driver.stop()
    async def run(self,tool,a,authorize=lambda:None):
        async with self.lock:
            authorize()
            if tool=='browser.diagnostics':
                from importlib.metadata import version as package_version,PackageNotFoundError
                try:driver_version=package_version('playwright')
                except PackageNotFoundError:driver_version='Not installed; rerun Setup.ps1'
                return {'chrome_found':bool(chrome_executable()) if os.name=='nt' else None,'chrome_path':chrome_executable(),'playwright':driver_version,'event_loop':type(asyncio.get_running_loop()).__name__,'running':self.context is not None,'mode':'visible' if self.visible else 'background','last_error':self.last_error}
            if tool=='browser.stop':await self.stop();return {'stopped':True}
            if tool=='browser.start':
                if self.context:
                    if self.visible==a['visible']:return {'started':True,'visible':self.visible,'already_running':True}
                    if not a.get('confirm_restart'):raise ValueError('Changing headless mode requires an explicit restart confirmation. Use Minimize/Show to keep tabs alive.')
                    await self.stop()
                try:from playwright.async_api import async_playwright
                except ImportError:raise ValueError('Browser dependency is missing. Stop the server, rerun Setup.ps1, then restart.')
                if self.driver:await self.stop()
                try:self.driver=await async_playwright().start()
                except Exception as e:
                    self.last_error='Browser driver could not start ('+type(e).__name__+'). Stop the server, rerun Setup.ps1 and restart with Start.ps1.'
                    await self.stop();raise ValueError(self.last_error)
                try:
                    executable=chrome_executable() if self.channel=='chrome' else None
                    self.context=await self.driver.chromium.launch_persistent_context(str((self.root/'BrowserProfile').resolve()),channel=None if executable else self.channel,executable_path=executable,headless=not a['visible'],accept_downloads=True,viewport={'width':1280,'height':720})
                except Exception as e:
                    reason=str(e).lower()
                    detail='Chrome was not found. Verify it is installed.' if 'executable' in reason or 'not found' in reason else 'The dedicated profile is in use. Close any assistant Chrome window, then retry.' if 'singleton' in reason or 'in use' in reason else 'Chrome exited during startup. Use Browser diagnostics to check the installation and restart the PC companion.'
                    self.last_error=detail
                    await self.stop();raise ValueError(detail)
                self.visible=a['visible'];self.last_error=None
                current_context=self.context
                def closed(_):
                    if self.context is current_context:self.context=None;self.page=None
                self.context.on('close',closed)
                self.context.set_default_timeout(10000)
                self.page=self.context.pages[0] if self.context.pages else await self.context.new_page()
                warnings=[]
                restored=[]
                for index,url in enumerate(self.saved_pages):
                    if url!='about:blank':
                        try:safe_url(url)
                        except ValueError:continue
                    authorize()
                    page=self.page if not restored else await self.context.new_page()
                    restored.append(page)
                    try:await page.goto(url,wait_until='domcontentloaded',timeout=5000)
                    except Exception:warnings.append('A saved page could not finish loading; retry Go for that tab.')
                    if len(restored)>=8:
                        if len(self.saved_pages)>8:warnings.append('Only the first 8 tabs were reopened.')
                        break
                if restored:self.page=restored[min(self.saved_index,len(restored)-1)]
                if self.visible:await self.page.bring_to_front()
                return {'note':' '.join(warnings) or 'Browser ready. Saved websites reopened; unsaved page state is not preserved.','started':True,'visible':a['visible'],'profile':'dedicated assistant profile'}
            if not self.context:raise ValueError('Start the assistant browser first')
            if tool=='browser.arm_files':
                for page in self.context.pages:self.hook_file(page)
                if not getattr(self,'new_file_page',None):
                    self.new_file_page=self.hook_file;self.context.on('page',self.new_file_page)
                return {'armed':True,'note':'Attachment bridge enabled. Click the website’s file/photo attachment button in assistant Chrome; then choose its source on the phone.'}
            if tool=='browser.disarm_files':
                self.disarm_files();return {'armed':False,'note':'Attachment bridge disabled. PC file dialogs work normally again.'}
            if tool in ('browser.attach_pending','browser.cancel_file'):
                pending=self.pending_info()
                if not pending or not secrets.compare_digest(pending['token'],a['token']):raise ValueError('Attachment request expired or changed. Click the website attachment button again.')
                item=self.pending_file
                if tool=='browser.cancel_file':
                    await item['chooser'].set_files([]);self.pending_file=None;return {'cancelled':True}
                target=self.files.path(a['folder'],a['path'])
                if not target.is_file() or target.stat().st_size>20*1024*1024:raise ValueError('Choose an approved file up to 20 MiB')
                if not await item['chooser'].element.evaluate('(node)=>node.isConnected'):raise ValueError('Attachment field changed. Open it again.')
                authorize()
                await item['chooser'].set_files(str(target));self.pending_file=None
                return {'selected':True,'note':'File attached to the website’s selected input. Check its preview before sending; the website may upload on selection.'}
            if tool in ('browser.minimize','browser.show'):
                if not self.visible:raise ValueError('Headless Chrome has no PC window. Restart in windowed mode to use Minimize/Show.')
                desired='minimized' if tool=='browser.minimize' else 'normal'
                seen=set()
                for page in list(self.context.pages):
                    if page.is_closed():continue
                    authorize()
                    session=await self.context.new_cdp_session(page)
                    try:
                        info=await session.send('Browser.getWindowForTarget')
                        window=info['windowId']
                        if window in seen:continue
                        seen.add(window)
                        await session.send('Browser.setWindowBounds',{'windowId':window,'bounds':{'windowState':desired}})
                        verified=False
                        for attempt in range(5):
                            bounds=await session.send('Browser.getWindowBounds',{'windowId':window})
                            if bounds['bounds']['windowState']==desired:verified=True;break
                            await asyncio.sleep(.1)
                        if not verified:raise ValueError('Chrome did not confirm the requested window state. Tabs remain running; retry.')
                    finally:await session.detach()
                if not seen:raise ValueError('No assistant browser window is available')
                return {'verified':True,'windows':len(seen),'window_state':desired,'note':'Assistant window '+desired+'. Existing tabs stay alive; no restart or reload was requested.'}
            if tool=='browser.new_tab':
                self.page=await self.context.new_page()
                key=secrets.token_hex(8);self.tabs[key]=self.page
                if self.visible:await self.page.bring_to_front()
                return {'created':True,'tab':key,'url':self.page.url,'note':'New blank tab selected. Enter a website and tap Go.'}
            if tool=='browser.tabs':
                self.tabs={key:page for key,page in self.tabs.items() if not page.is_closed()}
                for page in self.context.pages:
                    if page not in self.tabs.values():self.tabs[secrets.token_hex(8)]=page
                return {'tabs':[{'id':key,'url':page.url,'title':await page.title(),'selected':page==self.page} for key,page in self.tabs.items()]}
            if tool in ('browser.select','browser.close_tab'):
                page=self.tabs.get(a['tab'])
                if not page or page.is_closed():raise ValueError('Refresh the browser tab list')
                if tool=='browser.close_tab':
                    if not a['confirm']:raise ValueError('Confirm closing this assistant tab')
                    await page.close();self.tabs.pop(a['tab'],None)
                    if page==self.page:self.page=self.context.pages[0] if self.context.pages else await self.context.new_page()
                    return {'closed':True}
                self.page=page
                if self.visible:await page.bring_to_front()
                return {'selected':True,'url':page.url}
            if not self.page or self.page.is_closed():self.page=self.context.pages[0] if self.context.pages else await self.context.new_page()
            p=self.page
            if tool=='browser.navigate':
                await p.goto(safe_url(a['url']),wait_until='domcontentloaded',timeout=20000)
                return {'url':p.url,'title':await p.title()}
            if tool=='browser.read':return {'url':p.url,'title':await p.title(),'text':(await p.locator('body').inner_text())[:16000]}
            if tool=='browser.screenshot':return {'url':p.url,'image':'data:image/png;base64,'+base64.b64encode(await p.screenshot()).decode()}
            if tool=='browser.buttons':
                buttons=[]
                for button in (await p.get_by_role('button').all())[:80]:
                    if not await button.is_visible():continue
                    name=await button.get_attribute('aria-label') or (await button.inner_text()).strip()
                    if name and len(name)<=300:buttons.append({'name':name,'enabled':await button.is_enabled()})
                return {'url':p.url,'buttons':buttons,'note':'Tap the exact website button below. Unlabelled/ambiguous controls need the mouse.'}
            if tool=='browser.press_button':
                if p.url!=a['url']:raise ValueError('Page changed. Refresh website buttons before continuing.')
                if not a['confirm']:raise ValueError('Confirm pressing this website button')
                button=p.get_by_role('button',name=a['name'],exact=True)
                if await button.count()!=1:raise ValueError('Button label changed or is ambiguous. Refresh buttons or use the mouse.')
                if not await button.is_visible() or not await button.is_enabled():raise ValueError('Website button is not currently available')
                authorize();await button.click()
                return {'clicked':True,'note':'Website button pressed. Refresh to verify its new controls; no recording state was assumed.'}
            locator=p.locator(a['selector'])
            if await locator.count()!=1:raise ValueError('Selector must match exactly one element')
            authorize()
            if tool=='browser.click':await locator.click();return {'clicked':True,'url':p.url,'note':'Click completed; verify the resulting page state.'}
            if tool=='browser.fill':await locator.fill(a['value']);return {'filled':True,'verified':await locator.input_value()==a['value']}
            if tool=='browser.upload':
                target=self.files.path(a['folder'],a['path'])
                if not target.is_file() or target.stat().st_size>20*1024*1024:raise ValueError('Upload requires a granted file up to 20 MiB')
                await locator.set_input_files(str(target));return {'selected':True,'note':'File selected; website submission is a separate action.'}
            if tool=='browser.download':
                target=self.files.path(a['folder'],a['path'])
                if target.exists() or not target.parent.is_dir():raise ValueError('Download destination must be a new filename')
                async with p.expect_download(timeout=20000) as wait:await locator.click()
                download=await wait.value
                source=Path(await asyncio.wait_for(download.path(),timeout=30))
                authorize()
                if source.stat().st_size>20*1024*1024:await download.delete();raise ValueError('Download exceeds 20 MiB')
                # Create exclusively; never overwrite an existing file.
                with self.files.lock:
                    target=self.files.path(a['folder'],a['path'])
                    with source.open('rb') as src,target.open('xb') as dst:
                        while block:=src.read(65536):dst.write(block)
                await download.delete();return {'downloaded':True,'path':a['path'],'bytes':target.stat().st_size}
            raise ValueError('Unsupported browser tool')
