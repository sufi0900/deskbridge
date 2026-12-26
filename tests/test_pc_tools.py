import asyncio
import json
import pytest
from fastapi.testclient import TestClient
from companion.app import create_app
from companion.pc_tools import Files,SCHEMAS,safe_url,Browser

def test_file_scope_versions_move_and_links(tmp_path):
    root=tmp_path/'data';root.mkdir();files=Files(root)
    a={'folder':'workspace','path':'notes.txt','text':'first','version':None}
    v=files.run('file.write',a)['version']
    assert files.run('file.read',{'folder':'workspace','path':'notes.txt'})['text']=='first'
    with pytest.raises(ValueError):files.run('file.write',a)
    a.update(text='second',version=v);new=files.run('file.write',a)['version']
    with pytest.raises(ValueError):files.run('file.write',a)
    files.run('file.move',{'folder':'workspace','path':'notes.txt','destination':'renamed.txt','version':new})
    assert files.run('file.list',{'folder':'workspace','path':''})['entries'][0]['name']=='renamed.txt'
    for path in ('../owner.key','C:foo','/etc/passwd','a/../../owner.key','x:stream'):
        with pytest.raises(ValueError):files.path('workspace',path)
    outside=tmp_path/'outside';outside.mkdir();(root/'Workspace'/'escape').symlink_to(outside,target_is_directory=True)
    with pytest.raises(ValueError):files.path('workspace','escape/file.txt')
    with pytest.raises(ValueError):files.grant(root)
    grant=files.grant(outside);assert files.path(grant['id'],'a.txt')==outside/'a.txt'

@pytest.mark.parametrize('url',['file:///C:/owner.key','javascript:alert(1)','https://user:secret@example.com','chrome://settings','ftp://host/file'])
def test_browser_urls(url):
    with pytest.raises(ValueError):safe_url(url)

def test_payload_rejects_shell_and_unknown_fields():
    with pytest.raises(ValueError):SCHEMAS['app.launch'].model_validate({'app':'cmd'})
    with pytest.raises(ValueError):SCHEMAS['browser.navigate'].model_validate({'url':'https://example.com','shell':'cmd'})

def setup_paired(c,root):
    o={'x-owner-key':(root/'owner.key').read_text()};h={'origin':'http://testserver'}
    code=c.post('/owner/code',headers=o).json()['code']
    r=c.post('/api/pair/request',json={'code':code,'name':'My Android phone'},headers=h).json()
    assert c.post('/owner/approve/'+r['request_id'],headers=o).status_code==200
    c.post('/api/pair/claim',json={'receipt':r['receipt']},headers=h)
    csrf=c.get('/api/session').json()['csrf']
    return o,{**h,'x-csrf-token':csrf},r['request_id']

def test_device_permission_csrf_and_audit(tmp_path):
    with TestClient(create_app(tmp_path,['http://testserver'])) as c:
        o,h,did=setup_paired(c,tmp_path)
        payload={'tool':'file.write','payload':{'folder':'workspace','path':'test.txt','text':'private text'}}
        assert c.post('/api/tools/run',json=payload,headers=h).status_code==403
        assert c.post('/owner/tools-on/My%20Android%20phone',headers=o).json()['tools_enabled']
        assert c.post('/api/tools/run',json=payload,headers={'origin':'http://testserver'}).status_code==403
        assert c.post('/api/tools/run',json=payload,headers=h).json()['result']['saved']
        assert c.post('/api/tools/run',json={'tool':'arbitrary.shell','payload':{}},headers=h).status_code==400
        assert c.post('/owner/stop',headers=o).json()['stopped']
        c.post('/owner/tools-off/'+did,headers=o)
        assert c.post('/api/tools/run',json=payload,headers=h).status_code==403
        import sqlite3
        with sqlite3.connect(tmp_path/'state.sqlite3') as db:
            events=[r[0] for r in db.execute('SELECT event FROM audit')]
        assert 'tool_completed:file.write' in events and 'private text' not in str(events)
        assert c.get('/api/session').status_code==200

def test_browser_requires_start_and_scope_before_action(tmp_path):
    files=Files(tmp_path);b=Browser(tmp_path,files)
    async def run():
        with pytest.raises(ValueError):await b.run('browser.read',{})
        def deny():raise PermissionError('revoked')
        with pytest.raises(PermissionError):await b.run('browser.start',{'visible':False},deny)
        assert b.driver is None
    asyncio.run(run())

def test_owner_cli_stop_route(tmp_path,monkeypatch,capsys):
    import runpy,sys
    (tmp_path/'owner.key').write_text('key')
    monkeypatch.setenv('PC_ASSISTANT_DATA',str(tmp_path))
    monkeypatch.setattr(sys,'argv',['cli','stop'])
    class Response:
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def read(self):return b'{"stopped":true}'
    import urllib.request
    def open_(request,timeout):
        assert request.full_url=='http://127.0.0.1:8765/owner/stop'
        assert request.method=='POST'
        return Response()
    monkeypatch.setattr(urllib.request,'urlopen',open_)
    runpy.run_module('companion.cli',run_name='__main__')
    assert 'true' in capsys.readouterr().out

def test_windows_target_staleness_and_confirmation():
    from companion.pc_tools import WindowsApps
    b=WindowsApps.__new__(WindowsApps);b.available=True
    b.windows=lambda:[{'handle':100,'pid':10,'title':'Document','minimized':False}]
    class User:
        def PostMessageW(self,*a):return True
        def ShowWindow(self,handle,mode):self.mode=mode
        def IsIconic(self,handle):return self.mode==6
    b.u=User()
    a={'handle':100,'pid':10,'title':'Document','confirm':False}
    assert b.run('app.minimize',a)['verified']
    with pytest.raises(ValueError):b.run('app.close',a)
    assert b.run('app.close',{**a,'confirm':True})['close_requested']
    with pytest.raises(ValueError):b.run('app.restore',{**a,'title':'Changed'})

def test_granted_root_replaced_by_link(tmp_path):
    data=tmp_path/'data';data.mkdir();files=Files(data)
    external=tmp_path/'external';external.mkdir();grant=files.grant(external)
    external.rmdir();external.symlink_to(tmp_path,target_is_directory=True)
    with pytest.raises(ValueError):files.path(grant['id'],'a.txt')

def test_new_folders_and_real_document_formats(tmp_path):
    from docx import Document
    from openpyxl import load_workbook
    files=Files(tmp_path)
    files.run('file.mkdir',{'folder':'workspace','path':'Projects'})
    for kind,name in [('text','note.txt'),('docx','document.docx'),('xlsx','book.xlsx'),('pdf','page.pdf')]:
        files.run('file.create',{'folder':'workspace','path':'Projects/'+name,'kind':kind})
    Document(files.path('workspace','Projects/document.docx'))
    workbook=load_workbook(files.path('workspace','Projects/book.xlsx'));assert workbook.sheetnames
    assert files.path('workspace','Projects/page.pdf').read_bytes().startswith(b'%PDF')
    info=files.run('file.info',{'folder':'workspace','path':'Projects/document.docx'})
    assert not info['text_preview']
    files.run('file.rename',{'folder':'workspace','path':'Projects/document.docx','destination':'Projects/renamed.docx','fingerprint':info['fingerprint']})
    with pytest.raises(FileExistsError):files.run('file.create',{'folder':'workspace','path':'Projects/note.txt','kind':'text'})
    with pytest.raises(ValueError):files.run('file.create',{'folder':'workspace','path':'fake.doc','kind':'empty'})

def test_binary_transfer_auth_and_preservation(tmp_path):
    with TestClient(create_app(tmp_path,['http://testserver'])) as c:
        o,h,did=setup_paired(c,tmp_path)
        c.post('/owner/tools-on/'+did,headers=o)
        data=b'\x00\x01\xffbinary'
        endpoint='/api/files/upload?folder=workspace&path=asset.bin'
        assert c.post(endpoint,content=data,headers={'origin':'http://testserver'}).status_code==403
        assert c.post(endpoint,content=data,headers=h).json()['uploaded']
        assert c.get('/api/files/download?folder=workspace&path=asset.bin').content==data
        assert c.post(endpoint,content=b'replacement',headers=h).status_code==400
        assert c.get('/api/files/download?folder=workspace&path=../owner.key').status_code==400
        c.post('/owner/tools-off/'+did,headers=o)
        assert c.get('/api/files/download?folder=workspace&path=asset.bin').status_code==403

def test_windows_chrome_user_install_discovery(tmp_path,monkeypatch):
    import companion.pc_tools as module
    chrome=tmp_path/'Google/Chrome/Application/chrome.exe';chrome.parent.mkdir(parents=True);chrome.write_bytes(b'test')
    monkeypatch.setattr(module.os,'name','nt')
    # Patch the Path factory as pathlib chooses a concrete class using os.name.
    from pathlib import PosixPath
    monkeypatch.setattr(module,'Path',PosixPath)
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path))
    assert module.chrome_executable()==str(chrome)

def test_browser_mode_switch_and_existing_session(tmp_path,monkeypatch):
    import companion.pc_tools as module
    import playwright.async_api
    launches=[];closed=[]
    class Page:
        url='about:blank'
        def is_closed(self):return False
        async def goto(self,url,**kw):self.url=url
        async def bring_to_front(self):pass
    class Context:
        pages=[Page()]
        def on(self,event,callback):self.callback=callback
        def set_default_timeout(self,*a):pass
        async def close(self):closed.append(True);self.callback(self)
    class Chromium:
        async def launch_persistent_context(self,*a,**kw):launches.append(kw);return Context()
    class Driver:
        chromium=Chromium()
        async def stop(self):pass
    class Start:
        async def start(self):return Driver()
    monkeypatch.setattr(playwright.async_api,'async_playwright',lambda:Start())
    monkeypatch.setattr(module,'chrome_executable',lambda:'/installed/chrome.exe')
    async def run():
        b=module.Browser(tmp_path,Files(tmp_path))
        assert (await b.run('browser.start',{'visible':False}))['started']
        assert (await b.run('browser.start',{'visible':False}))['already_running']
        assert len(launches)==1
        assert launches[0]['executable_path']=='/installed/chrome.exe'
        b.page.url='https://example.com/saved'
        await b.run('browser.start',{'visible':True,'confirm_restart':True})
        assert b.page.url=='https://example.com/saved'
        assert len(launches)==2 and not launches[1]['headless'] and closed
        b.context.callback(b.context);assert b.context is None
        await b.stop()
    asyncio.run(run())


def test_foreground_verified_and_refusal():
    from companion.pc_tools import WindowsApps
    b=WindowsApps.__new__(WindowsApps);b.available=True
    b.windows=lambda:[{'handle':100,'pid':10,'title':'Document','minimized':False}]
    class User:
        foreground=100
        def SetForegroundWindow(self,handle):return True
        def GetForegroundWindow(self):return self.foreground
    b.u=User()
    a={'handle':100,'pid':10,'title':'Document'}
    assert b.run('app.focus',a)['verified']
    b.u.foreground=200
    with pytest.raises(ValueError,match='blocked foreground'):b.run('app.focus',a)


def test_ordinary_window_classification():
    from companion.pc_tools import ordinary_window
    assert ordinary_window(0,0)
    assert not ordinary_window(0x80,0)
    assert not ordinary_window(0x08000000,0)
    assert not ordinary_window(0,42)
    assert ordinary_window(0x40000,42)

def test_new_browser_tab(tmp_path):
    from companion.pc_tools import Browser
    class Page:
        url='about:blank'
        async def bring_to_front(self):self.front=True
    class Context:
        async def new_page(self):return Page()
    async def run():
        b=Browser(tmp_path,Files(tmp_path));b.context=Context();b.visible=True
        result=await b.run('browser.new_tab',{})
        assert result['created'] and b.tabs[result['tab']] is b.page
        assert b.page.front and b.page.url=='about:blank'
    asyncio.run(run())


def test_minimize_show_preserve_session(tmp_path):
    from companion.pc_tools import Browser
    class Page:
        def is_closed(self):return False
    class Session:
        state='normal'
        detached=False
        async def send(self,method,params=None):
            if method=='Browser.getWindowForTarget':return {'windowId':7}
            if method=='Browser.setWindowBounds':self.state=params['bounds']['windowState'];return {}
            if method=='Browser.getWindowBounds':return {'bounds':{'windowState':self.state}}
            raise AssertionError(method)
        async def detach(self):self.detached=True
    class Context:
        pages=[Page()]
        async def new_cdp_session(self,page):return session
    session=Session()
    async def run():
        b=Browser(tmp_path,Files(tmp_path));b.visible=True;b.context=Context();b.page=b.context.pages[0];b.tabs={'same':b.page}
        context,page=b.context,b.page
        assert (await b.run('browser.minimize',{}))['verified']
        assert session.state=='minimized'
        assert (await b.run('browser.show',{}))['verified']
        assert session.state=='normal' and session.detached
        assert b.context is context and b.page is page and b.tabs['same'] is page
        with pytest.raises(ValueError,match='confirmation'):await b.run('browser.start',{'visible':False})
        assert b.context is context
        b.visible=False
        with pytest.raises(ValueError,match='no PC window'):await b.run('browser.show',{})
    asyncio.run(run())

def test_attachment_bridge_target_and_expiry(tmp_path):
    from companion.pc_tools import Browser
    import time
    class Element:
        async def evaluate(self,expression):return True
    class Chooser:
        element=Element()
        async def set_files(self,path):self.path=path
    class Page:
        url='https://example.com/upload'
        handlers={}
        def is_closed(self):return False
        def on(self,event,callback):self.handlers[event]=callback
        def remove_listener(self,event,callback):self.handlers.pop(event,None)
    class Context:
        pages=[Page()]
        def on(self,event,callback):self.callback=callback
        def remove_listener(self,event,callback):pass
    async def run():
        files=Files(tmp_path);files.path('workspace','photo.png').write_bytes(b'photo')
        b=Browser(tmp_path,files);b.context=Context()
        await b.run('browser.arm_files',{})
        chooser=Chooser();page=b.context.pages[0];page.handlers['filechooser'](chooser)
        token=b.pending_info()['token']
        with pytest.raises(ValueError,match='expired or changed'):await b.run('browser.attach_pending',{'token':'bad','folder':'workspace','path':'photo.png'})
        assert (await b.run('browser.attach_pending',{'token':token,'folder':'workspace','path':'photo.png'}))['selected']
        assert chooser.path==str(files.path('workspace','photo.png')) and b.pending_info() is None
        page.handlers['filechooser'](Chooser());b.pending_file['expires']=time.monotonic()-1
        assert b.pending_info() is None
        page.handlers['filechooser'](Chooser());page.url='https://different.example'
        assert b.pending_info() is None
        await b.run('browser.disarm_files',{});assert not b.file_hooks and not page.handlers
    asyncio.run(run())

def test_website_button_target_validation(tmp_path):
    from companion.pc_tools import Browser
    class Button:
        count_value=1
        clicked=False
        async def count(self):return self.count_value
        async def is_visible(self):return True
        async def is_enabled(self):return True
        async def get_attribute(self,key):return 'Stop dictation'
        async def inner_text(self):return ''
        async def click(self):self.clicked=True
    button=Button()
    class Collection:
        async def all(self):return [button]
    class Page:
        url='https://example.com'
        def is_closed(self):return False
        def get_by_role(self,role,**kw):return button if kw else Collection()
    async def run():
        b=Browser(tmp_path,Files(tmp_path));b.context=object();b.page=Page()
        assert (await b.run('browser.buttons',{}))['buttons'][0]['name']=='Stop dictation'
        a={'name':'Stop dictation','url':b.page.url,'confirm':True}
        assert (await b.run('browser.press_button',a))['clicked']
        with pytest.raises(ValueError,match='Page changed'):await b.run('browser.press_button',{**a,'url':'https://old.example'})
        button.count_value=2
        with pytest.raises(ValueError,match='ambiguous'):await b.run('browser.press_button',a)
    asyncio.run(run())


def test_apk_phone_download_scope_mime_and_limits(tmp_path):
    with TestClient(create_app(tmp_path,['http://testserver'])) as c:
        o,h,did=setup_paired(c,tmp_path)
        folder=tmp_path/'Workspace'
        apk=folder/'phone.APK';apk.write_bytes(b'PK-test-apk')
        url='/api/files/download';params={'folder':'workspace','path':apk.name}
        assert c.get(url,params=params).status_code==403
        c.post('/owner/tools-on/'+did,headers=o)
        response=c.get(url,params=params)
        assert response.status_code==200 and response.content==apk.read_bytes()
        assert response.headers['content-type']=='application/vnd.android.package-archive'
        assert response.headers['cache-control']=='no-store'
        assert 'attachment' in response.headers['content-disposition']
        assert c.get(url,params={'folder':'workspace','path':'../owner.key'}).status_code==400
        with apk.open('wb') as f:f.truncate(21*1024*1024)
        larger=c.get(url,params=params)
        assert larger.status_code==200 and len(larger.content)==21*1024*1024
        with apk.open('wb') as f:f.truncate(256*1024*1024+1)
        assert c.get(url,params=params).status_code==400
        binary=folder/'windows.exe'
        with binary.open('wb') as f:f.truncate(20*1024*1024+1)
        assert c.get(url,params={'folder':'workspace','path':binary.name}).status_code==400
        c.post('/owner/tools-off/'+did,headers=o)
        assert c.get(url,params=params).status_code==403
