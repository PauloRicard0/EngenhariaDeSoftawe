import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {equipmentName,missingEquipmentName} from '../static/fleet-identity.js';
import {validExecutionOS} from '../static/maintenance-dialog.js';
const source=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const tasks=[{id:'2115|1',fleet:'2115',equipment:''},{id:'2115|2',fleet:'2115',equipment:'Nome antigo'},
 {id:'42|1',fleet:'42',equipment:' '},{id:'42|2',fleet:'42',equipment:'Trator 42'},
 {id:'7|1',fleet:'7'},{id:'8|1',fleet:'8',equipment:''}];
const rows=tasks.map(row=>({...row,equipment:row.fleet==='8'?'':'Descrição aprovada'}));
const config={equipment:[{fleet:'2115',equipment:'  Reboque Tasi  '},{fleet:42,equipment:'',archived:false},
 {fleet:'7',equipment:'Nome arquivado',archived:true}]};
const data={config,tasks,baseline:{plan:{rows}}};
const ctx={data,equipmentName,getActual:()=>({}),compareFleetRows:()=>0,plan:()=>rows};
vm.createContext(ctx);
for(const name of ['rowOf','scopeRows','equipmentCatalog','weekScope']){
 const start=source.indexOf('function '+name+'(');
 vm.runInContext(source.slice(start,source.indexOf('\n}',start)+2),ctx);
}
for(const list of [ctx.scopeRows(),ctx.equipmentCatalog(),ctx.weekScope(data.baseline.plan)]){
 for(const row of list)assert.equal(row.equipment,{'2115':'Reboque Tasi','42':'Trator 42','7':'Descrição aprovada','8':''}[row.fleet]);
}
assert.equal(rows[0].equipment,'Descrição aprovada');
assert.equal(tasks[1].equipment,'Nome antigo');
assert.equal(equipmentName(data,2115),'Reboque Tasi');
assert.equal(equipmentName({config:{equipment:[{fleet:'001',equipment:'Frota 001'}]}},1),'');
assert.equal(equipmentName({config:{equipment:[]},tasks:[]},'2115'),'');
assert.equal(equipmentName({...data,config:{equipment:[{fleet:'2115',equipment:'Nome atualizado'}]}},'2115'),'Nome atualizado');
assert.equal(equipmentName(data,'8')||missingEquipmentName,'Nome do equipamento não cadastrado');
for(const value of [null,true,{},12.5,'',0,'000','A DEFINIR','Sem O.S.','Não informada','Pendente','N/A','A'.repeat(121)])assert.equal(validExecutionOS(value),false);
for(const value of [' 221427 ','OT-11/26',123])assert.equal(validExecutionOS(value),true);
console.log('Nome vigente em Frotas, ficha e cronograma, fallback por atividade/baseline, recorte por sessão e O.S. conferidos.');
