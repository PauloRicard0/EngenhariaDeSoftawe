import assert from 'node:assert/strict';
import {actualDatePayload} from '../static/execution-fields.js';
import {groupDeviationChart} from '../static/group-performance.js';
import {mountReliability} from '../static/reliability.js';

assert.equal(actualDatePayload({actual_start:'2026-12-02',actual_start_time:'07:30'},{}).actual_start,'2026-12-02T07:30');
assert.throws(()=>actualDatePayload({actual_start:'2026-12-02'},{}),/hora/);
assert.match(groupDeviationChart([{name:'Grupo',startGap:0,endGap:0,missingEnd:2}]),/2 entrega/);

const listeners={}, requests=[];
const status={innerHTML:''};
const host={
 isConnected:true,
 setAttribute(){}, removeAttribute(){},
 querySelector(selector){return selector==='[data-rel-query-status]'?status:null;},
 querySelectorAll(){return [];},
 addEventListener(name,fn){listeners[name]=fn;}
};
const api=(path,query)=>new Promise((resolve,reject)=>requests.push({path,query,resolve,reject}));
const mounted=mountReliability(host,{api,can:()=>false,isAdmin:()=>false});
const newer=listeners.click({target:{closest:s=>s==='[data-rel-preset]'?{dataset:{relPreset:'30'}}:null}});
assert.deepEqual(requests.map(({path,query})=>[path,query.preset]),[['reliability','90'],['reliability','30']]);
requests[1].resolve({report:null});
await newer;
const latest=host.innerHTML;
assert.match(latest,/Nenhuma O.S./);
assert.equal(status.innerHTML,'');
requests[0].reject(Error('resposta antiga'));
await mounted;
assert.equal(host.innerHTML,latest);
assert.equal(status.innerHTML,'');
const {rankingCSV}=await import('../static/reliability.js');
const csv=rankingCSV({rankings:{availability:[{equipment:'=A1',group:'A;"B"',availability:0,stopped:-2.5}]}},'availability');
assert.ok(csv.includes('"\'=A1";"A;""B"""'));
assert.ok(csv.includes('"-2,5"'));
assert.ok(csv.includes('"0"'));
