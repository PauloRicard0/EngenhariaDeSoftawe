import {esc} from './util.js';
// Shared visual primitive for the approved schedule and the operational agenda.
export function weekCard({attrs='',tone='slate',fleet,label,time,title,caption='',technicians='',shape='dot-todo',compact=false,os=''}){
 return `<button type="button" class="week-entry ${esc(tone)}" ${attrs} aria-label="${esc([fleet,title,label,time].join(' · '))}" title="${esc([fleet,title,label,time,caption,technicians].filter(Boolean).join(' · '))}">
 <span class="week-entry-heading">${compact?'':`<strong>${esc(fleet)}</strong>`}<span class="week-status"><i class="dot ${esc(shape)}"></i>${esc(label)}</span></span>
 <small class="week-time">${esc(time||'Horário não informado')}</small><small class="week-activity">${esc(title)}</small>
 ${caption?`<small class="week-team-name">${esc(caption)}</small>`:''}${technicians?`<small class="day-technicians">${esc(technicians)}</small>`:''}${compact&&os?`<small class="weekly-os">O.S. ${esc(os)}</small>`:''}</button>`;
}
// Colunas fixas das grades por pessoa: grupo (equipe ou setor) e nome no MESMO tamanho; a hierarquia vem do peso e da cor.
// A primeira linha de cada grupo abre um bloco (linha divisória); as seguintes repetem o grupo em tom mais leve, para não
// perder o contexto ao rolar a grade.
export function personCells(rows,group,name){
 return rows.map((row,i)=>{const g=group(row),first=i===0||group(rows[i-1])!==g;
  return [`<span class="week-group-label ${first?'is-first':'is-repeat'}">${esc(g)}</span>`,`<span class="week-person-name">${esc(name(row))}</span>`];});
}
export function weekTable(headers,rows,empty='Nenhuma atividade nesta semana.',extraClass='',label='Grade semanal'){
 return rows.length?`<div class="week-grid ${esc(extraClass)}"><div class="table-wrap" tabindex="0" role="region" aria-label="${esc(label)}"><table><thead><tr>${headers.map(h=>'<th scope="col">'+h+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}</tbody></table></div></div>`:`<p class="empty">${esc(empty)}</p>`;
}
