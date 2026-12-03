import assert from 'node:assert/strict';
import {openOutboxDatabase} from '../static/outbox-db.js';
import {flushOutbox} from '../static/follow-up.js';
// Deterministic IndexedDB contract double, serializes transactions and injects a commit failure.
function factory(){let snapshot, fail=false, tail=Promise.resolve();const db={objectStoreNames:{contains:()=>true},close(){},transaction(_store,mode){let next,aborted=false;const req={};let tx;
 tx={objectStore:()=>({get:()=>req,put:value=>{next=structuredClone(value);}}),abort(){aborted=true;},error:null};
 tail=tail.then(()=>new Promise(resolve=>queueMicrotask(()=>{req.result=structuredClone(snapshot);req.onsuccess();if(aborted||(mode==='readwrite'&&fail)){fail=false;tx.onabort();}else{if(mode==='readwrite')snapshot=next;tx.oncomplete();}resolve();})));return tx;}};
 return {open(){const req={result:db};queueMicrotask(()=>req.onsuccess());return req;},fail(){fail=true;}};}
const original=[{id:'old',user:'a',database:'d',path:'actual',body:{id:'A',version:1}}];const storage={getItem:k=>k==='pcm.outbox'?JSON.stringify(original):null};
const f=factory(), saved=globalThis.BroadcastChannel;globalThis.BroadcastChannel=undefined;
try{
 const unsupported=await openOutboxDatabase({factory:null,storage});assert.equal(unsupported.healthy(),false);assert.equal(await unsupported.add(original[0]),false);
 const a=await openOutboxDatabase({factory:f,storage}),b=await openOutboxDatabase({factory:f,storage});assert.equal(a.list('a','d').length,1);
 const x={...original[0],id:'next'},y={...original[0],id:'other',user:'b'};assert.deepEqual(await Promise.all([a.add(x),b.add(y)]),[true,true]);await a.refresh();assert.equal(a.list('a','d').length,2);assert.equal(a.list('b','d').length,1);
 f.fail();assert.equal(await a.reject(original[0],'falha'),false);assert.equal(a.healthy(),false);await a.refresh();assert.equal(a.list('a','d').length,2);assert.equal(a.rejected('a','d').length,0);
 assert.equal(await a.reject(original[0],'recusado'),true);const reopened=await openOutboxDatabase({factory:f,storage});assert.equal(reopened.rejected('a','d').length,1);assert.equal(reopened.list('a','d').length,1);
 const sent=await flushOutbox(reopened,'a',async()=>({ok:true}),'d');assert.equal(sent.sent.length,1);assert.equal(reopened.list('a','d').length,0);assert.equal(reopened.list('b','d').length,1);
 console.log('IndexedDB (duplo de contrato): migração, concorrência, falha de commit, rejeição e reenvio — OK');
}finally{globalThis.BroadcastChannel=saved;}
