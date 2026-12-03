import assert from 'node:assert/strict';
import fs from 'node:fs';
import {buildWeeklyPdf} from '../static/weekly-pdf.js';
import {exportRange,exportProjection} from '../static/weekly-powerpoint.js';
import {scheduleRows,worksOn} from '../static/routine-ui.js';
const day='2026-11-30',r={id:'A',type:'Corretiva',fleet:'7',day,h:1,start:day+'T07:30',end:day+'T08:30',people:['P'],box:'B',name:'Limpeza dos tanques',status:'Programada',os:'A DEFINIR'};
const data={today:day,config:{calendar:{weekdays:[0,1,2,3,4],holidays:[],shifts:[['07:30','11:30'],['12:30','16:30']]},equipment:[{fleet:'7',group:'Motobomba'}],resources:{people:[{id:'P',team:'T',name:'Técnico'}],teams:[{id:'T',name:'Irrigação',capacity:1}],boxes:[{id:'B',capacity:1}]}},operational_agenda:{enabled:true},agenda_commitments:[]};
const p=exportProjection(data,exportRange('selected',day),{type:'Todas'},()=>[r],worksOn,day+'T12:00');
const pdf=Buffer.from(buildWeeklyPdf(p));assert.ok(pdf.toString().startsWith('%PDF-1.4'));assert.ok(pdf.toString().includes('/Count 3'));assert.ok(pdf.toString().includes(Buffer.from('Limpeza','latin1').toString('hex')));assert.ok(pdf.toString().includes('xref'));
const filtered=exportProjection({...data,scope:{group:'Motobomba'}},exportRange('selected',day),{type:'Todas'},()=>[],worksOn,day+'T12:00');assert.ok(buildWeeklyPdf(filtered).length>1000);
if(process.env.PCM_PDF_STATE){const d=JSON.parse(fs.readFileSync(process.env.PCM_PDF_STATE,'utf8'));const filters={type:'Todas',team:process.env.PCM_PDF_TEAM||''};const rows=(w,f)=>scheduleRows(d,w,f,filters);const q=exportProjection(d,exportRange('selected',day),filters,rows,worksOn,day+'T11:59');console.log('Backup: linhas',q.rows.length,'frotas',q.fleetCount,'equipes',q.teams.length,'compromissos',q.commitments.length);assert.ok(q.rows.some(r=>r.fleet==='7'));fs.writeFileSync(process.env.PCM_PDF_OUT,buildWeeklyPdf(q));}
console.log('PDF: estrutura, texto português, projeção de agenda e recorte restrito OK');
