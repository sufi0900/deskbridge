"""Real Chromium microphone meter and mute controls. No recording or archive calls.
Run: PC_ASSISTANT_TEST_CHROMIUM=/path/to/chromium python tests/browser_voice_e2e.py
Uses a fake microphone and local website; no chatbot service is contacted.
"""
import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright

async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.environ.get('PC_ASSISTANT_TEST_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
  page=await browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  await page.route('http://127.0.0.1:8799/**',lambda r:r.fulfill(content_type='text/html',body='<button id="mic">Microphone</button>'))
  await page.add_init_script(path=str(Path('chrome-extension/voice-hook.js').resolve()))
  await page.add_init_script("""window.recorders=0;const Original=window.MediaRecorder;window.MediaRecorder=class extends Original{constructor(...args){super(...args);window.recorders++}};window.meters=[];window.results=[];window.addEventListener('message',e=>{if(e.data?.type==='pc-assistant-voice-meter'){window.meters.push(e.data);if(meters.length>100)meters.shift()}if(e.data?.type==='pc-assistant-voice-result')results.push(e.data)});""")
  await page.goto('http://127.0.0.1:8799/')
  await page.evaluate("()=>{document.querySelector('#mic').onclick=async()=>{window.testStream=await navigator.mediaDevices.getUserMedia({audio:true})}}")
  await page.click('#mic');await page.wait_for_function("meters.some(m=>m.state==='active'&&m.level>0)")
  generation=await page.evaluate('meters.at(-1).generation')
  async def command(kind,identifier,gen=generation):
   await page.evaluate("c=>window.postMessage({type:'pc-assistant-voice-action',...c},location.origin)",{'kind':kind,'id':identifier,'generation':gen})
   await page.wait_for_function('id=>results.some(r=>r.id===id)',arg=identifier)
   return await page.evaluate('id=>results.find(r=>r.id===id)',identifier)
  assert (await command('stream_pause','pause'))['state']=='muted'
  assert not await page.evaluate('testStream.getAudioTracks()[0].enabled')
  await page.wait_for_function("meters.at(-1)?.state==='muted'&&meters.at(-1)?.level===0")
  assert (await command('stream_resume','resume'))['state']=='active'
  assert await page.evaluate('testStream.getAudioTracks()[0].enabled')
  assert 'error' in await command('stream_pause','stale',generation-1)
  assert await page.evaluate('testStream.getAudioTracks()[0].enabled')
  assert await page.evaluate('recorders')==0
  assert not errors,errors
  print('Chromium website voice passed: measured levels, mute/pause, unmute/resume, stale generation rejection, and zero MediaRecorder instances.')
  await browser.close()

if __name__=='__main__':asyncio.run(main())
