/* Bounded telemetry for this tab only. No payloads, account names, URLs, hashes or tokens.
   It does not send data to a server or write persistent browser storage. */
const KINDS=new Set(['api','state','render','refresh','load','transfer','longtask','navigation']);
const PAGES=new Set(['executive','actions','completed','planning','summary','plano-aprovado','week','gantt','curve','office','costs','reliability','resources','finance','settings','layout','plant','history','performance','security','state','automatic','manual','initial','document','assets','request']);
const API_ROUTES=new Set(('state performance security actual location routine operational-agenda box-time physical costs reliability finance cost-plan cost-import cost-preview reliability-preview reliability-import reliability-settings reliability-clear config task equipment user user-status location-audit substitution replan commitment approve planning-order layout plant targets group-owners schedule forecast history accounts devices').split(' '));
const MODES=new Set(['desktop','mobile','tv','3d','tab']);
const finite=(v,fallback=0)=>Number.isFinite(Number(v))?Number(v):fallback;
const rounded=v=>Math.round(v*10)/10;
function labelFor(kind,label){
 const clean=String(label||'').replace(/^\/api\//,'').split(/[?#/]/,1)[0];
 return (kind==='transfer'&&clean==='assets')||(kind==='api'||kind==='transfer'?API_ROUTES:PAGES).has(clean)?clean:kind==='api'||kind==='transfer'?'request':'initial';
}
export class BrowserPerformance {
 constructor({clock=()=>globalThis.performance?.now?.()??Date.now(),windowMs=300000,limit=500}={}){
  this.clock=clock;this.windowMs=windowMs;this.limit=Math.max(1,Math.min(2000,limit));this.events=[];this.started=clock();this.total=0;this.truncatedUntil=0;
 }
 start(kind,label,options={}){
  if(!KINDS.has(kind))return null;
  return {kind,label:labelFor(kind,label),mode:MODES.has(options.mode)?options.mode:'desktop',at:this.clock()};
 }
 finish(token,{ok=true,bytes=null,status=null,duration=null}={}){
  if(!token||!KINDS.has(token.kind)||!Number.isFinite(token.at))return;
  const at=this.clock();this.prune(at);
  if(this.events.length>=this.limit){const removed=this.events.shift();this.truncatedUntil=Math.max(this.truncatedUntil,removed.at+this.windowMs);}
  this.events.push({at,kind:token.kind,label:labelFor(token.kind,token.label),mode:MODES.has(token.mode)?token.mode:'desktop',
   ms:Math.max(0,duration==null?at-token.at:finite(duration)),ok:ok!==false,
   bytes:bytes==null?null:Math.max(0,finite(bytes)),status:Number.isInteger(status)&&status>=100&&status<=599?status:null});
  this.total++;
 }
 prune(at=this.clock()){while(this.events.length&&this.events[0].at<=at-this.windowMs)this.events.shift();}
 snapshot(){
  const now=this.clock();this.prune(now);const groups=new Map();
  for(const event of this.events){const key=[event.kind,event.label,event.mode].join('|');if(!groups.has(key))groups.set(key,[]);groups.get(key).push(event);}
  const rows=[...groups.values()].map(events=>{const times=events.map(e=>e.ms).sort((a,b)=>a-b),first=events[0];return {
   kind:first.kind,label:first.label,mode:first.mode,count:events.length,errors:events.filter(e=>!e.ok).length,
   mean_ms:rounded(times.reduce((n,x)=>n+x,0)/times.length),p95_ms:rounded(times[Math.ceil(times.length*.95)-1]),max_ms:rounded(times.at(-1)),
   bytes:events.some(e=>e.bytes!=null)?events.reduce((n,e)=>n+(e.bytes||0),0):null};}).sort((a,b)=>b.p95_ms-a.p95_ms||a.label.localeCompare(b.label));
  return {window_seconds:this.windowMs/1000,retained:this.events.length,limit:this.limit,total:this.total,truncated:now<this.truncatedUntil,
   observed_seconds:Math.max(0,Math.round((now-this.started)/1000)),rows};
 }
 reset(){this.events=[];this.started=this.clock();this.total=0;this.truncatedUntil=0;}
}
export const browserPerformance=new BrowserPerformance();
let stopObservation;
export function observeBrowserPerformance({performance=globalThis.performance,Observer=globalThis.PerformanceObserver,origin=globalThis.location?.origin}={}){
 if(stopObservation)return stopObservation;
 const observers=[];
 const consume=entries=>{for(const entry of entries){
  if(entry.entryType==='navigation')browserPerformance.finish(browserPerformance.start('navigation','document',{mode:'tab'}),{duration:entry.duration,bytes:entry.transferSize});
  if(entry.entryType==='longtask')browserPerformance.finish(browserPerformance.start('longtask','document',{mode:'tab'}),{duration:entry.duration});
  if(entry.entryType==='resource'){
   let resource;try{resource=new URL(entry.name);}catch{continue;}
   if(resource.origin!==origin)continue;
   const route=resource.pathname.startsWith('/api/')?resource.pathname.slice(5):'assets';
   browserPerformance.finish(browserPerformance.start('transfer',route,{mode:'tab'}),{duration:entry.duration,bytes:entry.encodedBodySize||entry.transferSize||null});
  }
 }};
 if(Observer){for(const type of ['navigation','resource','longtask']){
  if(Observer.supportedEntryTypes&&!Observer.supportedEntryTypes.includes(type))continue;
  try{const observer=new Observer(list=>consume(list.getEntries()));observer.observe({type,buffered:true});observers.push(observer);}catch{ /* Unsupported observer: no effect on the application. */ }
 }}else if(performance?.getEntriesByType){consume(performance.getEntriesByType('navigation'));}
 stopObservation=()=>{for(const observer of observers)observer.disconnect();stopObservation=null;};
 return stopObservation;
}
