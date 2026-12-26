const fs=require('fs'),path=require('path'),assert=require('assert'),{JSDOM}=require('../apps/web/node_modules/jsdom');
const source=fs.readFileSync(path.join(__dirname,'../chrome-extension/content.js'),'utf8');
async function fixture(host,html,createError=false){
 const dom=new JSDOM(html,{url:'https://'+host+'/chat',runScripts:'outside-only',pretendToBeVisual:true}),w=dom.window,reports=[],ticks=[],messages=[];let queued=null,keyHandler,serial=0;
 w.document.hasFocus=()=>true;w.HTMLElement.prototype.getClientRects=function(){return this.hidden||this.style.display==='none'?[]:[{}]};w.setInterval=fn=>{ticks.push(fn);return 1};
 const add=w.document.addEventListener.bind(w.document);w.document.addEventListener=(type,fn,...args)=>{if(type==='keydown')keyHandler=fn;return add(type,fn,...args)};
 w.chrome={runtime:{onMessage:{addListener(fn){messages.push(fn)}},sendMessage(m,cb){reports.push(m);if(m.op==='context'){const action=queued;queued=null;cb(m.epoch===null?{protocol:2,activation:{epoch:1,eligible:true}}:{protocol:2,accepted:true,action})}else if(m.op==='create')cb(createError?{error:'synthetic create failure'}:{token:'token'});else cb({ready:false})}}};
 w.eval(source);await wait(()=>reports.some(m=>m.epoch===1));keyHandler({isTrusted:true,key:'Tab'});w.document.querySelector('textarea').dispatchEvent(new w.FocusEvent('focusin',{bubbles:true}));await wait(()=>reports.some(m=>m.controls?.length));
 function latest(){return reports.filter(m=>m.op==='context').at(-1)}
 async function run(kind,extra={}){ticks[0]();await delay(10);const snap=latest(),control=snap.controls.find(c=>c.kind===kind);assert(control,'Missing '+kind+' in '+JSON.stringify(snap.controls));const id='action-'+(++serial);queued={id,control:control.id,focus:snap.focus,epoch:1,...extra};ticks[0]();await wait(()=>reports.some(m=>m.ack?.id===id),15000);return reports.find(m=>m.ack?.id===id).ack}
 return {dom,w,reports,ticks,messages,latest,run,close:()=>dom.window.close()};
}
const delay=ms=>new Promise(r=>setTimeout(r,ms));async function wait(test,timeout=3000){const end=Date.now()+timeout;while(!test()){if(Date.now()>end)throw Error('Fixture timed out');await delay(10)}}
async function dictation(cancelDuringFinish=false,replaceComposer=false){
 const f=await fixture('chatgpt.com','<form><textarea></textarea><button type="button" aria-label="Dictate"></button><button type="button" aria-label="Voice mode"></button><button type="button" aria-label="Stop generating"></button></form>'),{w}=f;let sent=0;
 assert(!f.latest().controls.some(c=>c.label==='Stop generating'));assert(f.latest().controls.some(c=>c.kind==='voice_call'));
 let field=w.document.querySelector('textarea'),form=field.parentElement;
 w.document.querySelector('[aria-label="Dictate"]').onclick=()=>{field.hidden=true;const panel=w.document.createElement('section');panel.setAttribute('role','dialog');panel.setAttribute('aria-label','Dictation');panel.innerHTML='<button type="button" aria-label="Cancel dictation"></button><button type="button" aria-label="Submit dictation"></button>';w.document.body.append(panel);panel.querySelector('[aria-label="Submit dictation"]').onclick=()=>{if(cancelDuringFinish)w.setTimeout(()=>w.dispatchEvent(new w.Event('blur')),10);w.setTimeout(()=>{panel.remove();if(replaceComposer){form.remove();form=w.document.createElement('form');field=w.document.createElement('textarea');form.append(field);const mic=w.document.createElement('button');mic.type='button';mic.setAttribute('aria-label','Dictate');form.append(mic);w.document.body.append(form)}field.hidden=false;field.value='Private dictated words';const send=w.document.createElement('button');send.type='button';send.setAttribute('aria-label','Send message');send.onclick=()=>{sent++;field.value='';const user=w.document.createElement('section');user.setAttribute('data-message-author-role','user');w.document.body.append(user)};form.append(send)},120)}};
 const start=await f.run('dictation');assert.equal(start.outcome,'observed');assert.equal(f.latest().observation.mode,'dictation');
 const finish=await f.run('finish_send');assert.equal(sent,cancelDuringFinish?0:1);assert.equal(finish.outcome,cancelDuringFinish?'unknown':'observed');
 assert(!JSON.stringify(f.reports).includes('Private dictated words'),'Snapshots must exclude transcript values');f.close();
}
async function voiceCall(){
 const f=await fixture('chatgpt.com','<form><textarea></textarea><button type="button" aria-label="Voice mode"></button></form>'),{w}=f;
 w.document.querySelector('button').onclick=()=>{const dialog=w.document.createElement('div');dialog.setAttribute('role','dialog');dialog.setAttribute('aria-label','Voice conversation');dialog.innerHTML='<button type="button" aria-label="End voice conversation"></button><button type="button" aria-label="Stop recording"></button><button type="button" aria-label="Mute microphone"></button>';dialog.lastElementChild.onclick=()=>dialog.lastElementChild.setAttribute('aria-label','Unmute microphone');dialog.firstElementChild.onclick=()=>dialog.remove();w.document.body.append(dialog)};
 assert.equal((await f.run('voice_call')).outcome,'observed');assert(!f.latest().controls.some(c=>c.kind==='finish_send'));
 assert.equal((await f.run('voice_mute')).outcome,'observed');assert.equal((await f.run('voice_end')).outcome,'observed');f.close();
}
async function otherSites(){
 for(const [host,start,label,pause,resume] of [['gemini.google.com','speech_input','Use microphone','Stop listening',null],['web.whatsapp.com','voice_note','Voice message','Pause recording','Resume recording']]){
  const f=await fixture(host,`<footer><form><textarea></textarea><button type="button" aria-label="${label}"></button><button type="button" aria-label="Stop response"></button></form></footer>`),{w}=f,button=w.document.querySelector('button');
  button.onclick=()=>{button.setAttribute('aria-label',pause);button.onclick=()=>{button.setAttribute('aria-label',resume||label);button.onclick=()=>button.setAttribute('aria-label',pause)}};
  assert(!f.latest().controls.some(c=>c.label==='Stop response'));assert.equal((await f.run(start)).outcome,'observed');
  assert.equal((await f.run(resume?'voice_note_pause':'speech_stop')).outcome,'observed');if(resume)assert.equal((await f.run('voice_note_resume')).outcome,'observed');f.close();
 }
}
async function attachments(ambiguous=false,sourceChoice='phone',escapeOnly=false,existingInputs=false){
 const f=await fixture('chatgpt.com','<form><textarea></textarea>'+(existingInputs?'<input type="file" hidden><input type="file" hidden>':'')+'<button type="button" aria-label="Add files and more" aria-controls="menu"></button></form>'),{w}=f;let clicks=0;
 w.document.querySelector('button').onclick=()=>w.setTimeout(()=>{const menu=w.document.createElement('div');menu.id='menu';menu.setAttribute('role','menu');menu.addEventListener('keydown',e=>{if(e.key==='Escape')menu.remove()});menu.innerHTML=ambiguous?'<button type="button" role="menuitem">Add photos and files</button><button type="button" role="menuitem">Upload files</button>':'<button type="button" role="menuitem" aria-label="Add photos and files">Add photos and files <kbd>Ctrl U</kbd></button>';for(const item of menu.children)item.onclick=()=>{clicks++;w.setTimeout(()=>{const input=w.document.createElement('input');input.type='file';input.hidden=true;w.document.body.append(input)},200)};w.document.body.append(menu)},100);
 const ack=await f.run('attachment',{source:sourceChoice});
 if(escapeOnly){await f.run('menu_down');assert.equal((await f.run('menu_escape')).outcome,'observed');assert.equal(clicks,0);f.close();return}
 if(ambiguous){assert.equal(ack.outcome,'unknown');assert.equal(clicks,0);assert.equal((await f.run('menu_enter')).outcome,'unknown');assert.equal(clicks,0);await f.run('menu_down');await f.run('menu_down');assert.equal(f.latest().observation.menu_label,'Upload files');assert.equal((await f.run('menu_enter')).outcome,'observed')}
 else assert.equal(ack.outcome,'observed');
 assert.equal(clicks,1,'Attachment option must never be clicked repeatedly');assert.equal(f.reports.find(m=>m.op==='create').source,sourceChoice);f.close();
}
async function pcStartedDictation(){
 const f=await fixture('chatgpt.com','<form><textarea></textarea><button type="button" aria-label="Cancel dictation"></button><button type="button" aria-label="Submit dictation"></button></form>'),{w}=f;let sent=0;
 w.document.querySelector('[aria-label="Submit dictation"]').onclick=()=>{const form=w.document.querySelector('form');form.querySelectorAll('button').forEach(b=>b.remove());form.insertAdjacentHTML('beforeend','<button type="button" aria-label="Dictate"></button><button type="button" aria-label="Send message"></button>');form.querySelector('textarea').value='Started on PC';form.lastElementChild.onclick=()=>{sent++;form.querySelector('textarea').value='';const message=w.document.createElement('article');message.setAttribute('data-message-author-role','user');w.document.body.append(message)}};
 assert.equal((await f.run('finish_send')).outcome,'observed');assert.equal(sent,1);f.close();
}
async function failedAttachmentRequest(){const f=await fixture('chatgpt.com','<form><textarea></textarea><input hidden type="file"><button type="button" aria-label="Add files and more"></button></form>',true);const ack=await f.run('attachment',{source:'phone'});assert.equal(ack.outcome,'unknown');assert.equal(f.reports.filter(m=>m.op==='create').length,1);f.close()}
async function unconfirmedStart(){const f=await fixture('chatgpt.com','<form><textarea></textarea><button type="button" aria-label="Dictate"></button></form>');let clicks=0;f.w.document.querySelector('button').onclick=()=>clicks++;const ack=await f.run('dictation');assert.equal(ack.outcome,'unknown');assert.equal(clicks,1);f.close()}
async function genericDictationButtons(){
 const f=await fixture('chatgpt.com','<form><textarea></textarea><button type="button" aria-label="Cancel"></button><button type="button" aria-label="Submit"></button></form>');
 assert(f.latest().controls.some(c=>c.kind==='dictation_finish'));assert(f.latest().controls.some(c=>c.kind==='dictation_cancel'));assert.equal(f.latest().observation.voice,'recording');assert(f.latest().controls.some(c=>c.kind==='finish_send'));f.close();
}
async function nestedAttachmentMenus(){
 const f=await fixture('gemini.google.com','<form><textarea></textarea><button type="button" aria-label="Upload files"></button></form>'),{w}=f;let clicks=0;
 w.document.querySelector('button').onclick=()=>{const irrelevant=w.document.createElement('div');irrelevant.setAttribute('role','menu');irrelevant.innerHTML='<button role="menuitem">Settings</button>';w.document.body.append(irrelevant);const outer=w.document.createElement('div');outer.setAttribute('role','menu');outer.innerHTML='<div role="menu"><div role="menuitem" tabindex="-1"><button type="button">Upload from computer</button></div></div>';outer.querySelector('button').onclick=()=>{clicks++;const input=w.document.createElement('input');input.type='file';input.hidden=true;w.document.body.append(input)};w.document.body.append(outer)};
 assert.equal((await f.run('attachment',{source:'phone'})).outcome,'observed');assert.equal(clicks,1);assert.equal(f.reports.find(m=>m.op==='create').source,'phone');f.close();
}
(async()=>{await nestedAttachmentMenus();await genericDictationButtons();await failedAttachmentRequest();await unconfirmedStart();await pcStartedDictation();await dictation();await dictation(false,true);await dictation(true);await voiceCall();await otherSites();await attachments(false,'phone');await attachments(false,'pc');await attachments(true);await attachments(true,'phone',true);await attachments(true,'phone',false,true);console.log('Website adapters passed: dictation versus calls, guarded finish/send, target loss, Gemini speech, WhatsApp pause/resume, delayed portals/inputs, ambiguous menu focus and exact activation.');})().catch(e=>{console.error(e);process.exitCode=1});
