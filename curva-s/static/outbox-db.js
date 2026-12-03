/* Durable offline queue. IndexedDB serializes writers even without Web Locks.
   A single snapshot transaction preserves pending/rejected transitions. */
import {createOutbox} from './follow-up.js';
const KEY='pcm.outbox', STORE='queue', RECORD='snapshot';
const empty=()=>({schema:2,pending:[],rejected:[]});
function valid(s){return s?.schema===2&&Array.isArray(s.pending)&&Array.isArray(s.rejected);}
function legacy(storage){
 const raw=JSON.parse(storage.getItem(KEY)||'[]');
 if(valid(raw))return raw;
 const rejected=JSON.parse(storage.getItem(KEY+'.rejected')||'[]');
 if(!Array.isArray(raw)||!Array.isArray(rejected))throw Error('Fila legada inválida');
 return {schema:2,pending:raw,rejected};
}
function memory(snapshot){let value=JSON.stringify(snapshot);return {getItem:()=>value,setItem:(_,v)=>{value=v;},snapshot:()=>JSON.parse(value)};}
function open(factory){return new Promise((resolve,reject)=>{
 const req=factory.open('pcm-offline',1);let settled=false;
 const fail=()=>{settled=true;reject(req.error||Error('IndexedDB indisponível'));};
 req.onupgradeneeded=()=>{if(!req.result.objectStoreNames.contains(STORE))req.result.createObjectStore(STORE);};
 req.onerror=fail;req.onblocked=()=>{settled=true;reject(Error('Feche outras abas do PCM'));};
 req.onsuccess=()=>{if(settled)req.result.close();else resolve(req.result);};
});}
export async function openOutboxDatabase({factory=globalThis.indexedDB,storage,notify=()=>{}}={}){
 // Never resume an obsolete legacy snapshot after a previous IndexedDB migration.
 // An unsupported/blocked browser can still submit online, but cannot promise durable offline writes.
 let db, cache=empty(), healthy=false, channel;
 const readCache=()=>createOutbox(memory(cache));
 const transaction=(mode,fn)=>new Promise((resolve,reject)=>{
  let tx, next, result;
  try{tx=db.transaction(STORE,mode);const store=tx.objectStore(STORE),req=store.get(RECORD);
   req.onsuccess=()=>{try{const snapshot=req.result===undefined?legacy(storage):req.result;
    if(!valid(snapshot))throw Error('Fila inválida');
    const mem=memory(snapshot);result=fn?.(createOutbox(mem));next=mem.snapshot();
    if(mode==='readwrite'){if(result===false)throw Error('Mutação recusada');store.put(next,RECORD);}
   }catch{tx.abort();}};
   tx.oncomplete=()=>{cache=next;healthy=true;resolve(result??true);};
   tx.onabort=tx.onerror=()=>{healthy=false;reject(tx.error||Error('Falha de armazenamento'));};
  }catch(e){healthy=false;reject(e);}
 });
 const refresh=async()=>{try{await transaction('readonly');return true;}catch{return false;}};
 const change=async(method,...args)=>{try{await transaction('readwrite',box=>box[method](...args));}catch{return false;}try{channel?.postMessage('changed');}catch{/* notification is not the transaction */}return true;};
 try{if(!factory)throw Error('IndexedDB indisponível');db=await open(factory);db.onversionchange=()=>{db.close();healthy=false;notify();};
  await transaction('readwrite'); // migration: copy legacy, never delete source
  if(globalThis.BroadcastChannel){channel=new BroadcastChannel('pcm-offline-queue');channel.onmessage=async()=>{await refresh();notify();};}
 }catch{healthy=false;}
 const api={healthy:()=>healthy,list:(...args)=>readCache().list(...args),rejected:(...args)=>readCache().rejected(...args),refresh};
 for(const method of ['add','remove','patch','reject','dismiss','advance','acknowledge'])api[method]=(...args)=>change(method,...args);
 return api;
}
