const path=require('path'),fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const app=path.resolve(__dirname,'../apps/web'),{JSDOM}=require(app+'/node_modules/jsdom');
const dom=new JSDOM('<div id="root"></div>');
Object.assign(global,{window:dom.window,document:dom.window.document,HTMLElement:dom.window.HTMLElement,IS_REACT_ACT_ENVIRONMENT:true});
const React=require(app+'/node_modules/react'),{createRoot}=require(app+'/node_modules/react-dom/client'),ts=require(app+'/node_modules/typescript');

// --- Simulated companion backend state ---
let context={id:'ctx',focus:'1',origin:'https://chatgpt.com',controls:[
 {id:'mic',label:'Dictate',kind:'microphone'},
 {id:'pause',label:'Pause',kind:'pause'},
 {id:'stop',label:'Stop',kind:'stop'},
],pending:false,result:null};
const devices=[{id:3,name:'Virtual Mic for AudioRelay',rate:48000,channels:1}];
let voice={recording:false,paused:false,seconds:0,level:0,error:'',device:null,history:[]};
const posts=[]; // every POST body, tagged by url

const fetch=async(url,opts)=>{
 if(opts?.method==='POST'){
  assert.equal(opts.headers['X-CSRF-Token'],'secret');
  const body=JSON.parse(opts.body);posts.push({url,body});
  if(url==='/api/extension/press')return{ok:true,json:async()=>({queued:true})};
  if(url==='/api/voice/control'){
   if(body.op==='start')voice={recording:true,paused:false,seconds:0,level:.4,error:'',device:body.name,history:voice.history};
   else if(body.op==='pause'||body.op==='resume')voice={...voice,paused:body.op==='pause'};
   else if(body.op==='stop')voice={recording:false,paused:false,seconds:voice.seconds,level:0,error:'',device:null,history:[{name:'note.wav',path:'Voice-notes/note.wav',seconds:voice.seconds,device:voice.device},...voice.history]};
   else if(body.op==='discard')voice={recording:false,paused:false,seconds:0,level:0,error:'',device:null,history:voice.history};
   return{ok:true,json:async()=>voice};
  }
 }
 if(url==='/api/tools/state')return{ok:true,json:async()=>({website_contexts:[context]})};
 if(url==='/api/voice/devices')return{ok:true,json:async()=>({devices})};
 if(url==='/api/voice/state')return{ok:true,json:async()=>voice};
 throw Error('Unexpected fetch: '+url);
};

// Transpile-and-load a local component, resolving its own './x' imports the same way,
// so WebsiteControls.tsx can pull in the real VoiceModeView.tsx instead of a stub.
// WebsiteControls' own 2s context-poll is captured (not run on a real timer) so the test
// can force an instant "server ack" instead of waiting out the real interval; VoiceModeView
// keeps real timers since its 150ms status poll is what drives the animation under test.
let ctxPoll=()=>{};
const loaded={};
function load(name){
 if(loaded[name])return loaded[name];
 const mod={exports:{}};loaded[name]=mod.exports; // placeholder to satisfy any circular require
 const src=fs.readFileSync(app+'/app/'+name+'.tsx','utf8');
 const code=ts.transpileModule(src,{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
 const timers=name==='WebsiteControls'?{setInterval:fn=>{ctxPoll=fn;return 1},clearInterval(){}}:{setInterval,clearInterval};
 vm.runInNewContext(code,{module:mod,exports:mod.exports,require:n=>{
  if(n==='./Remote'||n==='./NormalAttachments'||n==='./VoiceNotes')return{default:()=>null};
  if(n==='./VoiceModeView')return load('VoiceModeView');
  return require(app+'/node_modules/'+n);
 },fetch,window,document,CustomEvent:dom.window.CustomEvent,AbortController,console,setTimeout,clearTimeout,...timers});
 loaded[name]=mod.exports;
 return mod.exports;
}
const WebsiteControls=load('WebsiteControls').default;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function press(label){const b=[...document.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')===label||b.textContent===label);assert(b,'button: '+label);await React.act(async()=>b.click());await React.act(async()=>{await wait(20)})}

(async()=>{
 const root=createRoot(document.getElementById('root'));
 try{
 await React.act(async()=>root.render(React.createElement(WebsiteControls,{csrf:'secret',remote:{}})));
 await React.act(async()=>{await wait(20)}); // let the context poll's immediate first call land

 // Pressing the mic control clicks the website's own button AND opens Voice Mode.
 await press('Dictate');
 assert(posts.some(p=>p.url==='/api/extension/press'&&p.body.control==='mic'),'website mic control was pressed');
 assert(document.querySelector('.voice-mode'),'Voice Mode view opened');
 assert(posts.some(p=>p.url==='/api/voice/control'&&p.body.op==='start'&&p.body.device===3),'local copy auto-started on the detected AudioRelay device');

 await React.act(async()=>{await wait(200)}); // let the 150ms status poll tick
 assert(document.body.textContent.includes('Recording…'));

 // Pause mirrors onto the website's own pause control, not just the local copy.
 await press('Pause');
 assert(posts.some(p=>p.url==='/api/voice/control'&&p.body.op==='pause'),'local copy paused');
 assert(posts.some(p=>p.url==='/api/extension/press'&&p.body.control==='pause'),'website pause control was mirrored');

 // Send finalizes the local copy and prefers the website's "stop" control over "send".
 await press('Send');
 assert(posts.some(p=>p.url==='/api/voice/control'&&p.body.op==='stop'),'local copy stopped and saved');
 assert(posts.some(p=>p.url==='/api/extension/press'&&p.body.control==='stop'),'website stop control was pressed to finalize');
 assert(!document.querySelector('.voice-mode'),'Send returns to the normal composer');
 assert.equal(voice.history.length,1);

 // A fresh mic press, then Cancel: must discard (no second history entry), never touch the website.
 // Force the context poll (normally every 2s) so the prior press's "pending" flag clears first,
 // instead of actually waiting out the real interval.
 await React.act(async()=>{await ctxPoll()});
 const pressesBefore=posts.filter(p=>p.url==='/api/extension/press').length;
 await press('Dictate');
 await press('Cancel');
 assert(posts.some(p=>p.url==='/api/voice/control'&&p.body.op==='discard'),'cancel discarded the local copy');
 assert.equal(voice.history.length,1,'a discarded copy must not appear in history');
 assert.equal(posts.filter(p=>p.url==='/api/extension/press').length,pressesBefore+1,'cancel must not press any website control beyond the initial mic click');
 assert(!document.querySelector('.voice-mode'));

 // Safety net: closing/unmounting mid-recording without Cancel/Send must still stop (save) it.
 await React.act(async()=>{await ctxPoll()});
 await press('Dictate');
 assert.equal(voice.recording,true);
 await React.act(async()=>root.unmount());
 assert.equal(voice.recording,false,'unmounting while recording must trigger a save, not an orphaned recording');

 console.log('Voice Mode checks passed: mic press auto-starts the local copy, pause/send mirror the website controls, cancel discards without touching the website, and an abrupt close still saves instead of leaking a recording.');
 }catch(e){console.error(e);console.error('posts:',JSON.stringify(posts,null,1));process.exitCode=1}
 finally{await React.act(async()=>root.unmount())}
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>process.exit(process.exitCode||0));
