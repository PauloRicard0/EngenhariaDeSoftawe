import {esc,fmt} from './util.js';

function fleetInQueue(entry){
 const marker=entry.awaiting_entry?'<small class="plant-queue-marker plant-queue-confirm">A confirmar</small>':
  entry.estimated?'<small class="plant-queue-marker">Estimativa</small>':'';
 return `<li data-fleet="${esc(entry.fleet)}"><span>${esc(entry.fleet)}</span>${marker}</li>`;
}

export function plantQueuePanel(flows,{selectedBox='',television=false,boxName=id=>id}={}){
 const boxes=flows.filter(({waiting})=>waiting.length).map(({box,waiting})=>{
  const name=esc(boxName(box.id)),id=esc(box.id);
  const canSelect=!television&&!box.missing&&box.positionIds?.length;
  const boxLabel=canSelect?`<button type="button" class="plant-queue-box-name" data-action="plant-queue-box" data-id="${id}" data-office-focus="plant-queue-box-${id}" aria-pressed="${selectedBox===box.id}">${name}</button>`:`<strong class="plant-queue-box-name">${name}</strong>`;
  return `<li class="plant-queue-box" data-box="${id}"><div class="plant-queue-box-head">${boxLabel}<span>${fmt(waiting.length,0)} em fila</span></div>
   ${box.missing?'<small class="plant-queue-marker">Destino indisponível</small>':''}
   <ol class="plant-queue-fleets" role="list" aria-label="Frotas em espera">${waiting.map(fleetInQueue).join('')}</ol></li>`;
 });
 return `<section class="plant-queue" aria-label="Fila por box"><h3>Fila por box</h3>${boxes.length?
  `<div class="plant-queue-scroll" role="region" aria-label="Boxes com fila" tabindex="0"><ul class="plant-queue-boxes" role="list">${boxes.join('')}</ul></div>`:
  '<p class="plant-queue-empty">Sem fila neste recorte.</p>'}</section>`;
}
