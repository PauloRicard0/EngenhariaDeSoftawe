import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {BrowserPerformance} from '../static/browser-performance.js';

// Execute the application API wrapper itself. Human review must not appear as
// server latency, and opening the mobile menu must not change the device mode.
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const start=source.indexOf('const performanceMode='),end=source.indexOf('// sections:',start);
assert.ok(start>=0&&end>start);
let clock=0,calls=0,reviewed=false;
const monitor=new BrowserPerformance({clock:()=>clock});
const ctx=vm.createContext({browserPerformance:monitor,tvMode:false,officeWorkspaceView:'boxes',mobile:false,mobileEntry:false,smallScreen:false,route:'actions',
 data:{config:{resources:{people:[{id:'P',name:'Técnico'}]}}},can:()=>false,
 page:()=>ctx.route,matchMedia:()=>({matches:ctx.smallScreen}),
 jsonResponse:async response=>{if(response.error)throw response.error;return response.result;},
 fetch:async(_url,options)=>{
  const payload=JSON.parse(options.body);calls++;
  if(calls===1){clock+=10;return {status:422,error:Object.assign(new Error('Equipe indisponível'),{status:422})};}
  if(payload.action==='crew_alternatives'){clock+=15;return {status:200,result:{options:[['P']]}};}
  clock+=20;assert.deepEqual(payload.people,['P']);return {status:200,result:{ok:true}};
 },
 dialogChoice:async()=>{
  reviewed=true;
  const refused=monitor.events.filter(event=>!event.ok);
  assert.equal(refused.length,1);assert.equal(refused[0].ms,10,'The refused request is closed before choosing a crew');
  clock+=60000;return '0';
 }
});
vm.runInContext(source.slice(start,end),ctx);
const mode=()=>vm.runInContext('performanceMode()',ctx);
assert.equal(mode(),'desktop');ctx.mobile=true;assert.equal(mode(),'desktop','Sidebar state does not classify the device');
ctx.smallScreen=true;ctx.mobile=false;assert.equal(mode(),'mobile');
ctx.smallScreen=false;ctx.mobileEntry=true;assert.equal(mode(),'mobile','The dedicated mobile route remains mobile on wide screens');
ctx.route='office';ctx.mobileEntry=false;assert.equal(mode(),'desktop','The default box list does not mount the 3D scene');
ctx.officeWorkspaceView='3d';assert.equal(mode(),'3d');ctx.tvMode={};assert.equal(mode(),'tv');
ctx.tvMode=false;ctx.route='actions';ctx.mobileEntry=false;
const result=await ctx.api('routine',{action:'resume',version:1});
assert.equal(result.ok,true);assert.equal(reviewed,true);assert.equal(calls,3);
const snapshot=monitor.snapshot();
assert.equal(snapshot.total,3,'Every HTTP attempt is recorded once');
assert.equal(snapshot.rows[0].max_ms,20,'A minute in the crew dialog is excluded from API time');
assert.equal(snapshot.rows[0].errors,1);

monitor.reset();clock=0;ctx.fetch=async()=>{clock+=8;throw new Error('offline');};
await assert.rejects(()=>ctx.api('state'),/offline/);
assert.equal(monitor.snapshot().total,1);assert.equal(monitor.snapshot().rows[0].max_ms,8);
assert.equal(monitor.snapshot().rows[0].errors,1);
console.log('Browser app hooks: viewport/TV/3D modes, bounded request timing excluding human review, one event per attempt: OK');
