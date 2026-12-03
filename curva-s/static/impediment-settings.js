import {esc} from './util.js';
export function impedimentCauseRow(cause={code:'',label:'',active:true}){
 return `<div class="impediment-cause-row" data-impediment-cause><input type="hidden" name="cause_code" value="${esc(cause.code)}"><label>Causa<input name="cause_label" maxlength="80" value="${esc(cause.label)}"${cause.code?' required':''} placeholder="Nome da causa"></label><label class="check"><input type="checkbox" name="cause_active"${cause.active!==false?' checked':''}${cause.code==='other'?' disabled':''}> Ativa</label></div>`;
}
export function impedimentSettings(catalog){
 return `<section class="panel"><div class="panel-head"><h3>Catálogo de causas de impedimento</h3></div><p class="panel-copy">A mesma causa é usada em reforma, corretiva, preventiva e centro de custo. Renomear preserva sua identidade e o histórico. Desative uma causa para retirar das novas seleções; mantenha Outro ativo para os registros legados.</p><form id="impediment-catalog-form"><div data-cause-rows>${catalog.map(impedimentCauseRow).join('')}</div><div class="actions"><button type="submit" name="add_cause" value="yes" formnovalidate class="btn secondary">Adicionar causa</button><button type="submit" class="btn primary">Salvar catálogo de causas</button></div><p class="notice" role="alert"></p></form></section>`;
}
export function collectImpedimentCauses(form){
 return [...form.querySelectorAll('[data-impediment-cause]')].map(row=>({code:row.querySelector('[name=cause_code]').value,label:row.querySelector('[name=cause_label]').value.trim(),active:row.querySelector('[name=cause_active]').checked})).filter(row=>row.code||row.label);
}
