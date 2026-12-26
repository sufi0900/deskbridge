import asyncio,json,time,threading,os,tempfile
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUTPUT=Path(tempfile.mkdtemp(prefix='pc-assistant-mobile-'))
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'apps/web/out')))
threading.Thread(target=server.serve_forever,daemon=True).start()
from pathlib import Path
from playwright.async_api import async_playwright
BASE=f'http://127.0.0.1:{server.server_port}'
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.getenv('PC_ASSISTANT_TEST_BROWSER') or None,headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
  page=await browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
  state={'attachments':[],'context':None,'voice':{'recording':False,'paused':False,'seconds':0,'level':0,'error':'','history':[],'drafts':[],'capturing':False}}
  def snapshot():
   return {'website_contexts':[state['context']] if state['context'] else [],'website_context_state':{'protocol':2,'revision':1,'status':state['context'].get('status','ready') if state['context'] else 'awaiting_input','epoch':1,'active_context':state['context']['id'] if state['context'] else None}}
  def publish():
   state['ws'].send(json.dumps({'type':'status','control':{'mine':True,'owner':'Phone'},'at':time.time(),**snapshot()}))
  errors=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  async def api(route):
   path=route.request.url.split('/api/')[1];body=route.request.post_data_json if route.request.method=='POST' else {}
   d={}
   if path=='session':d={'csrf':'test','device_id':'phone','name':'Sufian’s phone'}
   elif path=='tools/state':d={'enabled':True,'folders':[{'id':'workspace','path':'D:/PC-Assistant-Data/Workspace'}],**snapshot(),'extension_pending':state['attachments'],'browser_running':False}
   elif path.startswith('voice/state'):d=state['voice']
   elif path=='voice/devices':d={'devices':[{'id':7,'name':'Virtual Mic for AudioRelay'}]}
   elif path=='extension/press':
    kind=next(c['kind'] for c in state['context']['controls'] if c['id']==body['control']);state['context']['result']={'id':'a1','clicked':True,'kind':kind,'outcome':'observed','message':'Clicked website control. Verify the PC state.'};d={'queued':True,'action_id':'a1'};publish()
   elif path=='extension/cancel':state['attachments']=[x for x in state['attachments'] if x['token']!=body['token']]
   elif path=='voice/control':
    if body['op']=='start':
     state['voice'].update(recording=True,capturing=True,recording_id='copy-A',active_recording_id='copy-A',context_id=body['target']['context'],seconds=12,level=.14,drafts=[{'recording_id':'copy-A','context_id':body['target']['context'],'phase':'capturing','paused':False,'seconds':12,'device':'Virtual Mic for AudioRelay','error':''}])
    if body['op']=='pause':state['voice']['paused']=True
    if body['op']=='stop':state['voice']['recording']=False
    d=state['voice']
   elif path=='tools/run':
    tool=body.get('tool');d={'result':{'entries':[{'name':'Voice-notes','directory':True,'size':None},{'name':'notes.txt','directory':False,'size':250}]} if tool=='file.list' else {'windows':[{'handle':1,'pid':25,'title':'Chrome - ChatGPT','minimized':False}]} if tool=='app.list' else {}}
   await route.fulfill(status=200,content_type='application/json',body=json.dumps(d))
  await page.route('**/api/**',api)
  def websocket(ws):
   state['ws']=ws
   ws.send(json.dumps({'type':'status','control':{'mine':True,'owner':'Phone'},'at':time.time()}))
   def receive(message):
    data=json.loads(message)
    if data['type']=='control.acquire':ws.send(json.dumps({'type':'acquired'}))
    if data['type']=='input':ws.send(json.dumps({'type':'input_ack','seq':data['seq']}))
   ws.on_message(receive)
  await page.route_web_socket('**/api/events',websocket)
  await page.goto(BASE);await page.get_by_role('heading',name='Control your PC',exact=True).first.wait_for();await page.screenshot(path=str(OUTPUT/'control.png'),full_page=True)
  for label in ['Files','Apps','Browser','Media']:
   await page.get_by_role('navigation',name='PC Assistant sections').get_by_role('button',name=label,exact=True).click();await page.wait_for_timeout(180)
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth'),label+' horizontal overflow'
   assert await page.locator('.composer-entry').count()==1
   assert not await page.locator('.composer-entry').is_visible()
   await page.screenshot(path=str(OUTPUT/(label.lower()+'.png')),full_page=True)
  # Exercise automatic composer, keyboard action, and voice action with a mocked transport.
  state['context']={'id':'ctx','focus':'1','epoch':1,'active':True,'origin':'https://chatgpt.com','pending':False,'result':None,'controls':[{'id':'attach','label':'Add files and more','kind':'attachment'},{'id':'dictate','label':'Dictate','kind':'dictation'},{'id':'send','label':'Send prompt','kind':'send'}]}
  controls=state['context']['controls'];state['context'].update(controls=[],status='discovering');publish()
  await page.locator('.composer-loading').wait_for();await page.screenshot(path=str(OUTPUT/'loading.png'))
  state['context'].update(controls=controls,status='ready');publish()
  await page.get_by_role('dialog',name='Website composer').wait_for();await page.screenshot(path=str(OUTPUT/'composer.png'))
  await page.get_by_role('dialog',name='Website composer').get_by_role('button',name='Keyboard',exact=True).click();await page.screenshot(path=str(OUTPUT/'keyboard.png'))
  assert await page.get_by_role('dialog',name='Website composer').get_by_placeholder('Focus a PC text field, then type here.').is_visible()
  assert await page.locator('.essential-keys button').count()==26
  await page.get_by_role('dialog',name='Website composer').get_by_role('button',name='Touchpad',exact=True).click()
  await page.locator('.pad-shell.expanded').wait_for()
  await page.screenshot(path=str(OUTPUT/'touchpad.png'))
  await page.get_by_role('button',name='Exit touchpad',exact=True).click()
  await page.get_by_role('button',name='Add files and more',exact=True).click();await page.get_by_role('group',name='Attachment source').wait_for();await page.screenshot(path=str(OUTPUT/'source.png'))
  await page.get_by_role('group',name='Attachment source').get_by_role('button',name='Cancel',exact=True).click()
  await page.get_by_role('dialog',name='Website composer').get_by_text('Voice settings',exact=True).click();await page.get_by_role('dialog',name='Website composer').get_by_label('PC recording input').select_option('7');await page.get_by_role('dialog',name='Website composer').get_by_text('Voice settings',exact=True).click()
  await page.get_by_role('button',name='Dictate',exact=True).click();await page.get_by_role('heading',name='Listening to the PC input').wait_for();await page.get_by_text('Clicked website control. Verify the PC state.',exact=True).wait_for();await page.screenshot(path=str(OUTPUT/'voice.png'))
  assert await page.locator('.voice-actions button').count()==3
  state['attachments']=[{'token':'global-A','url':'https://chatgpt.com/other-tab','accept':'','source':'phone'}]
  await page.get_by_role('dialog',name='Choose attachment source').wait_for()
  assert await page.locator('.voice-stage').count()==1
  assert state['voice']['capturing']
  await page.screenshot(path=str(OUTPUT/'global-attachment.png'))
  await page.get_by_role('button',name='Cancel request',exact=True).click()
  await page.get_by_role('dialog',name='Choose attachment source').wait_for(state='hidden')
  # Keyboard-sized viewport and narrow phones must retain accessible close controls.
  for width,height in [(320,568),(360,640),(390,360),(760,360)]:
   await page.set_viewport_size({'width':width,'height':height});await page.wait_for_timeout(100)
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth'),f'overflow {width}'
   assert await page.get_by_role('button',name='Close composer').is_visible()
  state['context'].update(focus='2',result=None,controls=[{'id':'menu-up','label':'Up','kind':'menu_up'},{'id':'menu-down','label':'Down','kind':'menu_down'},{'id':'menu-enter','label':'Enter','kind':'menu_enter'},{'id':'menu-escape','label':'Escape','kind':'menu_escape'}],observation={'adapter':'chatgpt','voice':'idle','mode':'none','menu_open':True,'menu_label':'Add photos and files'})
  publish()
  await page.set_viewport_size({'width':390,'height':844})
  await page.get_by_role('group',name='PC attachment menu').wait_for()
  assert await page.get_by_role('group',name='PC attachment menu').get_by_role('button').count()==4
  await page.screenshot(path=str(OUTPUT/'menu.png'))
  state['voice'].update(paused=True,capturing=False,active_recording_id=None)
  state['voice']['drafts'][0].update(paused=True,phase='paused')
  state['context']=None;publish()
  await page.get_by_role('dialog',name='Website composer').wait_for(state='hidden')
  await page.set_viewport_size({'width':390,'height':844})
  await page.get_by_role('navigation',name='PC Assistant sections').get_by_role('button',name='Media',exact=True).click()
  await page.get_by_text('Website draft',exact=True).wait_for()
  await page.get_by_text('Copy paused',exact=True).wait_for()
  assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  await page.screenshot(path=str(OUTPUT/'drafts.png'),full_page=True)
  assert not errors,errors
  print('Mobile browser checks passed: four screens, auto composer, keyboard, source choice, voice actions, four viewport sizes, no runtime errors.')
  print('Rendered fixture screenshots:',OUTPUT)
  await browser.close()
asyncio.run(main())
