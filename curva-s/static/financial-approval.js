import {esc} from './util.js';

export function openFinancialApproval(payload,{modal,root,onConfirm}={}){
 const reference=payload.financial_baseline;
 const start=reference?.window?.start||payload.today||'',end=reference?.window?.end||payload.today||'';
 const hasPhysical=payload.physical_id!=null;
 const budgets=Object.entries(payload.draft_plan||{}),money=new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'});
 const total=budgets.reduce((sum,[,amount])=>sum+Number(amount||0),0);
 const fields=`<p class="panel-copy">A aprovação cria uma versão imutável de todo o orçamento salvo, incluindo as frotas fora do filtro atual da tela. Uma revisão física posterior não substitui esta referência financeira.</p>
  <div class="financial-approval-scope"><strong>${budgets.length} frota(s) · ${esc(money.format(total))}</strong><details><summary>Conferir frotas e valores desta aprovação</summary><dl>${budgets.map(([fleet,amount])=>`<div><dt>Frota ${esc(fleet)}</dt><dd>${esc(money.format(amount))}</dd></div>`).join('')}</dl></details></div>
  <div class="fields"><label class="wide">Distribuição do orçamento<select name="budget_method"><option value="physical"${hasPhysical?'':' disabled'}>Pelas horas e dias da baseline física</option><option value="window"${hasPhysical?'':' selected'}>Período financeiro independente</option></select></label>
  <div class="wide fields" data-budget-window${hasPhysical?' hidden':''}><label>Início<input type="date" name="budget_start" value="${esc(start)}"></label><label>Fim<input type="date" name="budget_end" value="${esc(end)}"></label><label class="wide">Justificativa da referência<textarea name="budget_reason" rows="3" minlength="5" maxlength="500" placeholder="Informe o escopo e o critério adotado"></textarea></label></div></div>
  <p class="panel-copy" data-budget-method-note>${hasPhysical?'A distribuição usa a baseline física vigente.':'O valor de cada frota será distribuído igualmente pelos dias corridos do período.'} Esta é uma previsão de apropriação de custos; não representa fluxo de caixa ou datas de pagamento.</p>`;
 modal('Aprovar referência financeira',fields,'Aprovar referência',async values=>{
  const independent=values.budget_method==='window';
  if(independent&&(!values.budget_start||!values.budget_end||values.budget_end<values.budget_start))throw Error('Informe o período financeiro com início e fim válidos.');
  const reason=String(values.budget_reason||'').trim();
  if(independent&&reason.length<5)throw Error('Explique o escopo e o critério da referência em pelo menos 5 caracteres.');
  await onConfirm({action:'approve_financial',physical_id:payload.physical_id,expected:reference?.id??null,expected_budget:payload.draft_plan,
   ...(independent?{budget_window:{start:values.budget_start,end:values.budget_end},budget_reason:reason}:{})});
 },'financial-approval-modal');
 const form=root?.();if(!form)return;
 const sync=()=>{
  const independent=form.elements.budget_method.value==='window';
  form.querySelector('[data-budget-window]').hidden=!independent;
  for(const name of ['budget_start','budget_end','budget_reason']){form.elements[name].disabled=!independent;form.elements[name].required=independent;}
  form.querySelector('[data-budget-method-note]').textContent=(independent?'O orçamento será distribuído igualmente pelos dias corridos do período informado.':'A distribuição usa horas e dias da baseline física vigente.')+' Previsão de apropriação de custos, sem previsão de pagamentos.';
 };
 form.elements.budget_method.onchange=sync;sync();
}
