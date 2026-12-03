import {esc} from './util.js';
export function dateConfirmationText(body,recordedDateTime){
 const list=items=>'<ul class="confirm-list">'+items.map(item=>'<li>'+item+'</li>').join('')+'</ul>';
 if(body.date_review){
  const review=body.date_review;
  const windowText=v=>v?recordedDateTime(v[1])+' a '+recordedDateTime(v[2])+' · '+v[3]+' · '+v[4].join(', '):'Sem reserva';
  return list(Object.entries(review.dates).map(([k,v])=>esc((k==='actual_start'?'Início real':'Fim real')+' · '+recordedDateTime(v[0])+' → '+(v[1]?recordedDateTime(v[1]):'Removido'))))+
   (review.reservations.length?list(review.reservations.map(r=>esc(r.id+' · '+windowText(r.before)+' → '+windowText(r.after)))):'<p>Nenhuma reserva operacional muda.</p>')+
   (review.issue?'<p role="alert">'+esc(review.issue)+'</p>':'')+
   (body.schedule?.length?list(body.schedule.map(i=>esc(i.label+' · '+i.reason))):'')+(body.future?.length?'<p>Data futura: '+esc(body.future.join(', '))+'</p>':'');
 }
 return (body.schedule?.length?'<p>Fora do expediente cadastrado:</p>'+list(body.schedule.map(item=>'<b>'+esc(item.label)+'</b> '+esc(recordedDateTime(item.stamp))+' '+esc(item.reason))):'')+
  (body.future?.length?'<p>No futuro:</p>'+list(body.future.map(value=>esc(recordedDateTime(value)))):'')+
  '<p class="panel-copy">Confirme só se o horário informado está certo.</p>';
}
