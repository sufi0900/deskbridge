"""Optional real-browser acceptance against an isolated local test page."""
import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from companion.pc_tools import Files,Browser

@pytest.mark.skipif(os.getenv('PC_ASSISTANT_BROWSER_TEST')!='1',reason='Set PC_ASSISTANT_BROWSER_TEST=1 after installing test Chromium')
def test_real_browser_tools(tmp_path,monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=='/download':
                self.send_response(200);self.send_header('Content-Disposition','attachment; filename=sample.txt');self.end_headers();self.wfile.write(b'downloaded text');return
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers()
            self.wfile.write(b'''<title>Tool test</title><input id="name"><input id="upload" type="file"><button id="click" onclick="document.querySelector('#result').textContent='clicked'">Click</button><p id="result">ready</p><a id="download" href="/download">Download</a><button id="popup" onclick="window.open('/tab')">New tab</button>''')
        def log_message(self,*a):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    files=Files(tmp_path)
    executable=os.getenv('PC_ASSISTANT_TEST_BROWSER')
    if executable:monkeypatch.setattr('companion.pc_tools.chrome_executable',lambda:executable)
    browser=Browser(tmp_path,files,channel='chrome' if executable else None)
    async def run():
        try:
            assert (await browser.run('browser.start',{'visible':False}))['started']
            r=await browser.run('browser.navigate',{'url':f'http://127.0.0.1:{server.server_port}'})
            assert r['title']=='Tool test'
            assert (await browser.run('browser.fill',{'selector':'#name','value':'Sufian'}))['verified']
            await browser.run('browser.click',{'selector':'#click'})
            assert 'clicked' in (await browser.run('browser.read',{}))['text']
            assert (await browser.run('browser.screenshot',{}))['image'].startswith('data:image/png;base64,')
            with pytest.raises(ValueError):await browser.run('browser.click',{'selector':'button'})
            r=await browser.run('browser.download',{'selector':'#download','folder':'workspace','path':'sample.txt'})
            assert r['downloaded'] and files.read(files.path('workspace','sample.txt'))['text']=='downloaded text'
            with pytest.raises(ValueError):await browser.run('browser.download',{'selector':'#download','folder':'workspace','path':'sample.txt'})
            r=await browser.run('browser.upload',{'selector':'#upload','folder':'workspace','path':'sample.txt'})
            assert r['selected']
            assert await browser.page.locator('#upload').evaluate('(e)=>e.files[0].name')=='sample.txt'
            await browser.run('browser.click',{'selector':'#popup'})
            for _ in range(20):
                tabs=(await browser.run('browser.tabs',{}))['tabs']
                if len(tabs)==2:break
                await asyncio.sleep(.05)
            assert len(tabs)==2
            other=next(t for t in tabs if not t['selected'])
            await browser.run('browser.select',{'tab':other['id'],'confirm':False})
            assert browser.page.url.endswith('/tab')
            await browser.run('browser.close_tab',{'tab':other['id'],'confirm':True})
            assert len((await browser.run('browser.tabs',{}))['tabs'])==1
        finally:await browser.stop()
    try:asyncio.run(run())
    finally:server.shutdown();server.server_close()
