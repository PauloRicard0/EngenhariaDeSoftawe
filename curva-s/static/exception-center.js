import {esc} from './util.js';
// The backend snapshot is permission filtered. Never infer missing records as globally available.
export function exceptions(data){
 const groups=new Map();
 const add=(type,fleet,detail)=>{const key=type+'|'+fleet;if(!groups.has(key))groups.set(key,{type,fleet,detail});};
 const tasks=new Map((data.tasks||[]).map(t=>[t.id,t]));
 const active=new Set();
 for(const [id,r] of Object.entries(data.actual||{})){
  const t=tasks.get(id);if(!t||r.status!=='Em andamento')continue;
  if(r.block)add('Impedimento',t.fleet,r.block);
  if(!r.paused&&(!r.block||r.block_scope==='partial'))active.add(t.fleet);
 }
 for(const o of data.routine_orders||[])for(const s of o.stages||[]){
  if(s.impediment&&s.status==='Em andamento')add('Impedimento',o.fleet,s.impediment);
  if(s.exit_pending)add('Saída física pendente',o.fleet,s.name||'Rotina');
  if(s.status==='Em andamento'&&!s.paused&&!s.impediment)active.add(o.fleet);
 }
 for(const x of data.box_pending_exits||[])add('Saída física pendente',x.fleet,x.box||'');
 // If routine data is omitted for this profile, do not classify a physical visit as idle.
 if(Array.isArray(data.routine_orders))for(const [fleet,p] of Object.entries(data.box_positions||{})){
  if(p.reconciliation)add('Conferir presença física',fleet,(p.claimed_boxes||[]).join(' / '));
  if(p.box&&!p.inferred&&!active.has(fleet))add('Box sem execução identificada',fleet,p.box);
 }
 for(const e of data.delivery_projection?.fleets||[])if(e.delta_days>0)add('Entrega após prazo previsto',e.fleet,e.reason||'Projeção operacional');
 return [...groups.values()].sort((a,b)=>a.type.localeCompare(b.type,'pt-BR')||a.fleet.localeCompare(b.fleet,'pt-BR',{numeric:true}));
}
export function exceptionPanel(data,canFleet,fleets,title='Exceções operacionais',extra=''){
 const rows=exceptions(data).filter(row=>!fleets||fleets.has(row.fleet));
 const urgency=['Conferir presença física','Impedimento','Saída física pendente','Box sem execução identificada','Entrega após prazo previsto'];
 rows.sort((a,b)=>urgency.indexOf(a.type)-urgency.indexOf(b.type));
 const table=items=>`<div class="table-wrap"><table><thead><tr><th scope="col">Frota</th><th scope="col">Situação</th><th scope="col">Motivo</th>${canFleet?'<th scope="col">Ação</th>':''}</tr></thead>
  <tbody>${items.map(r=>`<tr><th scope="row">${esc(r.fleet)}</th><td>${esc(r.type)}</td><td>${esc(r.detail)||'—'}</td>${canFleet?`<td><button type="button" class="btn secondary" data-action="fleet-drawer" data-id="${esc(r.fleet)}">Consultar</button></td>`:''}</tr>`).join('')}</tbody></table></div>`;
 return `<section class="panel pcm-exceptions exec-decision"><div class="panel-head"><h2>${esc(title)}</h2><small>${rows.length} ocorrências operacionais${data.scope?' · escopo restrito':''}</small></div>
  ${rows.length?table(rows.slice(0,5)):'<p class="empty">Nenhuma exceção operacional identificada neste recorte.</p>'}
  ${rows.length>5?`<details><summary>Consultar mais ${rows.length-5} ocorrências</summary>${table(rows.slice(5))}</details>`:''}
  ${extra}</section>`;
}
