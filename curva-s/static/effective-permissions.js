import {esc} from './util.js';

export function effectivePermissionRows({permissions=[],role='',pages=[],scope=null},rules){
 const grants=new Set(permissions),work=new Set(rules.work_pages||[]),hasScreen=pages.some(page=>work.has(page));
 return Object.entries(rules.labels||{}).map(([operation,label])=>{
  const parent=rules.inherited?.[operation],inherited=grants.has(parent),explicit=grants.has(operation),granted=inherited||explicit;
  const prerequisites=[];
  if(role==='tv')prerequisites.push('Perfil somente leitura');
  if(!hasScreen)prerequisites.push('Sem tela operacional');
  if(!grants.has('edit')&&operation!=='attendance_manage')prerequisites.push('Requer apontamentos');
  return {operation,label,explicit,inherited,inherited_label:rules.parent_labels?.[parent]||parent,granted,available:granted&&!prerequisites.length,prerequisites,
   source:inherited?'Herdada de '+(rules.parent_labels?.[parent]||parent):explicit?'Delegação explícita':'Desativada',
   explanation:inherited?'Desmarcar apenas a delegação específica não revoga a permissão ampla. Revise a permissão ampla e preserve as delegações necessárias.':explicit?'Aplica-se somente às frotas e telas permitidas.':'Sem autorização para esta operação.',scope_restricted:!!scope};
 });
}

export function effectivePermissionsHtml(rows,{heading='Autorizações efetivas'}={}){
 return `<section class="effective-permissions"><h3>${esc(heading)}</h3><p class="panel-copy">Acesso efetivo combina permissões, perfil, telas e escopo. A gravação também confere as regras da operação.</p><div class="effective-permission-list">${(rows||[]).map(row=>`<article><div><strong>${esc(row.label)}</strong><span class="chip ${row.available?'green':row.granted?'amber':'muted'}">${row.available?'Disponível':row.granted?'Requisito pendente':'Desativada'}</span></div><small>${esc(row.inherited?('Herdada de '+(row.inherited_label||row.source||row.inherited_from)):row.explicit?'Delegação explícita':'Sem concessão')}</small>${row.prerequisites?.length?`<p>${esc(row.prerequisites.join(' · '))}</p>`:''}${row.inherited?`<p class="permission-inheritance">${esc(row.explanation)}</p>`:''}</article>`).join('')}</div></section>`;
}

export function bindPermissionPreview(form,rules){
 const host=form.querySelector('[data-effective-permissions]');if(!host)return ()=>{};
 const sync=()=>{
  const selected=name=>[...form.querySelectorAll(`[name="${name}"]:checked:not(:disabled)`)].map(field=>field.value);
  host.innerHTML=effectivePermissionsHtml(effectivePermissionRows({permissions:selected('permission'),pages:selected('screen'),role:form.elements.role.value,scope:form.elements.scope_restricted?.checked},rules),{heading:'Resultado das permissões selecionadas'});
 };
 form.addEventListener('change',sync);sync();return sync;
}
