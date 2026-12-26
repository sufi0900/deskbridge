const HOST='com.pcassistant.attachments';
// Each native port launches an independent host. File chunks cannot block context updates.
const nativeLanes={control:{port:null,inflight:null,queue:[]},files:{port:null,inflight:null,queue:[]}};
function failNative(lane,port,message){if(lane.port!==port)return;lane.port=null;if(lane.inflight){clearTimeout(lane.inflight.timer);lane.inflight.reject(Error(message));lane.inflight=null}for(const item of lane.queue)item.reject(Error(message));lane.queue=[]}
function pumpNative(lane){
 if(lane.inflight||!lane.queue.length)return;
 if(!lane.port){
  try{const port=chrome.runtime.connectNative(HOST);lane.port=port;
   port.onMessage.addListener(r=>{if(lane.port!==port||!lane.inflight)return;const item=lane.inflight;clearTimeout(item.timer);lane.inflight=null;if(r?.error)item.reject(Error(r.error));else item.resolve(r);pumpNative(lane)});
   port.onDisconnect.addListener(()=>failNative(lane,port,chrome.runtime.lastError?.message||'PC native bridge disconnected'));
  }catch(e){for(const item of lane.queue)item.reject(e);lane.queue=[];return}
 }
 const item=lane.queue.shift();lane.inflight=item;const port=lane.port;
 item.timer=setTimeout(()=>{failNative(lane,port,'PC native bridge timed out. Check the PC before retrying.');try{port.disconnect()}catch{}},12000);
 try{port.postMessage(item.message)}catch(e){failNative(lane,port,e.message);try{port.disconnect()}catch{}}
}
function native(message){const lane=['activate','context'].includes(message.op)?nativeLanes.control:nativeLanes.files;return new Promise((resolve,reject)=>{if(lane.queue.length>=16){reject(Error('Native bridge busy'));return}const item={message,resolve,reject};if(message.op==='activate')lane.queue.unshift(item);else lane.queue.push(item);pumpNative(lane)})}
// Browser lifecycle is authoritative. Content snapshots never elect the active tab.
let foreground=null,lifecycleGeneration=0,lifecycleChain=Promise.resolve(),bridgeIdentity=null,bridgeLost=true,resetRequested=false;
async function identity(){
 if(!bridgeIdentity){const saved=await chrome.storage.session.get('contextBridge');bridgeIdentity=saved.contextBridge||{session:crypto.randomUUID(),epoch:0};}
 return bridgeIdentity;
}
function reconcile(force=false){
 if(force)resetRequested=true;
 const generation=++lifecycleGeneration;
 lifecycleChain=lifecycleChain.catch(()=>{}).then(async()=>{
  const id=await identity();
  const win=await chrome.windows.getLastFocused();
  const tabs=win.focused?await chrome.tabs.query({active:true,windowId:win.id}):[];
  const tab=tabs[0];let status=win.focused?'disabled':'unfocused';
  if(tab?.url&&/^https?:/.test(tab.url)){const url=new URL(tab.url),pattern=url.protocol+'//'+url.hostname+'/*';const sites=(await chrome.storage.local.get('sites')).sites||{};if(sites[pattern]&&await chrome.permissions.contains({origins:[pattern]}))status='enabled';}
  if(generation!==lifecycleGeneration)return;
  const signature=[win.id,tab?.id??null,tab?.url||'',status].join('|');
  const changed=resetRequested||bridgeLost||!foreground||foreground.signature!==signature;
  resetRequested=false;
  if(changed){id.epoch++;await chrome.storage.session.set({contextBridge:id});foreground={signature,tab:tab?.id??null,status,epoch:id.epoch,session:id.session};}
  const f=foreground;
  try{
   const result=await native({op:'activate',protocol:2,session:f.session,epoch:f.epoch,tab:f.tab,status:f.status});
   if(result.protocol!==2||result.accepted!==true)throw Error('Reload the PC Assistant extension and companion together.');
   if(id.backendBoot&&result.boot!==id.backendBoot){id.backendBoot=result.boot;await chrome.storage.session.set({contextBridge:id});throw Error('PC companion restarted. Refreshing browser selection.');}
   f.eligible=result.selected!==false&&f.status==='enabled';id.backendBoot=result.boot;await chrome.storage.session.set({contextBridge:id});bridgeLost=false;
  }catch(e){bridgeLost=true;throw e}
  if(changed&&f.tab!==null){await chrome.tabs.sendMessage(f.tab,{op:'context-activation',epoch:f.epoch,eligible:f.eligible===true}).catch(()=>{});}
 });
 return lifecycleChain;
}
chrome.tabs?.onActivated?.addListener(()=>{void reconcile(true).catch(()=>{})});
chrome.tabs?.onUpdated?.addListener((tab,change)=>{if(tab===foreground?.tab&&(change.url||change.status==='loading'))void reconcile(true).catch(()=>{})});
chrome.tabs?.onRemoved?.addListener(tab=>{if(tab===foreground?.tab)void reconcile(true).catch(()=>{})});
chrome.tabs?.onReplaced?.addListener(()=>{void reconcile(true).catch(()=>{})});
chrome.windows?.onFocusChanged?.addListener(()=>{void reconcile(true).catch(()=>{})});
if(chrome.windows?.getLastFocused){void reconcile(true).catch(()=>{});setInterval(()=>{void reconcile().catch(()=>{})},2000);}
function siteId(pattern){return 'site-'+btoa(pattern).replace(/[^a-zA-Z0-9]/g,'')}
async function setSite(pattern,on){
 if(!/^https?:\/\/[^/*]+\/\*$/.test(pattern))throw Error('Invalid site');
 const id=siteId(pattern);await chrome.scripting.unregisterContentScripts({ids:[id,id+'-picker',id+'-voice',id+'-audio']}).catch(()=>{});
 const stored=(await chrome.storage.local.get('sites')).sites||{};
 if(on){if(!await chrome.permissions.contains({origins:[pattern]}))throw Error('Site permission required');await chrome.scripting.registerContentScripts([{id,matches:[pattern],js:['content.js'],runAt:'document_idle',persistAcrossSessions:true},{id:id+'-picker',matches:[pattern],js:['picker-hook.js'],world:'MAIN',runAt:'document_start',persistAcrossSessions:true},{id:id+'-voice',matches:[pattern],js:['voice-hook.js'],world:'MAIN',runAt:'document_start',persistAcrossSessions:true}]);stored[pattern]=true}else delete stored[pattern];
 await chrome.storage.local.set({sites:stored});
 const tabs=await chrome.tabs.query({url:pattern});
 for(const tab of tabs){if(on){await chrome.scripting.executeScript({target:{tabId:tab.id},files:['content.js']}).catch(()=>{});await chrome.scripting.executeScript({target:{tabId:tab.id},world:'MAIN',files:['picker-hook.js','voice-hook.js']}).catch(()=>{})}else await chrome.tabs.sendMessage(tab.id,{op:'site-disable'}).catch(()=>{})}
 if(chrome.windows?.getLastFocused)await reconcile(true);
 return {enabled:on};
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{(async()=>{
 if(sender.id!==chrome.runtime.id)throw Error('Unsupported sender');
 if(!sender.tab&&message.op==='site-set')return setSite(message.pattern,message.enabled===true);
 if(!sender.tab||!/^https?:/.test(sender.url||''))throw Error('Unsupported tab');
 const site=new URL(sender.url);const pattern=site.protocol+'//'+site.hostname+'/*';
 if(!((await chrome.storage.local.get('sites')).sites||{})[pattern])throw Error('Website disabled');
 const document=sender.documentId;if(!document)throw Error('Chrome document identity unavailable');
 if(message.op==='context'){
  if(sender.frameId!==0)throw Error('Only the main frame is supported');
  if(!foreground||bridgeLost)await reconcile();
  const f=foreground;
  if(!f||f.tab!==sender.tab.id||(f.status!=='enabled'||f.eligible===false))return {action:null,protocol:2,activation:{epoch:f?.epoch||0,eligible:false}};
  if(message.epoch!==f.epoch)return {action:null,protocol:2,activation:{epoch:f.epoch,eligible:true}};
  const result=await native({op:'context',protocol:2,session:f.session,epoch:f.epoch,tab:f.tab,context:sender.tab.id+':'+document,url:sender.url,controls:message.controls,ack:message.ack,focus:message.focus,status:message.status,observation:message.observation});
  if(result.accepted===false){bridgeLost=true;void reconcile(true).catch(()=>{});}
  return result;
 }
 if(message.op==='create'){
  const result=await native({op:'create',url:sender.url,accept:String(message.accept||'').slice(0,300),source:message.source==='pc'?'pc':'phone'});
  await chrome.storage.session.set({[result.token]:{tab:sender.tab.id,document,at:Date.now()}});return result;
 }
 if(!['status','chunk','cancel'].includes(message.op))throw Error('Unsupported operation');
 const binding=(await chrome.storage.session.get(message.token))[message.token];
 if(!binding||binding.tab!==sender.tab.id||binding.document!==document||Date.now()-binding.at>120000)throw Error('Attachment request expired or changed');
 const result=await native({op:message.op,token:message.token,...(message.op==='chunk'?{offset:message.offset}:{})});
 if(message.op==='cancel')await chrome.storage.session.remove(message.token);
 return result;
})().then(reply).catch(e=>reply({error:e.message}));return true});

chrome.permissions?.onRemoved?.addListener(async()=>{const sites=(await chrome.storage.local.get('sites')).sites||{};for(const pattern of Object.keys(sites))if(!await chrome.permissions.contains({origins:[pattern]}))await setSite(pattern,false).catch(()=>{})});

chrome.runtime.onInstalled?.addListener(()=>{void (async()=>{const sites=(await chrome.storage.local.get('sites')).sites||{};for(const pattern of Object.keys(sites))if(sites[pattern])await setSite(pattern,true).catch(()=>{})})()});
