(()=>{
 if(globalThis.__pcAssistantAttachments){globalThis.__pcAssistantAttachments.enable();return}
 let enabled=true,bypass=null,lastGesture=0,overlay=null,current=null,remoteAttachment=false,remoteAttachmentPhone=false,remoteAttachmentUntil=0;
 const api=message=>new Promise((resolve,reject)=>chrome.runtime.sendMessage(message,r=>{if(chrome.runtime.lastError)reject(Error(chrome.runtime.lastError.message));else if(r?.error)reject(Error(r.error));else resolve(r)}));
 const cancel=()=>{if(current?.token)void api({op:'cancel',token:current.token}).catch(()=>{});current=null;overlay?.remove();overlay=null};
 function notice(message){const box=document.createElement('div');box.textContent=message;Object.assign(box.style,{position:'fixed',bottom:'20px',right:'20px',zIndex:'2147483647',background:'#152019',color:'white',padding:'16px',borderRadius:'12px'});document.documentElement.append(box);setTimeout(()=>box.remove(),4000)}
 globalThis.__pcAssistantAttachments={enable(){enabled=true;},toggle(){enabled=!enabled;cancel();notice('Phone attachments '+(enabled?'enabled':'disabled')+' in this tab.')}};
 chrome.runtime.onMessage?.addListener(message=>{if(message.op==='site-disable'){enabled=false;cancel()}});
 document.addEventListener('pointerdown',e=>{if(e.isTrusted)lastGesture=Date.now()},true);
 document.addEventListener('keydown',e=>{if(e.isTrusted)lastGesture=Date.now()},true);
 document.addEventListener('click',e=>{
 const input=e.composedPath().find(node=>node instanceof HTMLInputElement&&node.type==='file');
 if(!enabled||!input||input===bypass||(Date.now()>remoteAttachmentUntil&&!remoteAttachment&&!e.isTrusted&&Date.now()-lastGesture>2000))return;
 e.preventDefault();e.stopImmediatePropagation();chooseInput(input);
 },true);
 document.addEventListener('pc-assistant-filechooser',e=>{const input=e.target;if(!enabled||!(input instanceof HTMLInputElement)||input.type!=='file'||input===bypass)return;e.preventDefault();chooseInput(input)},true);
 function chooseInput(input){cancel();
 const url=location.href,requestedSource=(remoteAttachment||Date.now()<remoteAttachmentUntil)&&!remoteAttachmentPhone?'pc':'phone';overlay=document.createElement('div');const shadow=overlay.attachShadow({mode:'closed'});shadow.innerHTML='<style>:host{all:initial;position:fixed;inset:0;z-index:2147483647;background:#0009;display:grid;place-items:center}section{background:#152019;color:white;font:16px system-ui;padding:24px;border-radius:16px;max-width:440px}button{font:inherit;padding:14px;margin:8px;border:0;border-radius:8px;cursor:pointer}p{overflow-wrap:anywhere}</style><section><h2>Choose attachment source</h2><p>From PC opens the normal Windows picker. From phone sends a request to your paired phone.</p><button id="pc">From PC</button><button id="phone">From phone</button><button id="cancel">Cancel</button><p id="status"></p></section>';
 document.documentElement.append(overlay);
 shadow.getElementById('cancel').onclick=cancel;
 shadow.getElementById('pc').onclick=()=>{cancel();bypass=input;try{if(input.showPicker)input.showPicker();else input.click()}catch(error){notice('PC picker failed: '+error.message)}finally{bypass=null}};
 shadow.getElementById('phone').onclick=async()=>{
 const status=shadow.getElementById('status');if(input.webkitdirectory){status.textContent='Folder selection is supported From PC only.';return}shadow.getElementById('phone').disabled=true;const captured={input,url};current=captured;
 try{const result=await api({op:'create',accept:input.accept,source:requestedSource});if(current!==captured){void api({op:'cancel',token:result.token}).catch(()=>{});return}captured.token=result.token;status.textContent=requestedSource==='pc'?'Choose an approved PC file on your phone.':'On your phone, tap Choose phone file. Selection may upload immediately.';
 const end=Date.now()+115000;
 while(current===captured&&Date.now()<end){
  if(!input.isConnected||location.href!==url)throw Error('Page/input changed. Reopen attachment choices.');
  const state=await api({op:'status',token:result.token});
  if(state.ready){
   if(state.size>20*1024*1024)throw Error('File exceeds 20 MiB');const chunks=[];let offset=0;
   while(offset<state.size){const part=await api({op:'chunk',token:result.token,offset});const bytes=Uint8Array.from(atob(part.data),c=>c.charCodeAt(0));if(!bytes.length)throw Error('Incomplete transfer');chunks.push(bytes);offset+=bytes.length}
   if(current!==captured||!input.isConnected||location.href!==url)throw Error('Attachment target changed');
   const file=new File(chunks,state.name,{type:state.mime||'application/octet-stream'});const transfer=new DataTransfer();transfer.items.add(file);input.files=transfer.files;input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));cancel();notice('Phone file attached. Review the website preview before sending.');return;
  }
  await new Promise(resolve=>setTimeout(resolve,1500));
 }
 if(current===captured)throw Error('Request expired. Choose From phone again.');
 }catch(error){if(current===captured){status.textContent=error.message;shadow.getElementById('phone').disabled=false;if(captured.token)void api({op:'cancel',token:captured.token}).catch(()=>{});current=null}}
 };
 if(remoteAttachment||Date.now()<remoteAttachmentUntil){remoteAttachment=false;remoteAttachmentUntil=0;void shadow.getElementById('phone').onclick()}
 }

 // Keep content values out of snapshots: only explicitly labelled nearby buttons.
 let attachmentNavigationUntil=0;
 let meter={state:'none',generation:0,level:0,available:false,at:0};
 const voiceWaiters=new Map();
 window.addEventListener('message',e=>{
  if(e.source!==window||e.origin!==location.origin)return;const m=e.data;
  if(m?.type==='pc-assistant-voice-meter'&&['none','active','muted','ambiguous'].includes(m.state)&&typeof m.level==='number'&&Number.isFinite(m.level)&&Number.isInteger(m.generation)){meter={state:m.state,generation:m.generation,level:Math.max(0,Math.min(1,m.level)),available:m.available===true,at:Date.now()}}
  if(m?.type==='pc-assistant-voice-result'){const resolve=voiceWaiters.get(m.id);if(resolve){voiceWaiters.delete(m.id);resolve(m)}}
 });
 async function streamAction(kind,token){
  if(!sameTarget(token)||Date.now()-meter.at>2000)throw Error('Microphone status is stale. Reopen the website microphone.');
  const id=crypto.randomUUID();let timer;
  const result=await new Promise(resolve=>{voiceWaiters.set(id,resolve);timer=setTimeout(()=>{voiceWaiters.delete(id);resolve({error:'Website microphone action timed out. Check the PC.'})},2000);window.postMessage({type:'pc-assistant-voice-action',id,kind,generation:meter.generation},location.origin)});
  clearTimeout(timer);if(result.error)throw Error(result.error);
  if(!sameTarget(token))throw Error('Website target changed. Review the original microphone state.');
  return {clicked:false,outcome:'observed',message:result.state==='muted'?'Website microphone muted. Its timer may continue.':'Website microphone unmuted.'};
 }
 let selectedField=null,selectedScope=null,fieldURL='',syncing=false,ack=null,focusVersion=0,activationEpoch=null,eligible=true,discoverUntil=0,resync=false,portalScope=null,voiceIntent='none',activeMenu=null,menuSource='phone',composerAnchor=null;
 const PROTOCOL=2;
 function clearSelection(){selectedField=null;selectedScope=null;fieldURL='';discoverUntil=0;portalScope=null;composerAnchor=null;voiceIntent='none';activeMenu=null;remoteAttachment=false;remoteAttachmentUntil=0;attachmentNavigationUntil=0;focusVersion++;resync=true;}
 function invalidate(){clearSelection();void syncControls()}
 document.addEventListener('visibilitychange',()=>{if(document.hidden)invalidate()},true);
 window.addEventListener('blur',event=>{if(event.target===window||!document.hasFocus())invalidate()},true);
 window.addEventListener('pagehide',invalidate,true);
 window.addEventListener('popstate',invalidate,true);
 window.addEventListener('hashchange',invalidate,true);
 chrome.runtime.onMessage?.addListener(message=>{
  if(message.op==='context-activation'){
   // A selection must belong to the current browser activation.
   if(activationEpoch!==message.epoch){clearSelection();activationEpoch=message.epoch;}
   eligible=message.eligible===true;if(!eligible)clearSelection();void syncControls();
  }
  if(message.op==='site-disable'){window.postMessage({type:'pc-assistant-voice-disable'},location.origin);eligible=false;invalidate()}
 });
 function selectField(field){focusVersion++;selectedField=field;selectedScope=null;fieldURL=location.href;discoverUntil=Date.now()+1200;void syncControls()}
 document.addEventListener('keydown',e=>{if(!e.isTrusted)return;if(e.key==='Escape')attachmentNavigationUntil=0;if(e.key==='Enter'&&Date.now()<attachmentNavigationUntil&&enabled&&eligible&&fieldURL===location.href){remoteAttachment=true;remoteAttachmentPhone=menuSource==='phone';remoteAttachmentUntil=Date.now()+4000}},true);
 let keyboardSelectionUntil=0;
 document.addEventListener('keydown',e=>{if(e.isTrusted&&e.key==='Tab')keyboardSelectionUntil=Date.now()+500},true);

 const identities=new WeakMap();let identity=0;let targets=new Map();
 const editable=el=>el instanceof HTMLElement&&(el.matches('textarea,input:not([type]),input[type="text"],input[type="search"],[contenteditable="true"],[role="textbox"]'));
 document.addEventListener('pointerdown',e=>{if(!enabled||!e.isTrusted)return;const field=e.composedPath().find(editable);if(field&&eligible){selectField(field)}},true);
 document.addEventListener('focusin',e=>{if(enabled&&eligible&&editable(e.target)&&Date.now()<keyboardSelectionUntil&&selectedField!==e.target){selectField(e.target)}},true);
 function visible(el){return el.isConnected&&el.getClientRects().length>0&&getComputedStyle(el).visibility!=='hidden'&&!el.closest('[inert],[aria-hidden="true"]')}

 const adapter=location.hostname==='chatgpt.com'||location.hostname==='chat.openai.com'?'chatgpt':location.hostname==='gemini.google.com'?'gemini':location.hostname==='web.whatsapp.com'?'whatsapp':'generic';
 function nameOf(el){
  const explicit=el.getAttribute('aria-label')||el.getAttribute('title')||el.getAttribute('data-tooltip')||el.querySelector('svg title')?.textContent;
  const labelled=el.getAttribute('aria-labelledby')?.split(/\s+/).map(id=>document.getElementById(id)?.textContent||'').join(' ');
  const copy=el.cloneNode(true);copy.querySelectorAll('kbd,[aria-hidden="true"]').forEach(n=>n.remove());
  return (explicit||labelled||copy.textContent||'').trim().replace(/\s+/g,' ').slice(0,120);
 }
 const usable=el=>visible(el)&&!el.disabled&&el.getAttribute('aria-disabled')!=='true';
 function composerField(){if(selectedField?.isConnected&&visible(selectedField))return selectedField;const fields=[...((selectedScope?.isConnected?selectedScope:composerAnchor)?.querySelectorAll('textarea,input[type="text"],[contenteditable="true"],[role="textbox"]')||[])].filter(visible);return fields.length===1?fields[0]:null}
 function fieldValue(){const field=composerField();return field?('value'in field?field.value:field.textContent||''):''}
 function scopeButtons(){
  if(adapter!=='generic'){
   const panels=[...document.querySelectorAll('[role="dialog"]')].filter(el=>visible(el)&&/^(?:voice|voice conversation|voice mode|dictation|record(?:ing)? voice message)$/i.test(el.getAttribute('aria-label')||''));
   if(panels.length===1)portalScope=panels[0];
  }
  if(portalScope&&!visible(portalScope))portalScope=null;
  return [...new Set([...(selectedScope?.querySelectorAll('button,[role="button"]')||[]),...(portalScope?.querySelectorAll('button,[role="button"]')||[])])].filter(usable);
 }
 function semantic(label,labels){
  if(/stop generating|stop response|stop model|stop playback/i.test(label))return null;
  const recording=labels.some(n=>/cancel (?:dictation|recording)|submit dictation|finish dictation|stop dictation/i.test(n))||(adapter==='chatgpt'&&labels.some(n=>/^cancel$/i.test(n))&&labels.some(n=>/^(submit|confirm|done)$/i.test(n))&&!labels.some(n=>/^(dictate|start dictation|end voice conversation|end call)$/i.test(n)));
  const noteRecording=labels.some(n=>/pause recording|resume recording|stop recording|delete voice message|cancel recording/i.test(n));
  if(adapter==='chatgpt'){
   if(/^(dictate|dictation|microphone|start dictation)$/i.test(label))return 'dictation';
   if(/^(voice mode|start voice(?: mode| conversation)?|use voice(?: mode)?|start a voice conversation|voice conversation|talk with chatgpt)$/i.test(label))return 'voice_call';
   if(/^(end voice|end voice conversation|end call|exit voice|close voice)$/i.test(label))return 'voice_end';
   const calling=labels.some(n=>/^(end voice|end voice conversation|end call|exit voice|close voice)$/i.test(n));
   if(/^(mute|mute microphone)$/i.test(label))return calling?'voice_mute':null;
   if(/^(unmute|unmute microphone)$/i.test(label))return calling?'voice_unmute':null;
   if(!calling&&(/^(submit dictation|finish dictation|stop dictation)$/i.test(label)||((recording||voiceIntent==='dictation')&&/^(stop recording|finish recording)$/i.test(label))||(recording&&/^(submit|send|confirm|done)$/i.test(label))))return 'dictation_finish';
   if(/^(cancel dictation|cancel recording|discard recording)$/i.test(label)||(recording&&/^(cancel|discard)$/i.test(label)))return 'dictation_cancel';
  }
  if(adapter==='gemini'){
   if(/^(use microphone|microphone|microphone input|speech input|start listening)$/i.test(label))return 'speech_input';
   if(/^(stop listening|stop speech input|stop microphone)$/i.test(label))return 'speech_stop';
  }
  if(adapter==='whatsapp'){
   if(/^(voice message|record (?:a )?voice message|microphone|record audio)$/i.test(label))return 'voice_note';
   if(/^(pause recording|pause voice message)$/i.test(label)||(noteRecording&&/^pause$/i.test(label)))return 'voice_note_pause';
   if(/^(resume recording|resume voice message)$/i.test(label)||(noteRecording&&/^resume$/i.test(label)))return 'voice_note_resume';
   if(/^(stop recording|stop voice message)$/i.test(label))return 'voice_note_stop';
   if(/^(delete voice message|cancel recording|discard recording)$/i.test(label)||(noteRecording&&/^(cancel|delete)$/i.test(label)))return 'voice_note_cancel';
   if(noteRecording&&/^(send|send voice message)$/i.test(label))return 'voice_note_send';
  }
  const kind=classify(label);if(adapter==='chatgpt'&&kind==='stop')return null;return kind==='send'&&adapter!=='generic'?'message_send':kind;
 }
 function menuItems(){return activeMenu&&visible(activeMenu)?[...activeMenu.querySelectorAll('[role="menuitem"],[role="menuitemradio"],[role="menuitemcheckbox"],[role="option"],button,a[href]')].filter(usable).filter(el=>{const semantic=el.closest('[role="menuitem"],[role="menuitemradio"],[role="menuitemcheckbox"],[role="option"]');return !semantic||semantic===el}):[]}
 function activateMenuItem(item){const children=[...item.querySelectorAll('button,a[href]')].filter(usable);const target=item.matches('button,a[href]')?item:children.length===1?children[0]:item;target.click()}
 function focusedItem(){const items=menuItems(),id=activeMenu?.getAttribute('aria-activedescendant');return items.find(el=>el===document.activeElement||el.contains(document.activeElement))||items.find(el=>id&&el.id===id)||null}
 function observation(controls){
  const kinds=new Set(controls.map(c=>c.kind));let voice='unknown',mode='none';
  if(kinds.has('voice_end')){voice='call_active';mode='voice_call'}
  else if(kinds.has('dictation_finish')||kinds.has('dictation_cancel')){voice='recording';mode='dictation'}
  else if(kinds.has('voice_note_resume')){voice='paused';mode='voice_note'}
  else if(kinds.has('voice_note_pause')||kinds.has('voice_note_stop')){voice='recording';mode='voice_note'}
  else if(kinds.has('speech_stop')){voice='recording';mode='speech_input'}
  else if(adapter!=='generic'&&[...kinds].some(k=>['dictation','voice_call','voice_note','speech_input'].includes(k))){voice=voiceIntent==='dictation'&&fieldValue().trim()?'transcript_ready':'idle';mode=voiceIntent==='dictation'?'dictation':'none'}
  const fresh=Date.now()-meter.at<2000;
  return {adapter,voice,mode,menu_open:menuItems().length>0,menu_label:focusedItem()?nameOf(focusedItem()):'',...(fresh?{stream_state:meter.state,...(meter.available?{level:meter.level}:{})}:{})};
 }
 function sameTarget(token){return enabled&&eligible&&!document.hidden&&document.hasFocus()&&fieldURL===location.href&&token.url===location.href&&token.epoch===activationEpoch&&token.focus===focusVersion}
 async function waitFor(token,predicate,timeout=1800){
  const end=Date.now()+timeout;let heartbeat=0;
  while(Date.now()<end){
   if(!sameTarget(token))throw Error('Website target changed; no further action was performed.');
   const controls=scan();if(predicate(controls,observation(controls)))return true;
   if(Date.now()-heartbeat>500){heartbeat=Date.now();const response=await api({op:'context',protocol:PROTOCOL,epoch:activationEpoch,controls,ack:null,focus:String(focusVersion),status:controls.length?'ready':'unsupported',observation:observation(controls)});if(response?.accepted===false||response?.activation){clearSelection();throw Error('Browser activation changed; action outcome is unknown.')}}
   await new Promise(resolve=>setTimeout(resolve,80));
  }
  return false;
 }
 function newFileInput(before){
  const scoped=[...(selectedScope?.querySelectorAll('input[type="file"]')||[])].filter(x=>!x.disabled&&!x.webkitdirectory);
  const added=[...document.querySelectorAll('input[type="file"]')].filter(x=>!before.has(x)&&!x.disabled&&!x.webkitdirectory);
  // Existing upload inputs may coexist. Only a unique newly added input takes priority.
  if(added.length)return added.length===1?added[0]:null;return scoped.length===1?scoped[0]:null;
 }
 async function attach(el,action,token){
  menuSource=action.source==='pc'?'pc':'phone';attachmentNavigationUntil=Date.now()+120000;remoteAttachment=true;remoteAttachmentPhone=menuSource==='phone';remoteAttachmentUntil=Date.now()+4000;
  const beforeInputs=new Set(document.querySelectorAll('input[type="file"]')),beforeMenus=new Set([...document.querySelectorAll('[role="menu"],[role="listbox"],[data-radix-menu-content]')].filter(visible));
  const direct=[...(selectedScope?.querySelectorAll('input[type="file"]')||[])].filter(x=>!x.disabled&&!x.webkitdirectory);
  if(direct.length===1){chooseInput(direct[0]);await Promise.resolve();return await waitFor(token,()=>{if(!current)throw Error('Attachment request could not be created. Check the PC status.');return !!current.token},1800)}
  activeMenu=null;el.click();let clickedOption=false,requested=!!current;
  await waitFor(token,()=>{
   if(current){requested=true;return !!current.token}
   if(requested)throw Error('Attachment request failed. Check the PC status before retrying.');
   const id=el.getAttribute('aria-controls');const linked=id?document.getElementById(id):null;
   let menus=[...document.querySelectorAll('[role="menu"],[role="listbox"],[data-radix-menu-content]')].filter(x=>visible(x)&&(!beforeMenus.has(x)||x===linked));
   menus=menus.filter(m=>!menus.some(other=>other!==m&&m.contains(other)));
   const uploadMenus=menus.filter(m=>[...m.querySelectorAll('[role="menuitem"],[role="option"],button')].some(x=>usable(x)&&/^(?:upload files?|add photos?(?: (?:and|&) files?)?|upload from computer|upload from device|attach files?)$/i.test(nameOf(x))));
   const focused=menus.filter(m=>m.contains(document.activeElement));
   if(linked&&visible(linked))activeMenu=linked;
   else if(focused.length===1)activeMenu=focused[0];
   else if(uploadMenus.length===1)activeMenu=uploadMenus[0];
   else if(menus.length===1)activeMenu=menus[0];
   else if(menus.length>1)throw Error('Several menus are open. Native arrow controls remain available; confirm the intended PC menu before Enter.');
   const input=newFileInput(beforeInputs);if(input){requested=true;chooseInput(input);return !!current?.token}
   if(activeMenu&&!clickedOption){
    const options=menuItems().filter(x=>/^(upload files?|add (?:photos?|files?)(?: (?:and|&) files?)?|photos? (?:and|&) files?|attach files?|upload from computer|upload from device)$/i.test(nameOf(x)));
    if(options.length>1)throw Error('Attachment entry is ambiguous. Use the menu controls.');
    if(options.length===1){clickedOption=true;activateMenuItem(options[0])}
   }
   return !!current?.token;
  },2600);
  if(!current&&activeMenu&&visible(activeMenu)){remoteAttachmentUntil=0;remoteAttachment=false;return false}
  return !!current?.token;
 }
 async function menuAction(kind,token){
  const items=menuItems();if(!items.length)throw Error('Attachment menu closed. Reopen it from the selected PC input.');
  const selected=focusedItem();
  if(kind==='menu_up'||kind==='menu_down'){
   const n=items.indexOf(selected),next=n<0?(kind==='menu_up'?items.length-1:0):(n+(kind==='menu_up'?-1:1)+items.length)%items.length;
   const focusTarget=items[next].matches('button,a[href],[tabindex]')?items[next]:items[next].querySelector('button,a[href],[tabindex]');focusTarget?.focus();if(focusedItem()!==items[next])throw Error('This menu does not expose focus. Use the PC keyboard or touchpad.');
   return {clicked:false,outcome:'observed',message:'Selected '+nameOf(items[next])+'. Enter activates this item.'};
  }
  if(kind==='menu_escape'){
   const destination=selected||activeMenu;destination.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true}));
   const closed=await waitFor(token,()=>!activeMenu||!visible(activeMenu),600);return {clicked:true,outcome:closed?'observed':'unknown',message:closed?'Attachment menu closed.':'Escape was attempted. Check the PC menu.'};
  }
  if(!selected)throw Error('No focused menu item. Use Up or Down before Enter.');
  const beforeInputs=new Set(document.querySelectorAll('input[type="file"]'));
  remoteAttachment=true;remoteAttachmentPhone=menuSource==='phone';remoteAttachmentUntil=Date.now()+4000;
  activateMenuItem(selected);let requested=!!current;const ready=await waitFor(token,()=>{if(current){requested=true;return !!current.token}if(requested)throw Error('Attachment request failed. Check the PC status before retrying.');const input=newFileInput(beforeInputs);if(input){requested=true;chooseInput(input);return !!current?.token}return false},1800);
  return {clicked:true,outcome:ready?'observed':'unknown',message:ready?'Attachment source ready on your phone.':'Selected menu item was activated. Check its result on the PC.'};
 }
 function submittedCount(){if(adapter==='chatgpt')return document.querySelectorAll('[data-message-author-role="user"]').length;if(adapter==='whatsapp')return document.querySelectorAll('#main [data-id^="true_"]').length;return -1}
 async function websiteAction(control,el,action,token){
  if(control.kind.startsWith('stream_'))return streamAction(control.kind,token);
  if(control.kind.startsWith('menu_'))return menuAction(control.kind,token);
  if(control.kind==='attachment'){const ready=await attach(el,action,token);return {clicked:true,outcome:ready?'observed':'unknown',message:ready?'Attachment source ready on your phone.':activeMenu?'Use Up, Down, and Enter to activate the focused menu item.':'No attachment input was observed. Use the PC picker.'}}
  const before=observation(scan()),oldText=fieldValue(),oldCount=submittedCount();
  if(['dictation','voice_call','speech_input','voice_note'].includes(control.kind))voiceIntent=control.kind;
  if(['dictation_finish','finish_send'].includes(control.kind))voiceIntent='dictation';
  el.click();
  if(control.kind==='finish_send'){
   const ready=await waitFor(token,(controls,obs)=>obs.voice==='transcript_ready'&&fieldValue().trim()&&fieldValue()!==oldText&&controls.filter(c=>c.kind==='message_send').length===1,12000);
   if(!ready)return {clicked:true,outcome:'unknown',message:'Dictation finish was attempted. Transcription was not ready; no prompt was sent.'};
   const send=scan().find(c=>c.kind==='message_send');const target=send&&targets.get(send.id);if(!target||!sameTarget(token))throw Error('Prompt target changed. No send was performed.');
   target.click();const sent=await waitFor(token,()=>oldCount>=0&&submittedCount()>oldCount&&!fieldValue().trim(),2000);
   return {clicked:true,outcome:sent?'observed':'unknown',message:sent?'Dictation finished and a new user message appeared.':'Prompt send was attempted once. Verify the PC before retrying.'};
  }
  const terminal={dictation:['recording','dictation'],voice_call:['call_active','voice_call'],speech_input:['recording','speech_input'],voice_note:['recording','voice_note'],voice_note_pause:['paused','voice_note'],voice_note_resume:['recording','voice_note']};
  let test=null;
  if(terminal[control.kind])test=(_,obs)=>obs.voice===terminal[control.kind][0]&&obs.mode===terminal[control.kind][1]&&(before.voice!==obs.voice||before.mode!==obs.mode);
  else if(control.kind==='dictation_finish')test=(_,obs)=>obs.voice==='transcript_ready'&&fieldValue().trim()&&fieldValue()!==oldText;
  else if(control.kind==='dictation_cancel')test=(_,obs)=>before.mode==='dictation'&&before.voice==='recording'&&obs.voice==='idle';
  else if(control.kind==='voice_end')test=(_,obs)=>before.voice==='call_active'&&obs.voice==='idle';
  else if(control.kind==='voice_mute'||control.kind==='voice_unmute')test=controls=>controls.some(c=>c.kind===(control.kind==='voice_mute'?'voice_unmute':'voice_mute'));
  else if(control.kind==='message_send'||control.kind==='voice_note_send')test=()=>oldCount>=0&&submittedCount()>oldCount&&(control.kind==='voice_note_send'||!fieldValue().trim());
  else if(control.kind==='speech_stop')test=(_,obs)=>before.mode==='speech_input'&&obs.voice==='idle';
  else if(control.kind==='voice_note_stop')test=controls=>controls.some(c=>c.kind==='voice_note_resume');
  else if(control.kind==='voice_note_cancel')test=(_,obs)=>before.mode==='voice_note'&&obs.voice==='idle';
  if(!test)return {clicked:true,outcome:'attempted',message:'Clicked '+control.label+'. Verify the website state.'};
  const observed=await waitFor(token,test,control.kind==='dictation_finish'?12000:1800);
  return {clicked:true,outcome:observed?'observed':'unknown',message:observed?'Website transition observed: '+control.label+'.':'Action attempted once. Its website outcome is unconfirmed; check the PC.'};
 }
 function classify(label){
  if(/^(cancel|discard|cancel recording|cancel dictation|discard recording)$/i.test(label))return 'cancel';
  if(/\b(pause)\b/i.test(label))return 'pause';
  if(/\b(resume|continue recording)\b/i.test(label))return 'resume';
  if(/\b(stop recording|stop dictation|finish recording|finish dictation|end voice)\b/i.test(label))return 'stop';
  if(/\b(attach|upload|add photos?|add files?|photos? and files?|photos? (?:&|and) videos?|document)\b/i.test(label))return 'attachment';
  if(/\b(microphone|dictate|dictation|voice message|voice clip|record voice|record audio|start recording|voice mode|start voice|use voice|voice conversation|use microphone|microphone input|speech input|talk)\b/i.test(label))return 'microphone';
  if(/^(send|send message|send prompt|submit|submit dictation|submit recording)$/i.test(label))return 'send';
  return null;
 }
 function scan(){
  targets=new Map();
  scopeButtons();
  if(voiceIntent==='dictation'&&!selectedField?.isConnected){const field=composerField();if(field){selectedField=field;selectedScope=field.closest('form')||composerAnchor}}
  if(!enabled||!eligible||document.hidden||!document.hasFocus()||(!selectedField?.isConnected&&!selectedScope?.isConnected&&!portalScope?.isConnected)||fieldURL!==location.href)return [];
  let scope=selectedScope;
  if(selectedField?.isConnected){scope=selectedField.closest(adapter==='whatsapp'?'footer,form':adapter==='gemini'?'form,[data-test-id="input-area"],.input-area-container':'form');if(!scope){scope=selectedField;for(let i=0;i<6&&scope.parentElement&&scope.parentElement!==document.body;i++)scope=scope.parentElement}selectedScope=scope;if(!composerAnchor)composerAnchor=scope?.parentElement}
  if(!scope?.isConnected)scope=portalScope;
  if(!scope?.isConnected)return [];
  const found=[];
  const candidates=scopeButtons(),labels=candidates.map(nameOf);
  for(const el of candidates){
   const label=nameOf(el),kind=semantic(label,labels);if(!kind)continue;
   const prior=identities.get(el);if(!prior||prior.label!==label||prior.kind!==kind)identities.set(el,{label,kind,id:'control-'+(++identity)});
   const id=identities.get(el).id;found.push({id,label,kind});targets.set(id,el);
   if(found.length>=6)break;
  }
  const finish=found.filter(c=>c.kind==='dictation_finish');
  if(adapter==='chatgpt'&&finish.length===1){const id=finish[0].id+'-send';found.push({id,label:'Finish dictation and send prompt',kind:'finish_send'});targets.set(id,targets.get(finish[0].id))}
  if(Date.now()-meter.at<2000&&['active','muted'].includes(meter.state)){const kind=meter.state==='muted'?'stream_resume':'stream_pause',id='stream-control';found.push({id,kind,label:meter.state==='muted'?'Unmute website microphone':'Mute website microphone'});targets.set(id,selectedScope||selectedField)}
  if(activeMenu&&!visible(activeMenu)){activeMenu=null}
  if(!current&&menuItems().length){for(const [key,label] of [['up','Up'],['down','Down'],['enter','Enter'],['escape','Escape']]){const id='menu-'+key;found.push({id,label,kind:'menu_'+key});targets.set(id,activeMenu)}}
  // Ambiguous equal labels are excluded rather than choosing a target.
  return found.filter(c=>{const unique=found.filter(x=>x.label===c.label).length===1;if(!unique)targets.delete(c.id);return unique});
 }
 async function syncControls(){
  if(syncing){resync=true;return}syncing=true;resync=false;
  let sentAck=null,completed=false;
  try{
   if(fieldURL&&fieldURL!==location.href)clearSelection();
   const controls=scan();sentAck=ack;ack=null;
   const focus=enabled&&eligible&&!document.hidden&&document.hasFocus()&&(selectedField?.isConnected||selectedScope?.isConnected||portalScope?.isConnected)&&fieldURL===location.href?String(focusVersion):'0';
   const response=await api({op:'context',protocol:PROTOCOL,epoch:activationEpoch,controls,ack:sentAck,focus,status:focus==='0'?'awaiting_input':controls.length?'ready':Date.now()<discoverUntil?'discovering':'unsupported',observation:focus==='0'?null:observation(controls)});
   completed=true;
   if(response?.activation){const first=activationEpoch===null;if(!first&&activationEpoch!==response.activation.epoch)clearSelection();activationEpoch=response.activation.epoch;eligible=response.activation.eligible===true;if(!eligible)clearSelection();resync=eligible;return;}
   const action=response?.action;
   if(action){
    const fresh=scan();const control=fresh.find(c=>c.id===action.control);const el=targets.get(action.control);
    if(!control||!el||action.epoch!==activationEpoch||action.focus!==String(focusVersion))ack={id:action.id,message:'Control changed or PC tab lost focus. No click was performed.'};
    else{
     try{
      const token={url:fieldURL,epoch:activationEpoch,focus:focusVersion};
      ack={id:action.id,...await websiteAction(control,el,action,token)};remoteAttachment=false;
     }catch(e){remoteAttachment=false;ack={id:action.id,clicked:false,outcome:'unknown',message:e.message||'Website rejected the action. Check the PC control.'}}
    }
   }
  }catch{if(sentAck)ack=sentAck;}finally{syncing=false;if(completed&&(resync||ack))setTimeout(()=>{void syncControls()},0)}
 }
 setInterval(()=>{void syncControls()},250);
 if(typeof MutationObserver!=='undefined'){let scanTimer=null;new MutationObserver(()=>{if(!selectedField&&!selectedScope)return;if(scanTimer!==null)return;scanTimer=setTimeout(()=>{scanTimer=null;void syncControls()},100)}).observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['aria-label','aria-disabled','disabled','aria-hidden','aria-activedescendant','aria-expanded','data-state','tabindex','title']})}
 void syncControls();

 window.addEventListener('pagehide',cancel);
 notice('Phone attachments enabled in this tab. Click a website file/photo button. Click the extension again to disable.');
})();
