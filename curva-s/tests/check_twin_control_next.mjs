import assert from 'node:assert/strict';
import {twinControlModel,twinControlPanel,twinFloorLabel} from '../static/digital-twin-next.js';
const now='2026-11-30T08:00:00';
const model={twin:{now,issues:[],byBox:new Map([['M',{current:[{fleet:'A',end:'2026-11-30T11:30:00'}],upcoming:[{fleet:'B',start:'2026-11-30T12:30:00'}],issues:[]}],['E',{current:[],upcoming:[],issues:[]}]])},boxes:[{id:'M',name:'Mecânica',capacity:3,actual:[{fleet:'A'},{fleet:'C',inferred:true}]},{id:'E',name:'Elétrica',capacity:2,actual:[{fleet:'D'}]}],realQueue:new Map([['M',[{minutes:60}]]])};
const result=twinControlModel({},model);
assert.equal(result.capacity,5);assert.equal(result.confirmed,2);assert.equal(result.suggested,1);assert.equal(result.free,2);assert.equal(result.unknown,1);assert.equal(result.queue,1);assert.equal(twinFloorLabel(result.boxes[1]),'SAÍDA ?');assert.match(twinControlPanel(result),/Próxima saída ref./);
const restricted=twinControlModel({scope:{}},model);assert.equal(restricted.free,null);assert.equal(restricted.boxes[0].free,null);assert.match(twinControlPanel(restricted),/Escopo restrito/);
console.log('Gêmeo digital: ocupação registrada/sugerida, filas, saída indeterminada e escopo: OK');
