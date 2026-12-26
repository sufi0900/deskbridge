const fs=require('fs'),assert=require('assert');const {JSDOM}=require('../apps/web/node_modules/jsdom');
const dom=new JSDOM('<form><textarea></textarea><button type="button" aria-label="Dictate"></button><button type="button" aria-label="Send"></button></form>',{url:'https://example.com/chat',runScripts:'outside-only',pretendToBeVisual:true});const w=dom.window;let ticks=[],reports=[],queued=null,clicks=0;
w.document.hasFocus=()=>true;w.HTMLElement.prototype.getClientRects=function(){return [{}]};w.setInterval=cb=>{ticks.push(cb);return 1};w.setTimeout=()=>1;
let keyHandler;const add=w.document.addEventListener.bind(w.document);w.document.addEventListener=(type,fn,...args)=>{if(type==='keydown')keyHandler=fn;add(type,fn,...args)};
w.chrome={runtime:{lastError:null,sendMessage(m,cb){reports.push(m);cb(m.op==='context'?m.epoch===null?{protocol:2,activation:{epoch:1,eligible:true}}:{protocol:2,action:queued}:{});queued=null}}};
w.document.querySelector('button').addEventListener('click',()=>clicks++);
w.eval(fs.readFileSync(require('path').join(__dirname,'../chrome-extension/content.js'),'utf8'));
async function flush(){await new Promise(r=>setImmediate(r))}
(async()=>{
 await new Promise(r=>setImmediate(r));keyHandler({isTrusted:true,key:'Tab'});w.document.querySelector('textarea').dispatchEvent(new w.FocusEvent('focusin',{bubbles:true}));await flush();
 const snapshot=reports.find(m=>m.op==='context'&&m.controls.length);assert(snapshot);assert.deepEqual(snapshot.controls.map(c=>c.kind),['microphone','send']);assert(!JSON.stringify(snapshot).includes('chat'));
 queued={id:'action',epoch:1,focus:snapshot.focus,control:snapshot.controls[0].id};ticks[0]();await flush();assert.equal(clicks,1);
 ticks[0]();await flush();assert(reports.some(m=>m.ack?.id==='action'));assert.equal(clicks,1);
 w.document.querySelector('button').disabled=true;queued={id:'stale',epoch:1,focus:snapshot.focus,control:snapshot.controls[0].id};ticks[0]();await flush();assert.equal(clicks,1);
 console.log('Website context checks passed: focused input, actual labels, exact click, acknowledgement, disabled target refused.');
})().catch(e=>{console.error(e);process.exitCode=1});
