import {esc,fmt} from './util.js';

export function columns(items,{unit='%',limit=100,target=null}={}){
 if(!items.some(x=>Number.isFinite(x.value)))return '<p class="empty">Sem dados no período.</p>';
 const max=limit??Math.max(1,...items.map(x=>x.value||0));
 const scale=v=>Math.max(0,Math.min(100,100*v/max));
 return `<div class="rel-columns" data-rel-tv-rows aria-label="Valores em ${unit}">${items.map(({label,value,target:itemTarget,fleet})=>{
  const known=Number.isFinite(value), text=known?fmt(value,1)+unit:'—';
  const effectiveTarget=itemTarget??target;
  const caption=fleet?`<button type="button" class="rel-fleet-link no-print" data-rel-fleet="${esc(fleet)}" aria-label="Filtrar o painel por ${esc(fleet)} e ver histórico de O.S.">${esc(label)}</button><b class="rel-fleet-print">${esc(label)}</b>`:`<b>${esc(label)}</b>`;
  return `<div class="rel-col" title="${esc(label)} · ${esc(text)}${effectiveTarget!=null?' · meta '+fmt(effectiveTarget,1)+'%':''}"><span>${text}</span><div class="rel-col-track">${known?`<i style="height:${scale(value)}%"></i>`:''}${effectiveTarget!=null?`<em style="bottom:${scale(effectiveTarget)}%"></em>`:''}</div>${caption}</div>`;
 }).join('')}</div>${items.some(item=>item.target!=null)?'<small class="rel-target">Traços: meta aplicável ao grupo e à vigência de cada coluna.</small>':target!=null?`<small class="rel-target">Meta ${fmt(target,1)}%</small>`:''}`;
}

export const FLEET_PAGE_SIZE=10;
export function fleetPageCount(report){
 return Math.max(1,Math.ceil((report.fleet_availability||[]).filter(x=>Number.isFinite(x.availability)).length/FLEET_PAGE_SIZE));
}
export function fleetPanel(report,ascending=false,page=0,interactive=true,context=''){
 const rows=[...(report.fleet_availability||[])].filter(x=>Number.isFinite(x.availability)).sort((a,b)=>(ascending?1:-1)*(a.availability-b.availability)||String(a.equipment).localeCompare(String(b.equipment),'pt-BR',{numeric:true}));
 const size=FLEET_PAGE_SIZE, pages=fleetPageCount(report), current=Math.min(pages-1,Math.max(0,page)), start=current*size;
 const sort=interactive?`<label class="no-print">Ordem dos equipamentos <select data-rel-sort><option value="desc">Maior para menor</option><option value="asc"${ascending?' selected':''}>Menor para maior</option></select></label>`:'';
 return `<section class="panel rel-fleet-page" data-rel-fleet-page="${current}" aria-label="Disponibilidade por equipamento · página ${current+1} de ${pages}"><div class="panel-head"><h2>Disponibilidade por equipamento</h2>${sort}</div>${context?`<p class="rel-page-context">${esc(context)}</p>`:''}<small>${ascending?'Menor para maior':'Maior para menor'} · ${rows.length?start+1:0}–${Math.min(start+size,rows.length)} de ${rows.length} · Página ${current+1}/${pages}</small>${columns(rows.slice(start,start+size).map(x=>({label:x.equipment,value:x.availability,target:x.target})),{target:report.target})}${interactive&&pages>1?`<nav class="actions rel-pagination" aria-label="Páginas de equipamentos"><button type="button" class="btn secondary btn-compact" data-rel-page="${current-1}" ${current===0?'disabled':''}>Anterior</button><span role="status">${current+1} de ${pages}</span><button type="button" class="btn secondary btn-compact" data-rel-page="${current+1}" ${current===pages-1?'disabled':''}>Próxima</button></nav>`:''}</section>`;
}

// The TV layout paginates these complete panels; the separate Top 10 stays a ranking.
export function fleetPresentation(report,ascending=false,context=''){
 return Array.from({length:fleetPageCount(report)},(_,page)=>fleetPanel(report,ascending,page,false,context)).join('');
}
