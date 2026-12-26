const fs=require('fs'),path=require('path'),assert=require('assert'),{JSDOM}=require('../apps/web/node_modules/jsdom');
async function run(source){
 const dom=new JSDOM('<form><textarea></textarea><input type="file" hidden><button aria-label="Add files and more" type="button"></button></form>',{url:'https://chatgpt.com/c/test',runScripts:'outside-only',pretendToBeVisual:true});
 const w=dom.window;let ticks=[],reports=[],queued=null,nativePicker=0,menuClicks=0;
 w.document.hasFocus=()=>true;w.HTMLElement.prototype.getClientRects=()=>[{}];w.setInterval=fn=>{ticks.push(fn);return 1};w.setTimeout=()=>1;
 w.document.querySelector('input').showPicker=()=>nativePicker++;
 w.document.querySelector('button').addEventListener('click',()=>menuClicks++);
 let keyHandler;const add=w.document.addEventListener.bind(w.document);w.document.addEventListener=(type,fn,...args)=>{if(type==='keydown')keyHandler=fn;add(type,fn,...args)};
w.chrome={runtime:{onMessage:{addListener(){}},sendMessage(m,cb){reports.push(m);if(m.op==='context'){cb(m.epoch===null?{protocol:2,activation:{epoch:1,eligible:true}}:{protocol:2,action:queued});queued=null}else if(m.op==='create')cb({token:'token'});else cb({ready:false})}}};
 w.eval(fs.readFileSync(path.join(__dirname,'../chrome-extension/content.js'),'utf8'));
 await new Promise(r=>setImmediate(r));keyHandler({isTrusted:true,key:'Tab'});w.document.querySelector('textarea').dispatchEvent(new w.FocusEvent('focusin',{bubbles:true}));await new Promise(r=>setImmediate(r));
 const control=reports.find(m=>m.op==='context'&&m.controls.length).controls[0];queued={id:'attach-action',epoch:1,focus:reports.find(m=>m.controls?.length).focus,control:control.id,source};ticks[0]();await new Promise(r=>setImmediate(r));
 assert.equal(reports.find(m=>m.op==='create').source,source);assert.equal(nativePicker,0);assert.equal(menuClicks,0);
 ticks[0]();await new Promise(r=>setImmediate(r));assert(reports.some(m=>m.ack?.clicked===true));
 dom.window.close();
}
(async()=>{await run('phone');await run('pc');console.log('Remote attachments passed: exact file input, both sources, no manual mouse or native picker.');})().catch(e=>{console.error(e);process.exitCode=1});
