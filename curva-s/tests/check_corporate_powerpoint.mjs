import assert from 'node:assert/strict';
import {exportRange,exportProjection,corporatePages} from '../static/weekly-powerpoint.js';
const day='2026-11-30',data={config:{calendar:{weekdays:[0,1,2,3,4,5,6],holidays:[],shifts:[['07:30','11:30'],['12:30','16:30']]},equipment:[{fleet:'A',group:'Tratores'}],resources:{people:[{id:'P',team:'T',name:'Técnico',scale:'5x1',cycle_start:'2026-11-25'},{id:'Q',team:'T',name:'Auxiliar'}],teams:[{id:'T',capacity:2,name:'Mecânica'}],boxes:[]}},operational_agenda:{enabled:true}};
const a={id:'A',type:'Reforma',fleet:'A',day,h:4,start:day+'T07:30',end:day+'T11:30',people:['P'],name:'Descrição muito longa '.repeat(50)+'FINAL_INTEGRAL',status:'Programada'};
const projection=exportProjection(data,exportRange('selected',day),null,w=>w===day?[a]:[],(p,d)=>p.id==='Q'||d!==day,day+'T16:00');
const pages=corporatePages(projection);assert(pages.length>1);assert.equal(pages[0].days.length,7);assert.equal(pages[0].team,'Mecânica');
const p=pages.flatMap(x=>x.blocks).filter(b=>b.person.id==='P');assert(p.every(b=>b.cols[0].off==='FOLGA'));assert(p.flatMap(b=>b.cols[0].lines).join(' ').includes('FINAL_INTEGRAL'));assert(p[0].cols[0].lines.includes('FORA DA ESCALA'));assert(pages.every(page=>page.blocks.reduce((s,b)=>s+b.height,0)<=4.8));
const restricted=corporatePages({...projection,restricted:true});assert(restricted.flatMap(x=>x.blocks).every(b=>b.load==='—'));
console.log('Corporativo: semana completa, folga e alerta, descrição integral paginada, ocupação restrita: OK');
