'use client';
import {createContext,useCallback,useContext,useEffect,useRef,useState} from 'react';
export type VoiceNote={name:string;path:string;seconds:number;device:string;at:number};
export type VoiceTarget={context:string;focus:string;epoch:number};
export type VoiceDraft={recording_id:string;context_id?:string|null;phase:string;source?:string;paused:boolean;seconds:number;device?:string;error:string;diagnostic?:Record<string,unknown>;recovery_pending?:boolean};
type Status={phase?:string;recording_id?:string|null;context_id?:string|null;recording:boolean;capturing:boolean;active_level?:number;active_recording_id?:string|null;capture_busy?:boolean;paused:boolean;seconds:number;level:number;error:string;device?:string;history:VoiceNote[];drafts:VoiceDraft[];history_count?:number};
type Device={id:number;name:string};
const empty:Status={recording:false,capturing:false,paused:false,seconds:0,level:0,error:'',history:[],drafts:[]};
type VoiceSession={status:Status;devices:Device[];selected:string;select:(v:string)=>void;linked:boolean;setLinked:(v:boolean)=>void;busy:boolean;error:string;stale:boolean;preview:string;previewRecordingId:string|null;target:VoiceTarget|null;setTarget:(v:VoiceTarget|null)=>void;getDraft:(context:string)=>VoiceDraft|undefined;selectDraft:(id:string)=>Promise<void>;control:(op:string,recordingId?:string,target?:VoiceTarget)=>Promise<boolean>;getRecordingId:()=>string|null;refresh:()=>Promise<void>};
const Context=createContext<VoiceSession|null>(null);
export function useVoice(){const v=useContext(Context);if(!v)throw Error('Voice provider is required');return v}
export default function VoiceProvider({csrf,children}:{csrf:string;children:React.ReactNode}){
 const [status,setStatus]=useState(empty),[devices,setDevices]=useState<Device[]>([]),[selected,setSelected]=useState(''),[linked,setLinked]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[stale,setStale]=useState(false),[preview,setPreview]=useState(''),[previewRecordingId,setPreviewRecordingId]=useState<string|null>(null),[target,setTarget]=useState<VoiceTarget|null>(null);
 const recordingId=useRef<string|null>(null),statusRef=useRef(status),targetRef=useRef(target);
 statusRef.current=status;targetRef.current=target;
 const acting=useRef(false),revision=useRef(0),alive=useRef(true);
 function accept(data:Status){recordingId.current=data.recording_id||null;statusRef.current=data;setStatus(data);setStale(false);if(data.drafts?.find(x=>x.recording_id===data.recording_id)?.phase==='paused'&&data.seconds>0&&data.recording_id){setPreview('/api/voice/preview?'+new URLSearchParams({recording_id:data.recording_id}));setPreviewRecordingId(data.recording_id)}else{setPreview('');setPreviewRecordingId(null)}}
 const refresh=useCallback(async()=>{try{const r=await fetch('/api/voice/devices',{cache:'no-store'});const d=await r.json();if(!r.ok)throw Error(d.detail);if(alive.current){setDevices(d.devices);try{const saved=JSON.parse(localStorage.getItem('pc-voice-input-v2')||'null');setSelected(d.devices.some((item:Device)=>String(item.id)===saved?.id&&item.name===saved?.name)?saved.id:(d.devices.some((item:Device)=>item.id===-1)?'-1':''))}catch{setSelected('-1')}setError('')}}catch(e){if(alive.current)setError((e as Error).message)}},[]);
 useEffect(()=>{alive.current=true;try{setLinked(localStorage.getItem('pc-voice-link')!=='off')}catch{}void refresh();return()=>{alive.current=false}},[refresh]);
 function select(v:string){setSelected(v);try{localStorage.setItem('pc-voice-input-v2',JSON.stringify({id:v,name:devices.find(d=>String(d.id)===v)?.name}))}catch{}}
 function link(v:boolean){setLinked(v);try{localStorage.setItem('pc-voice-link',v?'on':'off')}catch{}}
 async function selectDraft(id:string){if(acting.current)return;const rev=++revision.current;try{const r=await fetch('/api/voice/state?'+new URLSearchParams({recording_id:id}),{cache:'no-store'});const data=await r.json();if(!r.ok)throw Error(data.detail);if(alive.current&&revision.current===rev)accept(data)}catch(e){if(alive.current&&revision.current===rev)setError((e as Error).message)}}
 const control=useCallback(async(op:string,expectedRecordingId?:string,requestedTarget?:VoiceTarget)=>{
  if(acting.current)return false;acting.current=true;revision.current++;setBusy(true);setError('');
  try{
   const d=devices.find(d=>String(d.id)===selected);if(op==='start'&&!d)throw Error('Choose the PC input in Voice settings first. Select the same input used by the website.');
   const id=expectedRecordingId||recordingId.current,draft=statusRef.current.drafts?.find(x=>x.recording_id===id);
   const binding=requestedTarget||((op==='start'||op==='resume'||op==='rebind')?targetRef.current:undefined);
   if(op==='resume'&&draft?.context_id&&binding?.context!==draft.context_id)throw Error('Select this draft’s PC input before resuming. You can explicitly relink a paused draft in Media.');
   const r=await fetch('/api/voice/control',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({op,...(op==='start'?{device:d!.id,name:d!.name}:{recording_id:id}),...(binding?{target:binding}:{})})});const data=await r.json();
   if(!r.ok){if(alive.current&&data.state)accept(data.state);throw Error(data.detail)}
   if(alive.current)accept(data);return true;
  }catch(e){if(alive.current)setError((e as Error).message);return false}finally{acting.current=false;revision.current++;if(alive.current)setBusy(false)}
 },[csrf,devices,selected]);
 useEffect(()=>{let fetching=false;const abort=new AbortController();async function poll(){if(fetching||acting.current||document.hidden)return;fetching=true;const rev=revision.current;try{const id=recordingId.current;const r=await fetch('/api/voice/state'+(id?'?'+new URLSearchParams({recording_id:id}):''),{cache:'no-store',signal:abort.signal});const d=await r.json();if(r.status===409){if(rev===revision.current)recordingId.current=null;return}if(!r.ok)throw Error(d.detail);if(!abort.signal.aborted&&rev===revision.current)accept(d)}catch{if(!abort.signal.aborted)setStale(true)}finally{fetching=false}}void poll();const t=setInterval(poll,800);return()=>{abort.abort();clearInterval(t)}},[csrf]);
 return <Context.Provider value={{status,devices,selected,select,linked,setLinked:link,busy,error,stale,preview,previewRecordingId,target,setTarget,getDraft:context=>statusRef.current.drafts?.find(d=>d.context_id===context),selectDraft,control,getRecordingId:()=>recordingId.current,refresh}}>{children}</Context.Provider>
}
