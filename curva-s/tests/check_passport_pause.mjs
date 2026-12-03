import assert from 'node:assert/strict';
import {passportDetails} from '../static/fleet-passport.js';

const activity = {id: 'A|3', stage: '3', status: 'Em andamento', pct: 10, people: ['P']};
const render = (paused, productive) => passportDetails({
  fleet: 'A', activities: [{...activity, paused, productive}],
  routine: [{type: 'Preventiva', stages: [{...activity, paused}]}],
  physical_position: {box: 'REBOQUES'}
});
const paused = render(true, false);
assert.match(paused, /Em execução<\/small><strong>0<\/strong>/);
assert.equal((paused.match(/Pausada/g) || []).length, 2);
assert.equal((paused.match(/Equipe liberada desta etapa/g) || []).length, 2);
assert.match(paused, /REBOQUES/);
const running = render(false, true);
assert.match(running, /Em execução<\/small><strong>2<\/strong>/);
assert.doesNotMatch(running, /Pausada|Equipe liberada desta etapa/);

const routineOnly=passportDetails({fleet:'A',activities:[],routine:[{type:'Corretiva',stages:[
 {name:'Inspeção',status:'Em andamento',pct:40},
 {status:'Em andamento',paused:true},{status:'Em andamento',impediment:'Peça'},
 {status:'Programada'},{status:'Encerrada'},{status:'Cancelada'}
]}]});
assert.match(routineOnly,/Em execução<\/small><strong>1<\/strong>/);
assert.match(routineOnly,/Atividades encerradas<\/small><strong>1 \/ 5<\/strong>/);
assert.match(routineOnly,/Impedimentos ativos<\/small><strong>1<\/strong>/);
const dated=passportDetails({fleet:'A',
 activities:[{status:'Em andamento',archived:true,productive:true}],
 routine:[{type:'Preventiva',stages:[{status:'Em andamento',execution:'waiting',productive:false}]}]});
assert.match(dated,/Em execução<\/small><strong>0<\/strong>/);

const position = p => passportDetails({fleet:'A',physical_position:p});
assert.match(position({box:'CAL',inferred:true}),/CAL · Entrada a confirmar/);
assert.doesNotMatch(position({box:'CAL',inferred:true}),/Presença confirmada/);
assert.match(position({reconciliation:true,box:'',claimed_boxes:['A','B']}),/Conferir presença física/);
assert.match(position({box:'M',stamp:'2026-11-26T01:30:00+00:00'}),/25\/11\/2026,? 22:30/);
assert.match(position({box:'',stamp:'2026-11-26T01:30:00+00:00'}),/Fora do box · saída registrada/);
assert.match(position(null),/Sem posição registrada/);
assert.doesNotMatch(paused,/data-action="maintenance-manage"/);

const waiting=passportDetails({fleet:'2115',physical_position:null},
 {queue:[{box:'TRANSBORDOS',rank:1,total:1,reason:'Aguarda janela operacional'}]});
assert.match(waiting,/Sem posição registrada/);
assert.match(waiting,/Fila operacional<\/small><strong>TRANSBORDOS<\/strong><small>1ª de 1 · Aguarda janela operacional/);
assert.doesNotMatch(waiting,/Presença confirmada/);
