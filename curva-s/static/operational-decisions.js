import {esc, date, fmt} from './util.js';

const stamp = value => value ? date(value.slice(0,10))+' '+value.slice(11,16) : 'Indeterminada';
const names = values => new Map((values||[]).map(item=>[item.id,item.name||item.id]));

export function compareOptions(options, reference, resources) {
  const people = names(resources.people), boxes = names(resources.boxes);
  return '<section class="agenda-options"><h4>Alternativas validadas</h4>'+options.map((option,index)=>{
    const entry = option.entry, rows = entry.rows||[];
    const delta = Number.isFinite(option.impact?.delivery_delta_minutes)?option.impact.delivery_delta_minutes/60:(Date.parse(entry.end+'-03:00')-Date.parse(reference+'-03:00'))/3600000;
    const difference = !Number.isFinite(delta) ? '' : delta===0 ? 'Mesmo término' :
      fmt(Math.abs(delta),1)+' h corridas '+(delta>0?'depois':'antes')+' da referência';
    const crew = [...new Set(rows.flatMap(row=>row.people||[]))].map(id=>people.get(id)||id);
    const places = [...new Set(rows.map(row=>row.box).filter(Boolean))].map(id=>boxes.get(id)||id);
    return `<button class="agenda-option" data-routine="choose-alternative" data-index="${index}">
      <b>${index+1}. ${esc((option.criteria||[]).join(' · '))}</b>
      <span>${esc(stamp(entry.start))} → ${esc(stamp(entry.end))}</span><small>${esc(difference)}</small>
      <small>Boxes · ${esc(places.join(', ')||'Sem box')}</small><small>Executantes · ${esc(crew.join(', ')||'A definir')}</small>
      <small>${entry.changed_crews||0} etapas com troca de equipe</small>${option.impact?`<small>Outras reservas deslocadas: ${esc(option.impact.other_reservations_displaced)}</small>`:''}</button>`;
  }).join('')+'<p>Selecione uma alternativa para conferir as etapas antes de reservar.</p></section>';
}

export function admissionDetail(data,fleet,id,live) {
  const resources=data.config.resources, people=names(resources.people), boxes=names(resources.boxes);
  const position=data.positions?.[fleet], entry=data.operational_agenda?.entries?.[fleet];
  const row=entry?.rows?.find(row=>row.id===id);
  const candidate=Object.values(data.box_admission||{}).flatMap(box=>box.operational||[])
    .find(item=>item.fleet===fleet&&(!id||item.planned_id===id));
  const assigned=row?.people||data.baseline?.plan?.rows?.find(item=>item.id===id)?.people||[];
  const report=data.actual?.[id];
  const stops=(report?.impediment_history||[]).filter(event=>!event.legacy_start_unknown&&Number.isFinite(event.hours));
  const conflicts=[];
  for(const other of live) for(const service of other.services){
    if(service.id===id||service.paused||service.exit_pending||service.released)continue;
    for(const person of service.people||[]) if(assigned.includes(person))
      conflicts.push([people.get(person)||person,other.fleet,service.name].join(' · '));
  }
  const exit=(data.box_pending_exits||[]).find(item=>item.fleet===fleet);
  const hours=data.box_activity_hours?.[fleet]?.[row?.box||position?.box];
  return `<div class="agenda-reservation"><b>${position?.box?'Entrada registrada · '+esc(boxes.get(position.box)||position.box):'Sem entrada física registrada'}</b>
    <p>${esc(candidate?.entry_reason||(candidate?.can_enter?'Entrada liberada para confirmação':row&&!entry?.unresolved?'Janela reservada · '+stamp(row.start):'Sem reserva operacional · a entrada será validada pelos recursos reais'))}</p>
    ${candidate?.schedule_advisory?'<p class="panel-copy">'+esc(candidate.schedule_advisory)+'</p>':''}
    ${candidate?.team_repairable&&id?'<button type="button" class="btn primary" data-action="actual-edit" data-source="agenda" data-id="'+esc(id)+'">Revisar equipe e iniciar</button>':''}
    ${conflicts.length?'<p class="amber">Executante em atividade · '+esc(conflicts.join(' / '))+'</p>':''}
    ${exit?'<p>Aguardando saída física · '+fmt(exit.waiting_hours,1)+' h</p>':''}
    ${report?.tracked_hh!=null?'<p>Mão de obra apontada na etapa · '+fmt(report.tracked_hh,1)+' HH</p>':''}
    ${stops.map(event=>'<p>Impedimento registrado · '+esc(event.reason)+' · '+fmt(event.hours,1)+' h úteis ('+(event.scope==='partial'?'parcial':'total')+')</p>').join('')}
    ${hours?.actual!=null?'<p>Execução estimada da frota neste box · '+fmt(hours.actual,1)+' h ('+hours.measured+' etapas com duração calculável)</p>':''}
    ${candidate&&!candidate.can_enter?'<small>O motivo é o observado agora. A duração da espera por motivo depende do registro de início e fim.</small>':''}</div>`;
}

export function handover(events, exits) {
  const rows=events.map(event=>`<li><a href="#frota=${encodeURIComponent(event.fleet)}">${esc(event.fleet)}</a> · ${esc(event.label)} · ${esc(stamp(event.time))}</li>`);
  for(const exit of exits)rows.push(`<li><a href="#frota=${encodeURIComponent(exit.fleet)}">${esc(exit.fleet)}</a> · Confirmar saída física · ${fmt(exit.waiting_hours,1)} h de espera</li>`);
  return `<details class="agenda-review-alert"><summary>Passagem de turno · últimas 8 h e saídas pendentes</summary>${rows.length?'<ul>'+rows.join('')+'</ul>':'<p>Sem ocorrências registradas nesta janela.</p>'}</details>`;
}
