// Dias sem execução de uma etapa em vários dias (cura, peça, terceiro, folga do executante).
// A frota continua no box nesses dias; os executantes ficam livres e o dia não conta HH.
import {esc,add,date} from './util.js';
import {officeOpen} from './resource-calendar.js';

export function innerDays(config,stage){
 const a=String(stage.start||'').slice(0,10),b=String(stage.end||'').slice(0,10);
 if(!a||!b||b<=a)return [];
 const days=[];for(let d=add(a,1);d<b&&days.length<90;d=add(d,1))if(officeOpen(config.calendar,d))days.push(d);
 return days;
}

export function skipDaysField(config,stage,i,{equipment=true}={}){
 const days=innerDays(config,stage), chosen=new Set(stage.skip_days||[]);
 const hidden=`<input type="hidden" name="skip_days" value="${esc(JSON.stringify([...chosen].filter(d=>days.includes(d))))}">`;
 if(!stage.multi_shift||!days.length)return `<div class="routine-wide skip-days">${hidden}<small class="panel-copy">Atividade que pula dias? Marque “vários turnos ou dias” e defina um intervalo com dias no meio para escolher os dias sem execução.</small></div>`;
 return `<div class="routine-wide skip-days">${hidden}<b>Dias sem execução</b> <small class="panel-copy">${equipment?'A frota continua reservada no box; os executantes ficam livres nesses dias.':'Os executantes ficam livres nesses dias.'}</small>
  <div class="skip-chips" role="group" aria-label="Dias sem execução">${days.map(d=>`<button type="button" class="skip-chip" data-skip-day="${d}" data-skip-index="${i}" aria-pressed="${chosen.has(d)}">${esc(new Date(d+'T12:00:00').toLocaleDateString('pt-BR',{weekday:'short'}).replace('.',''))} ${date(d).slice(0,5)}</button>`).join('')}
  <button type="button" class="btn secondary" data-skip-off="${i}" title="Marca os dias em que algum executante selecionado está de folga ou ausente">Pular folgas dos executantes</button></div>
  ${chosen.size?`<small class="panel-copy">${chosen.size} dia(s) sem execução: o término deve cobrir o serviço nos demais dias. Use “Calcular término pelo backlog” para recalcular.</small>`:''}</div>`;
}

export function toggleSkip(stage,day){
 const set=new Set(stage.skip_days||[]);set.has(day)?set.delete(day):set.add(day);stage.skip_days=[...set].sort();
}

export function skipOffDays(config,stage,works){
 const people=config.resources.people.filter(p=>(stage.people||[]).includes(p.id));
 if(!people.length)return 0;
 const off=innerDays(config,stage).filter(d=>people.some(p=>!works(p,d,config)));
 stage.skip_days=[...new Set([...(stage.skip_days||[]),...off])].sort();
 return off.length;
}
