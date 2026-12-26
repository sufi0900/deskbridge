'use client';
import {memo,useEffect,useRef,useState} from 'react';
import {replacement} from './typing';
import Icon from './Icon';
type Props={targetKey?:string;target?:{context:string;focus:string;epoch:number}|null;send:(type:string,action?:object)=>boolean;edit:(action:object)=>Promise<void>;mine:boolean;owner:string|null;connected:boolean;view:'mouse'|'keyboard'|'hidden'|'composer'};
function Remote({send,edit,mine,owner,connected,view,targetKey,target}:Props){
 const [text,setText]=useState(''),[expanded,setExpanded]=useState(false),[drag,setDrag]=useState(false),[note,setNote]=useState(''),[keyboard,setKeyboard]=useState(false);
 const keyboardRef=useRef<HTMLTextAreaElement>(null);
 const dragState=useRef(drag);dragState.current=drag;
 const pad=useRef<HTMLDivElement>(null), exitButton=useRef<HTMLButtonElement>(null);
 const pointer=useRef<{id:number;x:number;y:number;sx:number;sy:number;at:number;moved:boolean}|null>(null);
 const enabled=mine&&connected;
 const movedAt=useRef(0),desired=useRef(''),committed=useRef(''),inflight=useRef(false),composing=useRef(false),generation=useRef(0),active=useRef(enabled);
 active.current=enabled&&view!=='hidden';
 const act=(a:object)=>{if(inflight.current)return false;return send('input',{...a,...(target?{target}:{})})};

 useEffect(()=>()=>{active.current=false;generation.current++;if(dragState.current)send('input',{op:'drag',down:false})},[]);
 useEffect(()=>{generation.current++;desired.current='';committed.current='';composing.current=false;setText('');setNote('');},[targetKey]);
 useEffect(()=>{if(!enabled){pointer.current=null;setDrag(false);generation.current++;desired.current='';committed.current='';setText('');}},[enabled]);
 useEffect(()=>{if(!expanded)return;const before=document.body.style.overflow;document.body.style.overflow='hidden';exitButton.current?.focus();function onFull(){if(!document.fullscreenElement)setExpanded(false)}function key(e:KeyboardEvent){if(e.key==='Escape')leave()}document.addEventListener('fullscreenchange',onFull);window.addEventListener('keydown',key);window.addEventListener('attachment-priority',leave);return()=>{document.body.style.overflow=before;document.removeEventListener('fullscreenchange',onFull);window.removeEventListener('keydown',key);window.removeEventListener('attachment-priority',leave)}},[expanded]);
 useEffect(()=>{if(view==='hidden'){if(document.fullscreenElement===pad.current)void document.exitFullscreen().catch(()=>{});if(dragState.current)send('input',{op:'drag',down:false});pointer.current=null;setDrag(false);setExpanded(false);generation.current++;desired.current='';committed.current='';setText('')}},[view,send]);
 function leave(){if(dragState.current)send('input',{op:'drag',down:false});setDrag(false);pointer.current=null;setExpanded(false);if(document.fullscreenElement)void document.exitFullscreen().catch(()=>{});}
 async function expand(){setExpanded(true);try{await pad.current?.requestFullscreen?.()}catch{/* Fixed overlay remains available if fullscreen is unsupported. */}}
 async function flush(){
  if(inflight.current||composing.current||!active.current)return;
  inflight.current=true;const g=generation.current;
  try{
   while(active.current&&g===generation.current&&!composing.current&&committed.current!==desired.current){
    const next=desired.current;const change=replacement(committed.current,next);
    await edit({op:'edit',...change,...(target?{target}:{})});
    if(g!==generation.current)break;
    committed.current=next;
   }
  }catch(e){if(g!==generation.current)return;generation.current++;desired.current='';committed.current='';setText('');setNote((e as Error).message);send('control.stop')}
  finally{inflight.current=false}
 }
 function change(next:string){setText(next);desired.current=next;void flush()}
 function reset(){if(inflight.current)return;desired.current='';committed.current='';setText('');setNote('Phone typing buffer cleared. PC text was kept.')}
 function command(a:object){if(inflight.current)return;reset();act(a)}
 const buttons=<div className="controls pad-buttons"><button disabled={!enabled||drag} onClick={()=>command({op:'click',button:'left',count:1})}>Left click</button><button disabled={!enabled||drag} onClick={()=>command({op:'click',button:'right',count:1})}>Right click</button><button disabled={!enabled||drag} onClick={()=>command({op:'click',button:'left',count:2})}>Double click</button><button disabled={!enabled} aria-pressed={drag} onClick={()=>{if(act({op:'drag',down:!drag}))setDrag(!drag)}}>{drag?'End drag':'Start drag'}</button><button disabled={!enabled} onClick={()=>command({op:'scroll',steps:1})}>Scroll up</button><button disabled={!enabled} onClick={()=>command({op:'scroll',steps:-1})}>Scroll down</button></div>;
 return <section className={view==='composer'?'remote-panel composer-input':'panel remote-panel'} hidden={view==='hidden'}>{view!=='composer'&&<h2>{view==='keyboard'?'Keyboard':'Control your PC'}</h2>}<p>{mine?'You control the shared desktop.':owner?`${owner} has control.`:'Take control to begin.'}</p>{view!=='composer'&&<p>Open the full-screen touchpad to move, click, and scroll on your PC.</p>}<div className="controls control-lease"><button disabled={!connected||mine||!!owner} onClick={()=>send('control.acquire')}>Take control</button><button disabled={!enabled} onClick={()=>send('control.release')}>Release</button><button className="stop" disabled={!connected} onClick={()=>send('control.stop')}>STOP input</button>{view==='mouse'&&<button disabled={!enabled} onClick={expand}><Icon name="expand"/> Open touchpad</button>}</div>
 {view==='composer'&&<div className="composer-input-tools"><button className="secondary" aria-expanded={keyboard} onClick={()=>{setKeyboard(true);requestAnimationFrame(()=>keyboardRef.current?.focus())}}><Icon name="keyboard"/> Keyboard</button><button className="secondary" aria-expanded={expanded} onClick={expand}><Icon name="mouse"/> Touchpad</button></div>}
 {view==='mouse'&&!expanded&&<button className="touchpad-launcher" onDoubleClick={expand} onClick={()=>setNote('Double-tap the card, or tap Open touchpad.')}><Icon name="mouse" size={54}/><strong>Your phone is your trackpad</strong><span>Double-tap to open full screen</span><small>Scroll this page freely. Movement starts in full screen.</small></button>}
 <div hidden={!expanded} ref={pad} className={expanded?'pad-shell expanded':'pad-shell'}>
 {expanded&&<div className="pad-toolbar"><strong>{enabled?'Full-screen touchpad':'Control released'}</strong>{!enabled&&<button disabled={!connected||!!owner} onClick={()=>send('control.acquire')}>Take control</button>}<button ref={exitButton} onClick={leave}>Exit touchpad</button><button className="stop" onClick={()=>{leave();send('control.stop')}}>STOP</button></div>}
 <div className="touchpad" role="group" aria-label="Mouse touchpad: slide to move, tap to left click" onPointerDown={e=>{if(!enabled||inflight.current||pointer.current)return;reset();e.currentTarget.setPointerCapture(e.pointerId);pointer.current={id:e.pointerId,x:e.clientX,y:e.clientY,sx:e.clientX,sy:e.clientY,at:performance.now(),moved:false}}} onPointerMove={e=>{const p=pointer.current;if(!enabled||inflight.current||!p||p.id!==e.pointerId)return;const bounds=e.currentTarget.getBoundingClientRect();if(!expanded&&(e.clientX<bounds.left||e.clientX>bounds.right||e.clientY<bounds.top||e.clientY>bounds.bottom)){pointer.current=null;if(e.currentTarget.hasPointerCapture(e.pointerId))e.currentTarget.releasePointerCapture(e.pointerId);if(drag){act({op:'drag',down:false});setDrag(false)}return}if(Math.hypot(e.clientX-p.sx,e.clientY-p.sy)>8)p.moved=true;if(!p.moved||performance.now()-movedAt.current<33)return;movedAt.current=performance.now();const dx=Math.round(e.clientX-p.x),dy=Math.round(e.clientY-p.y);p.x=e.clientX;p.y=e.clientY;if(dx||dy)act({op:'move',dx:Math.max(-200,Math.min(200,dx)),dy:Math.max(-200,Math.min(200,dy))})}} onPointerUp={e=>{const p=pointer.current;if(!p||p.id!==e.pointerId)return;const b=e.currentTarget.getBoundingClientRect();if(!expanded&&(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)){pointer.current=null;if(drag){act({op:'drag',down:false});setDrag(false)}return}if(enabled&&!inflight.current&&!p.moved&&performance.now()-p.at<300&&!drag)act({op:'click',button:'left',count:1});pointer.current=null}} onPointerCancel={()=>{pointer.current=null;if(drag){act({op:'drag',down:false});setDrag(false)}}}><span>Slide to move · Tap to left click</span><small>{drag?'Drag is active — tap End drag to release':'Works in portrait or landscape'}</small></div>
 {buttons}</div>
 <div className="keyboard-area" hidden={view!=='keyboard'&&(view!=='composer'||!keyboard)}><label>Type on your PC<textarea ref={keyboardRef} disabled={!enabled} maxLength={128} value={text} autoComplete="off" autoCapitalize="none" spellCheck={false} onCompositionStart={()=>{composing.current=true}} onCompositionEnd={e=>{composing.current=false;change(e.currentTarget.value)}} onChange={e=>change(e.target.value)} placeholder="Focus a PC text field, then type here."/></label><small className="typing-help">Live typing · {text.length}/128. Use your Android keyboard microphone for dictation.</small>{note&&<p role="status">{note}</p>}<button className="secondary" disabled={!enabled} onClick={reset}>Clear phone buffer (keep PC text)</button><p className="muted">Clear this buffer after changing PC fields. Keep the PC cursor at the end of your text.</p><div className="essential-keys" aria-label="PC keyboard keys"><div className="controls">{['Enter','Tab','Escape','Backspace','Delete','Left','Up','Down','Right','Home','End','PageUp','PageDown'].map(key=><button key={key} disabled={!enabled} onClick={()=>command({op:'key',key})}>{key}</button>)}</div></div><details className="keyboard-shortcuts"><summary>More shortcuts</summary><div className="controls">{['Select all','Copy','Paste','Cut','Undo','Redo','Save','Find','Switch app'].map(key=><button key={key} disabled={!enabled} onClick={()=>command({op:'shortcut',key})}>{key}</button>)}</div></details></div></section>
}

export default memo(Remote);
