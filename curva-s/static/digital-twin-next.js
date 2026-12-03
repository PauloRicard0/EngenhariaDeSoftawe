// Operational overlay for the existing 3D scene and 2D fallback.
import {esc,fmt,date} from './util.js';
const stamp=v=>v?date(v)+' '+v.slice(11,16):'Indeterminada';
const finite=(v)=>Number.isFinite(v)&&v>=0;
export function twinControlModel(data,model){
 const twin=model.twin,now=twin.now,scoped=!!data.scope;
 const boxes=model.boxes.filter(b=>!b.zone).map(b=>{
  const capacity=finite(b.capacity)?b.capacity:0, actual=b.actual||[], confirmed=actual.filter(p=>!p.inferred), suggested=actual.filter(p=>p.inferred);
  const state=twin.byBox.get(b.id),queue=model.realQueue?.get(b.id)||[],estimated=(state?.current||[]).filter(r=>r.end),unknown=confirmed.filter(p=>!(state?.current||[]).some(r=>r.fleet===p.fleet&&r.end));
  const next=(state?.upcoming||[]).find(r=>r.start>now)||null;
  return {id:b.id,label:b.name||b.id,capacity,confirmed:confirmed.length,suggested:suggested.length,unknown:unknown.length,free:scoped?null:Math.max(0,capacity-confirmed.length-suggested.length),queue:queue.length,wait:queue.reduce((n,q)=>Math.max(n,Number(q.minutes)||0),0),issues:state?.issues.length||0,next,estimated:estimated.map(r=>r.end).sort()[0]||null,critical:unknown.length>0||confirmed.length>capacity||b.state==='inativo'};
 });
 const count=k=>boxes.reduce((n,b)=>n+(b[k]??0),0);
 return {boxes,scoped,now,capacity:count('capacity'),confirmed:count('confirmed'),suggested:count('suggested'),free:scoped?null:count('free'),queue:count('queue'),unknown:count('unknown'),issues:twin.issues.length};
}
export function twinFloorLabel(b){if(!b)return '';return b.critical?'SAÍDA ?':b.estimated?'SAÍDA '+b.estimated.slice(11,16):b.suggested?'A CONFIRMAR':b.confirmed?'OCUPADO':b.free===null?'ESCOPO':b.capacity?'LIVRE':'INATIVO';}
export function twinControlPanel(m){
 const k=(name,value,sub='')=>`<div><small>${esc(name)}</small><strong>${value==null?'—':fmt(value,0)}</strong><small>${esc(sub)}</small></div>`;
 const summary=`<div class="twin-live-kpis">${k('Vagas físicas',m.capacity)}${k('Ocupação confirmada',m.confirmed)}${k('A confirmar',m.suggested)}${k('Vagas livres',m.free,m.scoped?'Escopo parcial':'Desconta posições sugeridas')}${k('Frotas na fila',m.queue,'Soma por box')}${k('Saídas indeterminadas',m.unknown)}${k('Impedimentos ativos',m.issues)}</div>`;
 const ranked=[...m.boxes].sort((a,b)=>Number(b.critical)-Number(a.critical)||b.queue-a.queue||b.wait-a.wait||a.label.localeCompare(b.label,'pt-BR'));
 const cards=ranked.map(b=>`<button class="twin-bay-card${b.critical?' twin-bay-critical':''}" type="button" data-action="flow-box-select" data-id="${esc(b.id)}"><span><b>${esc(b.label)}</b><small>${esc(twinFloorLabel(b))}</small></span><div class="twin-bay-slots" aria-label="${b.confirmed} confirmadas, ${b.suggested} sugeridas de ${b.capacity} vagas">${Array.from({length:Math.min(16,b.capacity)},(_,i)=>`<i class="${i<b.confirmed?'confirmed':i<b.confirmed+b.suggested?'suggested':'free'}"></i>`).join('')}</div><small>${b.confirmed}/${b.capacity} confirmadas · ${b.queue} fila${b.wait?' · maior espera '+fmt(b.wait/60,1)+' h':''}</small><small>${b.estimated?'Próxima saída ref.: '+esc(stamp(b.estimated)):b.unknown?'Saída indeterminada':'Sem saída futura identificada'}${b.next?' · Próxima reserva: '+esc(b.next.fleet)+' '+esc(stamp(b.next.start)):''}</small></button>`).join('');
 return `<section class="twin-live-panel panel"><div class="twin-live-head"><div><h2>Situação agora</h2><p class="panel-copy">Posições registradas, filas e reservas futuras. ${m.scoped?'Escopo restrito: não é possível garantir vagas globais.':'Saídas estimadas não autorizam movimentação.'}</p></div><span class="twin-live-clock">Referência ${esc(stamp(m.now))}</span></div>${summary}<details class="twin-bay-fold"><summary>Mapa de capacidade e liberação · ${ranked.length} boxes</summary><div class="twin-bay-grid">${cards||'<p class="empty">Sem boxes cadastrados.</p>'}</div></details></section>`;
}
