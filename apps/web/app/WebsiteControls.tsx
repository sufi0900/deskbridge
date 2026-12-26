'use client';
import {useEffect,useRef,useState} from 'react';
import Remote from './Remote';
import Icon,{IconName} from './Icon';
type Control={id:string;label:string;kind:string};
type Observation={adapter:string;voice:string;mode:string;menu_open:boolean;menu_label:string;level?:number;stream_state?:string};
const starts=new Set(['microphone','dictation','voice_call','speech_input','voice_note']);
const finishes=new Set(['send','stop','dictation_finish','finish_send','voice_note_send','message_send','voice_end','speech_stop']);
const pauses=new Set(['pause','voice_note_pause','voice_mute']);
const resumes=new Set(['resume','voice_note_resume','voice_unmute']);
const cancels=new Set(['cancel','dictation_cancel','voice_note_cancel']);
type Context={focus:string;epoch:number;active:boolean;id:string;origin:string;controls:Control[];observation?:Observation|null;pending:boolean;result:{id?:string;clicked?:boolean;kind?:string;outcome?:string;message:string}|null};
export type WebsiteSnapshot={website_contexts:Context[];website_context_state:{protocol:number;revision:number;status:string;epoch:number;active_context:string|null}};
export default function WebsiteControls({csrf,remote,onOpenChange,snapshot}:{csrf:string;remote:React.ComponentProps<typeof Remote>;onOpenChange?:(open:boolean)=>void;snapshot?:WebsiteSnapshot|null}){
 const [contextState,setContextState]=useState<WebsiteSnapshot['website_context_state']>({protocol:2,revision:0,status:'disconnected',epoch:0,active_context:null});
 const [contexts,setContexts]=useState<Context[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(''),[open,setOpen]=useState(false),[voiceView,setVoiceView]=useState(false),[stale,setStale]=useState(false),[websiteMessage,setWebsiteMessage]=useState('');
 const [sourceChoice,setSourceChoice]=useState<{context:Context;control:Control}|null>(null),[attachmentNavigation,setAttachmentNavigation]=useState(false),[nativeNavigation,setNativeNavigation]=useState(false);
 const lastFocus=useRef(''),close=useRef<HTMLButtonElement>(null),dialog=useRef<HTMLElement>(null),remoteLatest=useRef(remote);
 const waiting=useRef<{id:string;context:string;kind:string;at:number;identity:string}|null>(null),handled=useRef('');
 const pendingNative=useRef<{key:string;identity:string;target:{context:string;focus:string;epoch:number}}|null>(null);
 remoteLatest.current=remote;
 const active=contexts.filter(c=>c.active&&c.focus!=='0'),current=active.find(c=>c.id===contextState.active_context);
 const currentIdentity=current?current.id+':'+current.epoch+':'+current.focus:'';
 const targetLatest=useRef(currentIdentity);targetLatest.current=currentIdentity;
 useEffect(()=>{onOpenChange?.(open);return()=>onOpenChange?.(false)},[open,onOpenChange]);
 useEffect(()=>{dialog.current?.querySelector<HTMLElement>('.composer-body')?.scrollTo?.(0,0)},[voiceView]);
 function applySnapshot(d:WebsiteSnapshot){setContexts(d.website_contexts||[]);setContextState(d.website_context_state);setStale(false)}
 useEffect(()=>{if(snapshot)applySnapshot(snapshot)},[snapshot]);
 useEffect(()=>{if(!remote.connected){setStale(true);setOpen(false);setVoiceView(false);pendingNative.current=null}},[remote.connected]);
 function dismiss(){remoteLatest.current.send('control.release');setOpen(false);setSourceChoice(null);pendingNative.current=null}
 useEffect(()=>{
  if(!open)return;
  const prior=document.body.style.overflow,focused=document.activeElement as HTMLElement|null;
  document.body.style.overflow='hidden';
  const siblings=Array.from(dialog.current?.parentElement?.children||[]).filter((el):el is HTMLElement=>el instanceof HTMLElement&&el!==dialog.current).map(el=>({el,inert:el.inert}));
  siblings.forEach(({el})=>{el.inert=true});close.current?.focus();const viewport=window.visualViewport;
  function resize(){if(dialog.current&&viewport){dialog.current.style.height=viewport.height+'px';dialog.current.style.top=viewport.offsetTop+'px'}}
  resize();viewport?.addEventListener('resize',resize);viewport?.addEventListener('scroll',resize);
  function key(e:KeyboardEvent){
   if(document.querySelector('[data-attachment-modal]'))return;
   if(e.key==='Escape'&&!document.querySelector('.pad-shell.expanded')){e.preventDefault();dismiss()}
   if(e.key==='Tab'){
    const items=Array.from(dialog.current?.querySelectorAll<HTMLElement>('button:not(:disabled),textarea:not(:disabled),select:not(:disabled),input:not(:disabled),a[href],summary')||[]).filter(el=>el.getClientRects().length>0);
    const first=items[0],last=items[items.length-1];
    if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus()}
    else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus()}
   }
  }
  window.addEventListener('keydown',key);
  return()=>{document.body.style.overflow=prior;siblings.forEach(({el,inert})=>{el.inert=inert});window.removeEventListener('keydown',key);viewport?.removeEventListener('resize',resize);viewport?.removeEventListener('scroll',resize);if(focused?.isConnected)focused.focus()}
 },[open]);
 useEffect(()=>{
  pendingNative.current=null;
  if(!current){if(open)remoteLatest.current.send('control.release');setOpen(false);setVoiceView(false);setSourceChoice(null);return}
  if(currentIdentity!==lastFocus.current){if(lastFocus.current)remoteLatest.current.send('control.release');lastFocus.current=currentIdentity;setOpen(true);setVoiceView(false);setSourceChoice(null);setAttachmentNavigation(false);setNativeNavigation(false);setError('');setWebsiteMessage('')}
 },[currentIdentity]);
 useEffect(()=>{
  let gone=false,fetching=false;const abort=new AbortController();
  async function poll(){if(fetching||document.hidden)return;fetching=true;try{
   const r=await fetch('/api/tools/state',{cache:'no-store',signal:abort.signal}),d=await r.json();
   if(!r.ok)throw Error(d.detail);
   if(!gone&&!snapshot){if(d.website_context_state?.protocol!==2)throw Error('Reload the extension and dashboard.');applySnapshot(d)}
  }catch{if(!gone)setStale(true)}finally{fetching=false}}
  void poll();const timer=setInterval(poll,snapshot?10000:800);return()=>{gone=true;abort.abort();clearInterval(timer)}
 },[csrf,!!snapshot]);
 useEffect(()=>{const obs=current?.observation;if(obs&&(['recording','paused','call_active'].includes(obs.voice)||['active','muted'].includes(obs.stream_state||'')))setVoiceView(true)},[currentIdentity,current?.observation?.voice,current?.observation?.stream_state]);
 useEffect(()=>{
  const w=waiting.current;if(!w)return;const c=contexts.find(c=>c.id===w.context);
  if(c?.result&&c.result.id===w.id&&handled.current!==w.id){
   handled.current=w.id;waiting.current=null;
   if(targetLatest.current!==w.identity)return;
   const isAttachment=w.kind==='attachment'||w.kind.startsWith('menu_');
   setWebsiteMessage(c.result.message);
   if(!isAttachment&&c.result.outcome!=='observed'&&c.result.outcome!=='attempted')setError(c.result.message);
   if(c.result.outcome==='observed'&&(finishes.has(w.kind)||cancels.has(w.kind)))setVoiceView(false);
  }else if(Date.now()-w.at>(['finish_send','dictation_finish'].includes(w.kind)?22000:10000)){
   waiting.current=null;if(targetLatest.current===w.identity)setError('The website action could not be confirmed. Check the PC before retrying.');
  }
 },[contexts]);
 useEffect(()=>{
  const p=pendingNative.current;if(!p)return;
  if(p.identity!==currentIdentity||!remote.connected||stale){pendingNative.current=null;return}
  if(remote.mine){pendingNative.current=null;remote.send('input',{op:'key',key:p.key,target:p.target})}
  else if(remote.owner){pendingNative.current=null;setError('Another device controls the desktop. Release it before using attachment keys.')}
 },[remote.mine,remote.owner,currentIdentity,remote.connected,stale]);
 async function press(context:Context,c:Control,source?:'phone'|'pc'){
  if(c.kind==='attachment')setAttachmentNavigation(true);
  if(c.kind==='attachment'&&!source){setSourceChoice({context,control:c});return false}
  if((finishes.has(c.kind)||cancels.has(c.kind)||c.kind==='menu_enter')&&!window.confirm('Click “'+c.label+'” on '+context.origin+'?'))return false;
  const identity=context.id+':'+context.epoch+':'+context.focus;
  if(targetLatest.current!==identity){setError('Website target changed. Click the PC input again.');return false}
  setSourceChoice(null);setBusy(true);setError('');
  if(starts.has(c.kind))setVoiceView(true);
  try{
   const r=await fetch('/api/extension/press',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({context:context.id,control:c.id,epoch:context.epoch,focus:context.focus,...(source?{source}:{})})});
   const d=await r.json();if(!r.ok)throw Error(d.detail);
   waiting.current={id:d.action_id,context:context.id,kind:c.kind,at:Date.now(),identity};
   setContexts(old=>old.map(x=>x.id===context.id&&x.result?.id!==d.action_id?{...x,pending:true,result:null}:x));
   if(targetLatest.current===identity)setWebsiteMessage('Waiting for the PC website…');return true;
  }catch(e){if(targetLatest.current===identity)setError((e as Error).message);return false}finally{setBusy(false)}
 }
 function nativeKey(key:string){
  if(!current||pendingNative.current)return;
  if(key==='Enter'&&!window.confirm('Confirm the intended attachment menu is open on the PC. Enter can submit text when no menu is open.'))return;
  const target={context:current.id,focus:current.focus,epoch:current.epoch};setError('');
  if(remote.mine){remote.send('input',{op:'key',key,target});return}
  if(remote.owner){setError('Another device controls the desktop.');return}
  pendingNative.current={key,identity:currentIdentity,target};
  if(!remote.send('control.acquire')){pendingNative.current=null;setError('Could not acquire control. Reconnect and retry.')}
  else setWebsiteMessage('Taking desktop control for attachment navigation…');
 }
 const controls=current?.controls||[],menuControls=controls.filter(c=>c.kind.startsWith('menu_')),websiteControls=controls.filter(c=>!c.kind.startsWith('menu_')&&!c.kind.startsWith('stream_'));
 const obs=current?.observation,paused=obs?.voice==='paused'||obs?.stream_state==='muted';
 const recording=!paused&&(obs?.voice==='recording'||obs?.voice==='call_active'||obs?.stream_state==='active');
 const pause=controls.find(c=>(paused?resumes:pauses).has(c.kind))||controls.find(c=>c.kind===(paused?'stream_resume':'stream_pause'));
 const cancel=controls.find(c=>cancels.has(c.kind));
 const finish=controls.find(c=>c.kind==='finish_send')||controls.find(c=>c.kind==='voice_note_send')||controls.find(c=>c.kind==='dictation_finish')||controls.find(c=>c.kind==='voice_end')||controls.find(c=>c.kind==='speech_stop')||controls.find(c=>c.kind==='message_send'||c.kind==='send'||c.kind==='stop');
 const finishOnly=controls.find(c=>c.kind==='dictation_finish');
 const blocked=busy||stale||!remote.connected||contextState.status==='discovering'||!!current?.pending;
 const icon=(c:Control):IconName=>c.kind==='attachment'?'plus':starts.has(c.kind)?(c.kind==='voice_call'?'voice':'mic'):cancels.has(c.kind)?'close':pauses.has(c.kind)?'pause':resumes.has(c.kind)?'play':c.kind==='voice_end'?'stop':finishes.has(c.kind)?'send':'check';
 return <section ref={dialog} className={open?'composer-sheet':'composer-entry'} role={open?'dialog':undefined} aria-modal={open||undefined} aria-label="Website composer" hidden={!open&&!active.length}>
 <div className="composer-heading"><div className="composer-site"><span className="site-mark"><Icon name="browser"/></span><div><strong>{current?new URL(current.origin).hostname:'Website composer'}</strong><small>Connected to your PC input</small></div></div>{open?<button className="icon-button secondary" ref={close} title="Close composer" aria-label="Close composer" onClick={dismiss}><Icon name="close"/></button>:<button className="secondary" disabled={!active.length} onClick={()=>setOpen(true)}>Open composer</button>}</div>
 {open&&<div className="composer-body">
 {contextState.status==='discovering'&&<p className="composer-loading" role="status"><span aria-hidden="true"/>Finding website controls…</p>}
 {stale&&<p className="error" role="status">Website status is unavailable. Reconnect before using actions.</p>}
 {voiceView?<div className="voice-stage"><span className="eyebrow">WEBSITE VOICE</span>
 <div className={'voice-orb '+(recording?'recording':'')} style={{'--voice-level':recording?Math.min(1,(obs?.level||0)*6):0} as React.CSSProperties}><Icon name="mic" size={56}/></div>
 <h2>{paused?'Microphone paused':recording?'Listening on your PC':busy||current?.pending?'Connecting to website voice…':'Website voice controls'}</h2>
 <p>{obs?.stream_state==='muted'?'Microphone audio is muted. The website timer may continue.':recording?'Your voice goes to the selected PC website.':paused?'Resume using the website control below.':'Waiting for the website microphone.'}</p>
 <div className="voice-actions">
 <button className="icon-button secondary" aria-label={cancel?.label||'Cancel unavailable'} title={cancel?.label||'This website has no detected cancel action'} disabled={blocked||!cancel} onClick={()=>cancel&&void press(current!,cancel)}><Icon name="close"/></button>
 <button className="icon-button secondary" aria-label={pause?.label||(paused?'Resume unavailable':'Pause unavailable')} title={pause?.label||'This website has no detected pause action'} disabled={blocked||!pause} onClick={()=>pause&&void press(current!,pause)}><Icon name={paused?'play':'pause'}/></button>
 <button className="icon-button primary" aria-label={finish?.label||'Finish unavailable'} title={finish?.label||'This website has no detected finish action'} disabled={blocked||!finish} onClick={()=>finish&&void press(current!,finish)}><Icon name="send"/></button>
 </div>
 {finish?.kind==='finish_send'&&finishOnly&&<button className="text-button" disabled={blocked} onClick={()=>void press(current!,finishOnly)}>Finish dictation without sending</button>}
 {!pause&&<small>This website does not expose pause. Finish or cancel using its supported controls.</small>}
 {!cancel&&<small>Cancel is unavailable until the website exposes a cancel button.</small>}
 {obs?.level===undefined&&recording&&<small>Showing website activity. Microphone levels are unavailable for this input.</small>}
 <button className="text-button" onClick={()=>setVoiceView(false)}>Back to keyboard & touchpad</button>
 </div>:<><div className="composer-welcome"><span className="eyebrow">PHONE COMPOSER</span><h2>Pick up where you left off.</h2><p>Type, speak, or attach a file to the selected PC input.</p></div><div className="message-card">
 <Remote target={current?{context:current.id,focus:current.focus,epoch:current.epoch}:null} targetKey={currentIdentity} key={currentIdentity||'none'} {...remote} connected={remote.connected&&!!current&&!stale} view="composer"/>
 <div className="composer-action-bar" aria-label="Website actions">{websiteControls.map(c=><button className={'icon-button '+(finishes.has(c.kind)?'primary':'secondary')} key={c.id} title={c.label} aria-label={c.label} disabled={blocked} onClick={()=>void press(current!,c)}><Icon name={icon(c)}/></button>)}
 {!websiteControls.some(c=>c.kind==='attachment')&&<button className="icon-button secondary" aria-label="Attachment navigation" title="Attachment navigation" disabled={blocked} onClick={()=>setAttachmentNavigation(true)}><Icon name="plus"/></button>}
 {!controls.length&&contextState.status!=='discovering'&&<small role="status">Use the keyboard or touchpad. This input has no supported website buttons.</small>}</div></div></>}
 {sourceChoice&&<div className="source-sheet" role="group" aria-label="Attachment source"><h3>Add an attachment</h3><p>Where is your file?</p><div className="source-options"><button disabled={blocked} onClick={()=>void press(sourceChoice.context,sourceChoice.control,'phone')}><Icon name="media"/><strong>From phone</strong><small>Choose on this device</small></button><button disabled={blocked} onClick={()=>void press(sourceChoice.context,sourceChoice.control,'pc')}><Icon name="windows"/><strong>From PC</strong><small>Browse approved folders</small></button></div><button className="text-button" onClick={()=>setSourceChoice(null)}>Cancel</button></div>}
 {(attachmentNavigation||menuControls.length>0)&&<div className="source-sheet menu-controller" role="group" aria-label="PC attachment menu"><h3>Choose a menu item</h3><p role="status">{obs?.menu_label?`Focused item: ${obs.menu_label}`:'Use Up or Down to focus an item. Enter activates the focused item.'}</p><div className="controls">
 {menuControls.length&&!nativeNavigation?menuControls.map(c=><button key={c.id} className="secondary" disabled={blocked} onClick={()=>void press(current!,c)}>{c.label}</button>):(['Up','Down','Enter','Escape'] as const).map(key=><button key={key} className="secondary" disabled={blocked||!!remote.owner&&!remote.mine} onClick={()=>nativeKey(key)}>{key}</button>)}
 </div>{menuControls.length>0&&!nativeNavigation&&<button className="text-button" onClick={()=>setNativeNavigation(true)}>Use PC keyboard arrows instead</button>}{(!menuControls.length||nativeNavigation)&&<><p>Arrow controls take desktop control when it is available. Open the PC menu with the touchpad if needed.</p>{!remote.mine&&<button className="secondary" disabled={!remote.connected||!!remote.owner} onClick={()=>remote.send('control.acquire')}>Take desktop control</button>}</>}<small>Enter activates focus. Hover alone does not select a menu item.</small></div>}
 {websiteMessage&&<p className="composer-feedback" role="status">{websiteMessage}</p>}{error&&error!==websiteMessage&&<p role="alert" className="error">{error}</p>}
 <details className="composer-help"><summary>How this works</summary><p>Keep AudioRelay connected and the selected website in front. Enable the website in the extension, then click its message field.</p><p>Voice controls act on the website. Microphone levels are observed without recording, copying, or saving audio.</p><p>Native pause is used when available. Otherwise, an observed browser stream can be muted and unmuted.</p></details>
 </div>}
 </section>
}
