'use client';
import {useEffect,useRef,useState} from 'react';
type VControl={id:string;label:string;kind:string};
type VContext={id:string;origin:string;controls:VControl[]};
type Status={recording:boolean;paused:boolean;seconds:number;level:number;error:string;device:string|null};
const EMPTY:Status={recording:false,paused:false,seconds:0,level:0,error:'',device:null};

// Local voice copy only. It mirrors a website pause/stop/send button when one is detected,
// but it never confirms the website itself recorded, paused or sent anything — same rule as
// the rest of this app: an attempted click is not a verified outcome.
export default function VoiceModeView({csrf,context,onExit}:{csrf:string;context:VContext;onExit:()=>void}){
 const [status,setStatus]=useState<Status>(EMPTY);
 const [starting,setStarting]=useState(true);
 const [error,setError]=useState('');
 const busy=useRef(false),started=useRef(false),recording=useRef(false),gone=useRef(false);
 recording.current=status.recording;

 async function pressWebsite(kind:string){
  const c=context.controls.find(x=>x.kind===kind);
  if(!c)return false;
  try{await fetch('/api/extension/press',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({context:context.id,control:c.id})})}catch{/* best-effort mirror only */}
  return true;
 }
 async function control(op:string,device?:{id:number;name:string}){
  if(busy.current)return null;busy.current=true;
  try{
   const r=await fetch('/api/voice/control',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({op,...(op==='start'&&device?{device:device.id,name:device.name}:{})})});
   const d=await r.json();if(!r.ok)throw Error(d.detail);
   recording.current=d.recording;setStatus(d);return d;
  }catch(e){setError((e as Error).message);return null}
  finally{busy.current=false}
 }

 useEffect(()=>{
  (async()=>{
   try{
    const r=await fetch('/api/voice/state',{cache:'no-store'});const d=await r.json();
    if(gone.current)return;
    if(d.recording){setStatus(d);started.current=true;setStarting(false);return}
    const dr=await fetch('/api/voice/devices');const dd=await dr.json();
    if(!dr.ok)throw Error(dd.detail);
    const pick=dd.devices.find((x:{name:string})=>/audiorelay|virtual/i.test(x.name))||dd.devices[0];
    if(!pick)throw Error('No PC recording input found. Open Voice notes and select one first.');
    const result=await control('start',pick);
    if(gone.current)return;
    if(result)started.current=true;
    setStarting(false);
   }catch(e){if(!gone.current){setError((e as Error).message);setStarting(false)}}
  })();
  return ()=>{gone.current=true;if(recording.current)void fetch('/api/voice/control',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({op:'stop'})}).catch(()=>{})}
 },[]);
 useEffect(()=>{
  if(starting)return;
  const timer=setInterval(async()=>{try{const r=await fetch('/api/voice/state',{cache:'no-store'});const d=await r.json();if(!gone.current&&r.ok){recording.current=d.recording;setStatus(d)}}catch{}},150);
  return ()=>clearInterval(timer)
 },[starting]);

 async function pause(){await control(status.paused?'resume':'pause');void pressWebsite(status.paused?'resume':'pause')}
 async function cancel(){if(started.current)await control('discard');onExit()}
 async function send(){if(started.current)await control('stop');if(!(await pressWebsite('stop')))void pressWebsite('send');onExit()}

 const live=status.recording&&!status.paused;
 const scale=live?0.85+Math.min(1,status.level*4)*0.3:0.85;
 return <div className="voice-mode" role="dialog" aria-label="Voice note">
  <p className="voice-mode-origin">{context.origin}</p>
  <div className={live?'voice-mode-mic live':'voice-mode-mic'} style={{transform:`scale(${scale})`}} aria-hidden="true"><span>🎙</span></div>
  <p role="status" className="voice-mode-status">{starting?'Starting…':status.paused?'Paused':status.recording?'Recording…':'Stopped'}</p>
  <p className="voice-mode-timer">{Math.floor(status.seconds/60)}:{String(Math.floor(status.seconds%60)).padStart(2,'0')}</p>
  {(error||status.error)&&<p role="alert" className="error">{error||status.error}</p>}
  <div className="voice-mode-controls">
   <button aria-label="Cancel" disabled={starting} onClick={cancel}><span aria-hidden="true">✕</span><small>Cancel</small></button>
   <button aria-label={status.paused?'Resume':'Pause'} disabled={starting||!status.recording} onClick={pause}><span aria-hidden="true">{status.paused?'▶':'Ⅱ'}</span><small>{status.paused?'Resume':'Pause'}</small></button>
   <button aria-label="Send" disabled={starting} className="voice-mode-send" onClick={send}><span aria-hidden="true">↑</span><small>Send</small></button>
  </div>
  <p className="voice-mode-note">This is your phone's own copy of the selected PC input. Cancel discards it without touching {context.origin}. Send saves it here and, if {context.origin} exposes a stop/send control, also presses that — it does not confirm {context.origin} received or transcribed anything.</p>
 </div>
}
