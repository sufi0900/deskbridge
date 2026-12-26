/* Opt-in website microphone meter. No recorder, audio transport, or audio storage. */
(()=>{
 if(globalThis.__pcAssistantVoiceMeter)return;globalThis.__pcAssistantVoiceMeter=true;
 const streams=new Map(),original=navigator.mediaDevices?.getUserMedia;
 let generation=0,disabled=false;
 const live=()=>[...streams.values()].filter(s=>s.stream.getAudioTracks().some(t=>t.readyState==='live'));
 function publish(){
  const items=live(),one=items.length===1?items[0]:null;
  const state=one?(one.stream.getAudioTracks().some(t=>t.enabled)?'active':'muted'):items.length>1?'ambiguous':'none';
  window.postMessage({type:'pc-assistant-voice-meter',state,generation:one?.generation||generation,level:one&&state==='active'?one.level:0,available:!!one?.analyser},location.origin);
 }
 if(original)navigator.mediaDevices.getUserMedia=async function(...args){
  const stream=await original.apply(this,args);
  if(!disabled&&stream.getAudioTracks().length){
   const item={stream,generation:++generation,level:0,saved:new Map(),audio:null,analyser:null};streams.set(stream,item);
   try{item.audio=new AudioContext();void item.audio.resume().catch(()=>{});item.analyser=item.audio.createAnalyser();item.analyser.fftSize=256;item.audio.createMediaStreamSource(stream).connect(item.analyser)}catch{}
   for(const track of stream.getAudioTracks())track.addEventListener('ended',()=>{if(stream.getAudioTracks().every(t=>t.readyState==='ended')){streams.delete(stream);void item.audio?.close().catch(()=>{});publish()}});
   publish();
  }
  return stream;
 };
 const samples=new Float32Array(256);
 setInterval(()=>{if(disabled)return;for(const item of live()){if(item.analyser){item.analyser.getFloatTimeDomainData(samples);item.level=Math.min(1,Math.sqrt(samples.reduce((n,v)=>n+v*v,0)/samples.length))}}publish()},150);
 window.addEventListener('message',e=>{
  if(e.source!==window||e.origin!==location.origin)return;const m=e.data;
  if(m?.type==='pc-assistant-voice-disable'){disabled=true;for(const item of streams.values())void item.audio?.close().catch(()=>{});streams.clear();return}
  if(m?.type!=='pc-assistant-voice-action'||disabled)return;
  const result={type:'pc-assistant-voice-result',id:m.id};
  try{
   if(!['stream_pause','stream_resume'].includes(m.kind))throw Error('Unsupported microphone action');
   const items=live();if(items.length!==1||items[0].generation!==m.generation)throw Error('Website microphone changed or is ambiguous. No audio control was performed.');
   const item=items[0];
   for(const track of item.stream.getAudioTracks()){
    if(m.kind==='stream_pause'){if(!item.saved.has(track))item.saved.set(track,track.enabled);track.enabled=false}
    else if(item.saved.has(track)){track.enabled=item.saved.get(track);item.saved.delete(track)}
   }
   result.state=item.stream.getAudioTracks().some(t=>t.enabled)?'active':'muted';publish();
  }catch(error){result.error=error.message}
  window.postMessage(result,location.origin);
 });
})();
